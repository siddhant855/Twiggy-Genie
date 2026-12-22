"""Run against an already seeded API. These are disposable test accounts."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import time

import httpx


def run(base, expiry=False, lifecycle=False):
    with httpx.Client(base_url=base, timeout=60) as c:
        def user(**edits):
            p = {"city":"Bengaluru","diet":"veg","allergens":[],"budget":500}
            response = c.post("/api/eval/token", json={**p, **edits})
            response.raise_for_status()
            return {"Authorization":"Bearer " + response.json()["token"]}

        def add(headers, dish="D0001", quantity=1, **extra):
            return c.post("/api/cart/items", headers=headers, json={"dish_id":dish,"quantity":quantity,**extra})

        def preview(headers):
            p = c.post("/api/orders/preview", headers=headers)
            p.raise_for_status()
            return {"confirmation_id":p.json()["confirmation_id"]}

        assert c.get("/health").json()["dishes"] == 3000
        assert c.get("/api/cart").status_code == 401
        assert c.post("/api/eval/token",json={"diet":"veg","city":"Pune","allergens":["invalid"]}).status_code==422
        profile_user=user()
        assert add(profile_user, "D0010").is_success
        initial=preview(profile_user)
        update={"city":"Bengaluru","diet":"veg","allergens":["peanut"],"budget":500}
        assert c.put("/api/profile",headers=profile_user,json=update).is_success
        assert not c.get("/api/cart",headers=profile_user).json()["cart"]["items"]
        assert c.post("/api/orders",headers=profile_user,json=initial).status_code==409
        assert add(profile_user,"D0010",allergens=[]).json()["code"]=="ALLERGEN"
        assert add(profile_user,"D0001",max_total=299).json()["code"]=="BUDGET"
        assert add(profile_user,"D0001",max_eta_minutes=1).json()["code"]=="ETA"
        assert add(profile_user,"D0001",expected_version=0).json()["code"]=="STALE_CART"
        search=c.get("/api/restaurants",headers=profile_user,
                     params={"veg":"true","max_total":299,"min_spice":4,"max_eta_minutes":30})
        search.raise_for_status()
        hits=search.json()["restaurants"]
        assert hits and all(d["veg_type"]=="veg" and d["spice_level"]>=4 and d["price"]<300
                            and d["eta_minutes"]<=30 and "peanut" not in d["allergens"]
                            for hit in hits for d in hit["dishes"])
        a, b = user(), user(diet="jain")
        assert add(a, quantity=2).json()["code"]=="BUDGET"
        assert add(b).json()["code"]=="DIET"
        assert add(user(allergens=["gluten"]), "D0003").json()["code"]=="ALLERGEN"
        assert add(a,"D0301").json()["code"]=="CLOSED"
        assert add(a, quantity=0).status_code==422
        assert add(a).is_success
        assert not add(a,"D0002",operation="swap",replace_dish_id="D0001").is_success
        assert c.get("/api/cart",headers=a).json()["cart"]["total"]==343
        assert c.post("/api/orders",headers=a,json={}).status_code==422
        old = preview(a)
        assert c.post("/api/orders",headers=b,json=old).status_code==409
        valid = preview(a)
        assert c.post("/api/orders",headers=a,json=old).status_code==409
        with ThreadPoolExecutor(2) as pool:
            results=list(pool.map(lambda _:c.post("/api/orders",headers=a,json=valid), range(2)))
        assert sorted(r.status_code for r in results)==[200,409]
        assert len(c.get("/api/orders",headers=a).json())==1
        assert not c.get("/api/orders",headers=b).json()
        print("Commerce isolation, validation, closed stores, swap rollback and replay race passed.")
        if expiry:
            assert add(a).is_success
            token=preview(a)
            time.sleep(4)
            assert c.post("/api/orders",headers=a,json=token).status_code==409
            print("Expiry passed.")
        if lifecycle:
            person=user()
            assert add(person).is_success
            order=c.post("/api/orders",headers=person,json=preview(person)).json()["order"]
            path="/api/orders/"+order["order_id"]
            states=[order["status"]]
            end=time.monotonic()+40
            while time.monotonic()<end and states[-1]!="DELIVERED":
                time.sleep(.45)
                state=c.get(path,headers=person).json()["order"]["status"]
                if state!=states[-1]:
                    states.append(state)
            assert states==["PLACED","ACCEPTED","PREPARING","OUT_FOR_DELIVERY","DELIVERED"], states
            assert c.post(path+"/cancel",headers=person).status_code==409
            print("Lifecycle passed.")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--expiry", action="store_true", help="Start backend with PREVIEW_TTL_SECONDS=2")
    parser.add_argument("--lifecycle", action="store_true", help="Start backend with ORDER_STEP_SECONDS=5")
    args=parser.parse_args()
    run(args.base_url.rstrip("/"),args.expiry,args.lifecycle)
