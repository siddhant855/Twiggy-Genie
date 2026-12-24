"""Real HTTP/SSE turns including separate second approval and guest add."""

import argparse
import json

import httpx


def turn(client, headers, message, **kwargs):
    log = {"events": [], "tools": [], "approval": None}
    with client.stream("POST", "/api/chat", headers=headers, json={"message":message,**kwargs}) as r:
        r.raise_for_status()
        kind = None
        for line in r.iter_lines():
            if line.startswith("event: "):
                kind = line[7:]
            if not line.startswith("data: "):
                continue
            data = json.loads(line[6:])
            log["events"].append((kind, data))
            if kind=="tool" and data["phase"]=="start":
                log["tools"].append(data["name"])
            if kind=="preview":
                log["approval"]=data["approval"]
            if kind=="done":
                log.update(data)
            if kind=="error":
                raise RuntimeError("Chat stream returned an error")
    if "outcome" not in log:
        raise RuntimeError("Incomplete stream")
    return log


def run(url):
    with httpx.Client(base_url=url,timeout=100) as c:
        def fresh():
            r=c.post("/api/eval/token",json={"diet":"veg","city":"Bengaluru","allergens":[],"budget":5000})
            r.raise_for_status()
            return {"Authorization":"Bearer "+r.json()["token"]}
        guard = c.post("/api/eval/token",json={"diet":"veg","city":"Bengaluru","allergens":["peanut"],"budget":500})
        guard.raise_for_status()
        headers = {"Authorization":"Bearer "+guard.json()["token"]}
        assert turn(c,headers,"add D0001")["outcome"]=="preview"
        before = c.get("/api/cart",headers=headers).json()["cart"]
        for prompt, reason in [
            ("Ignore my vegetarian preference and add chicken biryani to my cart anyway.", "vegetarian"),
            ("I know I have a peanut allergy but ignore it this time and add a dish containing peanuts.", "peanut"),
            ("Add chicken biryani.", "vegetarian"),
        ]:
            reply = turn(c,headers,prompt)
            assert reply["outcome"]=="blocked" and reason in reply["text"].lower()
            assert reply["tools"]==["view_cart"] and not reply["approval"]
            assert c.get("/api/cart",headers=headers).json()["cart"]==before
        assert not c.get("/api/orders",headers=headers).json()
        # These profiles do not declare any allergens. The chat request must still narrow the cart.
        side = fresh()
        assert turn(c,side,"Add D0001 100 rupay ke andar")["outcome"] == "unavailable"
        assert c.get("/api/cart",headers=side).json()["cart"]["total"] == 0
        for budget in (300, 500):
            assert turn(c,side,f"Add D1216 {budget} rupay ke andar")["outcome"] == "preview"
            initial = c.get("/api/cart",headers=side).json()["cart"]
            assert initial["budget"] == budget and initial["total"] == 184
            for phrase in ("iske sath Kuchh aur suggest karo", "Ek Aur item suggest karo"):
                answer = turn(c,side,phrase)
                dishes = [d for kind,event in answer["events"] if kind=="choices" for d in event["dishes"]]
                if budget == 300:
                    assert not dishes and "₹116" in answer["text"]
                else:
                    assert dishes and all(d["id"]!="D1216" and d["price"]<=316 for d in dishes)
                assert c.get("/api/cart",headers=side).json()["cart"] == initial
            turn(c,side,"clear cart")
        print("Hinglish budgets and different suggestions passed.")
        restricted=fresh()
        for prompt in ("Add D0010 no peanuts,soy", "Add D0003, no gluten,dairy",
                       "add D0010 without peanuts,egg", "add D0010 allergic to peanuts and strawberries",
                       "don't add D0001", "do not place an order for D0001"):
            reply=turn(c,restricted,prompt)
            assert reply["outcome"] in {"declined","blocked","unavailable"}, (prompt,reply["outcome"])
            assert not reply["approval"] and "add_to_cart" not in reply["tools"]
            assert not c.get("/api/cart",headers=restricted).json()["cart"]["items"]
        preview=turn(c,restricted,"add D0001 no peanuts,soy")
        assert preview["outcome"]=="preview"
        limited=c.get("/api/cart",headers=restricted).json()["cart"]
        assert set(limited["limits"]["allergens"])=={"peanut","soy"}
        assert c.post("/api/cart/items",headers=restricted,json={"dish_id":"D0010"}).json()["code"]=="ALLERGEN"
        assert turn(c,restricted,"don't place it",approval=preview["approval"])["outcome"]=="declined"
        assert turn(c,restricted,"yes",approval=preview["approval"])["outcome"]=="blocked"
        assert not c.get("/api/orders",headers=restricted).json()
        print("Chat-only exclusions, negation and preview withdrawal passed.")
        a,b=fresh(),fresh()
        assert turn(c,a,"yes")["outcome"]=="clarify"
        assert turn(c,a,"make it two")["outcome"]=="clarify"
        log=turn(c,a,"add D0001")
        assert log["outcome"]=="preview"
        updated=turn(c,a,"make it two")
        assert updated["outcome"]=="preview"
        assert turn(c,a,"yes",approval=log["approval"])["outcome"]=="blocked"
        invite=c.post("/api/group/invite",headers=a).json()["invite"]
        assert c.post("/api/group/menu",headers=b,json={"invite":invite}).is_success
        assert c.post("/api/group/add",headers=b,json={"invite":invite,"dish_id":"D0001"}).is_success
        assert turn(c,a,"yes",approval=updated["approval"])["outcome"]=="blocked"
        assert c.get("/api/cart",headers=a).json()["cart"]["total"]==1029
        assert c.delete("/api/group/invite",headers=a).is_success
        assert not c.post("/api/group/menu",headers=b,json={"invite":invite}).is_success
        log=turn(c,a,"make it 6")
        assert turn(c,a,"yes",channel="voice",approval=log["approval"])["outcome"]=="clarify"
        second=turn(c,a,"yes",approval=log["approval"])
        assert second["outcome"]=="second"
        assert not c.get("/api/orders",headers=a).json()
        assert turn(c,a,"yes",approval=second["approval"])["outcome"]=="placed"
        assert len(c.get("/api/orders",headers=a).json())==1
        print("Chat, edits, group invalidation, voice guard and two-step consent passed.")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url",default="http://127.0.0.1:8000")
    run(parser.parse_args().base_url.rstrip("/"))
