"""Complete FastAPI application including the commerce routes and /mcp."""

import asyncio
import json
import logging
from contextlib import suppress
from uuid import UUID

from fastapi import Depends, Request
from fastapi.responses import StreamingResponse

from app import commerce
from app.agent import Turn, run_turn
from app.auth import credentials, current, throttle
from app.groups import router
from app.models import Denied
from app.remote import app

app.include_router(router)

STREAM_HEADERS = {"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"}


def event(kind, body):
    return "event: " + kind + "\ndata: " + json.dumps(body, ensure_ascii=False) + "\n\n"


@app.post("/api/chat")
async def chat(turn: Turn, request: Request, uid: UUID = Depends(current), token: str = Depends(credentials)):
    throttle("chat:" + str(uid), 40)
    throttle("chat-ip:" + request.client.host, 200)

    async def stream():
        queue = asyncio.Queue()

        def emit(kind, data):
            queue.put_nowait((kind, data))

        async def run():
            try:
                async with asyncio.timeout(90):
                    result = await run_turn(uid, token, turn, emit)
                words = result["text"].split(" ")
                for i in range(0, len(words), 5):
                    emit("delta", {"text": (" " if i else "") + " ".join(words[i:i + 5])})
                    await asyncio.sleep(0)
                emit("done", result)
            except Exception as exc:
                logging.warning("Chat failure (%s)", type(exc).__name__)
                emit("error", {"message": "Chat interrupted. Check your cart and orders before retrying."})

        task = asyncio.create_task(run())
        try:
            yield ": connected\n\n"
            while True:
                try:
                    kind, payload = await asyncio.wait_for(queue.get(), timeout=10)
                except TimeoutError:
                    yield ": waiting\n\n"
                    continue
                yield event(kind, payload)
                if kind in ("done", "error"):
                    break
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

    return StreamingResponse(stream(), media_type="text/event-stream", headers=STREAM_HEADERS)


@app.get("/api/orders/{order_id}/events")
async def events(order_id: UUID, uid: UUID = Depends(current), token: str = Depends(credentials)):
    from app.auth import authenticate
    initial = await asyncio.to_thread(commerce.track_order, uid, order_id)

    async def stream():
        previous = None
        result = initial
        for tick in range(300):
            try:
                if tick:
                    if tick % 5 == 0:
                        await asyncio.to_thread(authenticate, token)
                    result = await asyncio.to_thread(commerce.track_order, uid, order_id)
                order = result.order
                if order.status != previous:
                    yield event("order", order.model_dump(mode="json"))
                    previous = order.status
                elif tick % 5 == 0:
                    yield ": tracking\n\n"
                if previous in ("DELIVERED", "CANCELLED"):
                    return
                await asyncio.sleep(3)
            except Denied as exc:
                yield event("error", {"message": exc.message})
                return

    return StreamingResponse(stream(), media_type="text/event-stream", headers=STREAM_HEADERS)
