"""A real SDK client. Only simulated orders on a fresh disposable profile."""

import argparse
import asyncio

import httpx

from app.mcp_client import TOOLS, connect, invoke

BASE = "http://127.0.0.1:8000"


async def smoke(url):
    async with httpx.AsyncClient(base_url=url, timeout=60) as client:
        async def fresh():
            r = await client.post("/api/eval/token", json={
                "city": "Bengaluru", "diet": "veg", "allergens": ["peanut"], "budget": 5000
            })
            r.raise_for_status()
            return r.json()["token"]

        assert (await client.post("/mcp", json={})).status_code == 401
        first, second = await fresh(), await fresh()
        assert first != second
        async with connect(first, url) as a, connect(second, url) as b:
            tools = (await a.list_tools()).tools
            assert {t.name for t in tools} == TOOLS
            assert all(t.inputSchema and t.outputSchema for t in tools)
            print("Discovered eight typed tools.")
            raw = await a.call_tool("place_order", arguments={})
            assert raw.isError or not raw.structuredContent.get("ok")
            denied = await invoke(a, "add_to_cart", {"dish_id": "D0002"})
            assert not denied.ok and denied.code == "DIET"
            assert not (await invoke(a, "get_menu", {"restaurant_id": "R013"})).ok
            assert (await invoke(a, "get_menu", {"restaurant_id": "R001"})).dishes
            matches = await invoke(a, "search_restaurants", {"min_spice": 4, "max_total": 299,
                                                              "max_eta_minutes": 30})
            assert matches.restaurants
            for hit in matches.restaurants:
                for dish in hit.dishes:
                    assert dish.price < 300 and dish.eta_minutes <= 30 and "peanut" not in dish.allergens
            assert (await invoke(a, "add_to_cart", {"dish_id": "D0001"})).cart.total == 343
            assert not (await invoke(b, "view_cart", {})).cart.items
            preview = await invoke(a, "preview_order", {})
            initial = {"confirmation_id": preview.confirmation_id}
            assert not (await invoke(b, "place_order", initial)).ok
            edit = await invoke(a, "add_to_cart", {"dish_id": "D0001", "quantity": 6, "operation": "set"})
            assert edit.cart.total == 2058
            assert not (await invoke(a, "place_order", initial)).ok
            review = await invoke(a, "preview_order", {})
            challenge = await invoke(a, "place_order", {"confirmation_id": review.confirmation_id})
            assert challenge.code == "SECOND_CONFIRMATION_REQUIRED" and not challenge.order
            approved = {"confirmation_id": challenge.confirmation_id}
            placed = await invoke(a, "place_order", approved)
            assert placed.order and placed.order.status == "PLACED"
            assert not (await invoke(a, "place_order", approved)).ok
            order = {"order_id": str(placed.order.order_id)}
            assert not (await invoke(b, "track_order", order)).ok
            assert not (await invoke(b, "cancel_order", order)).ok
            assert (await invoke(a, "track_order", order)).ok
            assert (await invoke(a, "cancel_order", order)).order.status == "CANCELLED"
            print("Auth, search, menu, cart, replay, double approval, tracking and cancellation passed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default=BASE)
    asyncio.run(smoke(parser.parse_args().base_url.rstrip("/")))
