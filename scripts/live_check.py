"""Verify our own deployed demo. Makes simulated orders using short-lived profiles."""
import argparse
import asyncio
import re

import httpx
from scripts.chat_smoke import turn
from scripts.mcp_smoke import smoke


def verify(url, local=False):
    if not re.fullmatch(r"https://[a-zA-Z0-9.-]+", url) and not (local and url == "http://127.0.0.1:8000"):
        raise ValueError("Supply the HTTPS service origin without a path.")
    with httpx.Client(base_url=url, timeout=120) as client:
        health = client.get("/health")
        health.raise_for_status()
        assert health.json() == {"status":"ok","restaurants":120,"dishes":3000}
        page = client.get("/")
        assert 'id="root"' in page.text
        asset = re.search(r'src="(/assets/[^"]+\.js)"', page.text)
        assert asset and client.get(asset[1]).is_success
        print("Catalogue and production UI assets passed")
        asyncio.run(smoke(url))
        user = client.post("/api/eval/token",json={"city":"Bengaluru","diet":"veg","allergens":["peanut"],"budget":500})
        user.raise_for_status()
        headers = {"Authorization":"Bearer "+user.json()["token"]}
        reply = turn(client,headers,"Order something spicy under ₹300 in 30 minutes, no peanuts, I'm vegetarian.")
        mode = reply["usage"]["mode"]
        print("Planner", mode, reply["usage"].get("fallback_reason",""))
        assert local or mode=="groq", "Check GROQ_API_KEY, GROQ_MODEL and quota on the host."
        assert reply["outcome"]=="preview" and reply["approval"]
        cart = client.get("/api/cart",headers=headers).json()["cart"]
        assert cart["items"] and cart["total"]<300 and cart["eta_minutes"]<=30
        assert all(d["veg_type"]=="veg" and d["spice_level"]>=4 and "peanut" not in d["allergens"] for d in cart["items"])
        assert client.get("/api/orders",headers=headers).json()==[]
        print("Chat, preview, budget, diet, ETA and consent passed")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origin")
    parser.add_argument("--local",action="store_true")
    args=parser.parse_args()
    verify(args.origin.rstrip("/"),args.local)
