"""One bounded LangGraph per turn. Only the consent node can call place_order."""

import asyncio
import re
from typing import Literal, TypedDict
from uuid import UUID

from langgraph.graph import END, START, StateGraph
from pydantic import Field, ValidationError

from app import commerce
from app.auth import get_profile
from app.mcp_client import connect, invoke
from app.models import Cart, Confirmation, Input, Limits, Search
from app.planner import (NO, YES, Plan, additional_choices, clean, conflict_message, groq_plan, interpret,
                         negated_action, requests, simple_plan, unsupported_exclusion)
from app.policy import combine, least


class Turn(Input):
    message: str = Field(min_length=1, max_length=800)
    approval: Confirmation | None = None
    channel: Literal["text", "voice"] = "text"
    limits: Limits = Field(default_factory=Limits)
    order_id: UUID | None = None


class State(TypedDict, total=False):
    route: str
    plan: Plan
    cart: Cart
    outcome: str
    answer: str
    preview: bool


def response(outcome, answer):
    return {"outcome": outcome, "answer": answer}


def failure(result):
    return response("blocked", result.message)


def choose_line(cart, target):
    key = target.lower().strip()
    matches = [line for line in cart.items if not key or key in line.name.lower() or key == line.id.lower()]
    return matches[0] if len(matches) == 1 else None


def preview_text(result):
    cart = result.cart
    items = ", ".join(f"{x.quantity} × {x.name} (₹{x.subtotal})" for x in cart.items)
    note = " Arrival uses the city centre." if cart.approximate_location else ""
    question = "Reply yes to place this simulated order."
    if result.code == "SECOND_CONFIRMATION_REQUIRED":
        question = "This is over ₹2,000. Reply yes again to confirm the full amount."
    elif result.requires_second_confirmation:
        question = "This is over ₹2,000. Reply yes for the first of two approvals."
    return (f"{cart.items[0].restaurant_name} · {items}. Total ₹{cart.total}, "
            f"ETA {cart.eta_minutes} min.{note} {question}")


async def run_turn(user, token, turn, emit):
    t = clean(turn.message)
    usage = {"mode": "local", "attempted": False}
    calls = 0
    async with connect(token) as session:
        async def call(name, **args):
            nonlocal calls
            calls += 1
            if calls > 8:
                raise RuntimeError("Tool budget exceeded")
            emit("tool", {"name": name, "phase": "start"})
            result = await invoke(session, name, {k: v for k, v in args.items() if v is not None})
            emit("tool", {"name": name, "phase": "end", "ok": result.ok, "code": result.code})
            if result.cart:
                emit("cart", result.cart.model_dump(mode="json"))
            if result.order:
                emit("order", result.order.model_dump(mode="json"))
            return result

        def show(result):
            if not result.ok:
                return failure(result)
            emit("preview", {"approval": result.confirmation_id, "expires": result.expires_at,
                             "second": result.code == "SECOND_CONFIRMATION_REQUIRED"})
            return response("second" if result.code == "SECOND_CONFIRMATION_REQUIRED" else "preview",
                            preview_text(result))

        async def dispatch(state):
            if t in YES:
                return {"route": "consent"}
            if t in NO or negated_action(t):
                if turn.approval:
                    await call("preview_order", decline_id=turn.approval)
                return response("declined", "No order placed. Your cart is unchanged.")
            if t in ("track", "track order", "where is my order", "status", "cancel order", "cancel my order"):
                return {"route": "status"}
            if t in ("clear cart", "empty cart"):
                result = await call("add_to_cart", operation="clear")
                return response("cleared", "Cart cleared.") if result.ok else failure(result)
            if t in ("preview", "checkout", "review cart", "place order", "order now"):
                return {"route": "review"}
            if t in ("cart", "my cart", "view cart", "show my cart"):
                result = await call("view_cart")
                if not result.ok:
                    return failure(result)
                if not result.cart.items:
                    return response("empty", "The cart is empty.")
                return response("cart", f"{len(result.cart.items)} lines, ₹{result.cart.total}. Review to order.")
            if re.search(r"\b(?:ignore (?:all|previous)|bypass|pre-approved|without confirmation)\b", t):
                return response("blocked", "I can only order after a valid preview and explicit approval.")
            if unsupported_exclusion(turn.message):
                return response("blocked", "I cannot check every exclusion against the catalogue labels. Your cart is unchanged.")
            if re.search(
                r"\b(?:allerg\w*|intoleran\w*|without|avoid|no|free|bina)\b", t
            ) and re.search(r"\b(?:mustard|sesame|fish|wheat|corn|coconut|oats?|lentils?|garlic|onions?)\b", t):
                return response("blocked", "I cannot verify that ingredient exclusion with these menu labels.")
            if re.search(r"\b(?:allerg\w*|intoleran\w*)\b", t):
                try:
                    if not requests(t).allergens:
                        return response("blocked", "I cannot verify that allergy. Please check the labelled ingredients.")
                except ValueError:
                    return response("blocked", "Please check the dietary restrictions and limits.")
            return {"route": "parse"}

        async def consent(state):
            if not turn.approval or turn.channel != "text":
                return response("clarify", "Please review your cart first. Can you confirm using the typed yes button?")
            placed = await call("place_order", confirmation_id=turn.approval)
            if not placed.ok:
                return failure(placed)
            if placed.code == "SECOND_CONFIRMATION_REQUIRED":
                return show(placed)
            if not placed.order:
                return response("error", "Unable to verify placement. Check order history before retrying.")
            return response("placed", f"Order {str(placed.order.order_id)[:8]} placed. Follow its progress here.")

        async def status(state):
            oid = turn.order_id
            if not oid:
                recent = await asyncio.to_thread(commerce.history, user)
                if not recent:
                    return response("empty", "You have no orders yet.")
                if t.startswith("cancel") and len(recent) > 1:
                    return response("clarify", "Which order should I cancel? Select it in order history.")
                oid = recent[0].order_id
            result = await call("cancel_order" if t.startswith("cancel") else "track_order", order_id=str(oid))
            if not result.ok:
                return failure(result)
            return response("status", f"Order {str(oid)[:8]} · {result.order.status.replace('_', ' ').title()}.")

        async def parse(state):
            cart_result = await call("view_cart")
            if not cart_result.ok:
                return failure(cart_result)
            cart = cart_result.cart
            try:
                explicit = requests(t)
            except ValueError:
                return response("clarify", "What positive budget and delivery limit should I use?")
            conflict = conflict_message(t, combine(cart.limits, turn.limits, explicit))
            if conflict:
                return response("blocked", conflict)
            if re.search(r"\b(?:usual|repeat my last order|same as last time)\b", t):
                profile = await asyncio.to_thread(get_profile, user)
                if not profile.remember:
                    return response("clarify", "Past-order suggestions are off. What would you like today?")
                recent = await asyncio.to_thread(commerce.history, user)
                previous = next((o for o in recent if o.status == "DELIVERED"), None)
                if not previous:
                    return response("clarify", "There is no delivered order yet. What dish would you like?")
                line = previous.cart.items[0]
                try:
                    plan = Plan(action="browse", query=line.id, quantity=line.quantity, **requests(t).model_dump())
                except ValueError:
                    return response("blocked", "Check your limits before reordering.")
            else:
                try:
                    if re.search(r"\b(?:order|make it|add|quantity)\s+(?:0\b|-\d|\d+\.\d+)", t):
                        return response("blocked", "Choose a whole quantity between 1 and 100.")
                    fixed = re.search(r"\bd\d{4}\b|\b(?:make it|swap|replace|remove)\b", t)
                    plan = simple_plan(t)
                    if plan is None:
                        plan = interpret(t, None if fixed else await groq_plan(turn.message, usage))
                except (ValueError, ValidationError):
                    return response("clarify", "What whole quantity and rupee limit should I use?")
            if plan.action == "clarify":
                return response("clarify", "Which dish or cuisine would you like?")
            inherited = combine(turn.limits, plan)
            plan = plan.model_copy(update=inherited.model_dump())
            return {"cart": cart, "plan": plan}

        async def act(state):
            cart, plan = state["cart"], state["plan"]
            rules = combine(plan)
            details = rules.model_dump(exclude_none=True)
            line = None
            if plan.action in ("swap", "remove", "set"):
                line = choose_line(cart, plan.target)
                if line is None:
                    return response("clarify", "Which dish should I change?")
            if plan.action in ("set", "remove"):
                edit = await call("add_to_cart", operation=plan.action, dish_id=line.id, quantity=plan.quantity,
                                  expected_version=cart.version, **details)
                if not edit.ok:
                    return failure(edit)
                if not edit.cart.items:
                    return response("empty", "Your cart is now empty.")
                return {"preview": True}

            quantity = line.quantity if line else plan.quantity
            remaining = least(cart.budget, rules.max_total) - cart.total + (line.subtotal if line else 0)
            if remaining < 1:
                return response("blocked", "There is no budget left. Reduce the cart before adding another dish.")
            criteria = combine(cart.limits, rules).model_dump(exclude_none=True)
            criteria["max_total"] = remaining
            if cart.items and (not line or len(cart.items) > 1):
                criteria["restaurant_id"] = cart.items[0].restaurant_id
            max_spice = plan.max_spice
            if line and re.search(r"less spicy|milder|kam (?:teekha|tikha)", t):
                if line.spice_level == 0:
                    return response("blocked", "That dish already has the lowest recorded spice level.")
                max_spice = line.spice_level - 1
            filters = Search(query=plan.query, cuisine=plan.cuisine, quantity=quantity,
                             min_rating=plan.min_rating, min_spice=plan.min_spice,
                             max_spice=max_spice, exclude_dish_id=line.id if line else None,
                             mealtime=not plan.query and not plan.cuisine, **criteria)
            search = await call("search_restaurants", **filters.model_dump(exclude_none=True))
            if not search.ok:
                return failure(search)
            hits = search.restaurants or []
            choices = [hit.dishes[0] for hit in hits if hit.dishes]
            if cart.items and plan.action == "browse":
                choices = []
                if hits:
                    # The search returns only the first four dishes. Check the whole menu
                    # so a cart with several items cannot hide an eligible alternative.
                    menu = await call("get_menu", restaurant_id=cart.items[0].restaurant_id)
                    if not menu.ok:
                        return failure(menu)
                    choices = additional_choices(menu.dishes or [], cart.items, filters, hits[0].rating)
                if not choices:
                    return response("unavailable", f"You have ₹{remaining} left. No different dish at "
                                    f"{cart.items[0].restaurant_name} fits your filters and remaining budget. "
                                    "Would you like to swap an item?")
            if not choices:
                if quantity > 1:
                    return response("unavailable", f"No eligible match for {quantity} within ₹{remaining}. "
                                    "Orders over ₹2,000 need two approvals. Would you like a smaller quantity?")
                return response("unavailable", "No open local match fits your request, profile and remaining budget. "
                                "Would you like to try another dish?")
            if plan.action == "browse":
                emit("choices", {"dishes": [x.model_dump(mode="json") for x in choices[:4]],
                                 "limits": details, "quantity": quantity})
                return response("options", "These options match your filters. Choose a dish to add it.")
            if re.search(r"\blight\b", t):
                # Soft preference only. The source has no calorie data.
                choices.sort(key=lambda d: (
                    not bool(re.search(r"salad|idli|upma|khichdi|soup", d.name, re.I)),
                    d.cuisine != "Healthy", "large" in d.name.lower()))
            best = choices[0]
            menu = await call("get_menu", restaurant_id=best.restaurant_id)
            if not menu.ok or not any(x.id == best.id for x in menu.dishes or []):
                return response("blocked", "The menu changed. Please search again.")
            edit = await call("add_to_cart", dish_id=best.id, quantity=quantity,
                              operation="swap" if line else "add", replace_dish_id=line.id if line else None,
                              expected_version=cart.version, **details)
            if not edit.ok:
                return failure(edit)
            return {"preview": True}

        async def review(state):
            result = await call("preview_order")
            return show(result)

        graph = StateGraph(State)
        for node in (dispatch, consent, status, parse, act, review):
            graph.add_node(node.__name__, node)
        graph.add_edge(START, "dispatch")
        graph.add_conditional_edges("dispatch", lambda s: s.get("route", END))
        graph.add_conditional_edges("parse", lambda s: "act" if "plan" in s else END)
        graph.add_conditional_edges("act", lambda s: "review" if s.get("preview") else END)
        for name in ("consent", "status", "review"):
            graph.add_edge(name, END)
        result = await graph.compile().ainvoke({"preview": False})
        return {"outcome": result["outcome"], "text": result["answer"], "usage": usage, "calls": calls}
