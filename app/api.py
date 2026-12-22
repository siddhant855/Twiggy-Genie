"""Run this ASGI entry point for the commerce-only milestone."""

import asyncio
import logging
from contextlib import AsyncExitStack, asynccontextmanager, suppress
from uuid import UUID

from fastapi import Depends, FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from app.catalogue import ROOT
from psycopg import Error as DatabaseError
from psycopg_pool import PoolTimeout

from app import auth, commerce
from app.auth import current
from app.db import start_pool, stop_pool, transaction, values
from app.models import Denied, Edit, Order, Place, Result, Search


async def simulator():
    while True:
        try:
            await asyncio.to_thread(commerce.advance)
        except Exception as exc:
            logging.warning("Simulator tick failed (%s). Retrying.", type(exc).__name__)
        await asyncio.sleep(3)


def create_api(mcp=None):
    @asynccontextmanager
    async def lifespan(app):
        auth.secret()
        start_pool()
        try:
            async with AsyncExitStack() as stack:
                if mcp is not None:
                    await stack.enter_async_context(mcp.session_manager.run())
                task = asyncio.create_task(simulator())
                try:
                    yield
                finally:
                    task.cancel()
                    with suppress(asyncio.CancelledError):
                        await task
        finally:
            stop_pool()

    api = FastAPI(title="Twiggy Commerce", version="1.0", lifespan=lifespan)
    api.add_middleware(CORSMiddleware, allow_origins=values("WEB_ORIGINS", "http://localhost:5173"),
                       allow_methods=["GET", "POST", "PUT", "DELETE"],
                       allow_headers=["Authorization", "Content-Type", "Last-Event-ID"])
    api.include_router(auth.router)

    @api.middleware("http")
    async def private_responses(request, call_next):
        response = await call_next(request)
        if request.url.path.startswith(("/api/", "/mcp")):
            response.headers["Cache-Control"] = "no-store, no-transform"
        return response

    @api.exception_handler(Denied)
    async def denied(request: Request, error: Denied):
        return JSONResponse(error.result().model_dump(exclude_none=True), status_code=error.status,
                            headers={"WWW-Authenticate": "Bearer"} if error.status == 401 else {})

    @api.exception_handler(RequestValidationError)
    async def invalid(request, error):
        fields = [".".join(map(str, e["loc"])) for e in error.errors()[:6]]
        return JSONResponse({"ok": False, "code": "INVALID", "message": "Check " + ", ".join(fields)}, 422)

    @api.exception_handler(DatabaseError)
    @api.exception_handler(PoolTimeout)
    async def unavailable(request, error):
        return JSONResponse({"ok": False, "code": "DB", "message": "Database unavailable. Check setup."}, 503)

    web = ROOT / "web"
    if (web / "assets").is_dir():
        api.mount("/assets", StaticFiles(directory=web / "assets"), name="assets")

    @api.get("/")
    def index():
        if (web / "index.html").is_file():
            return FileResponse(web / "index.html", headers={"Cache-Control":"no-cache"})
        return {"service": "Twiggy Commerce", "docs": "/docs", "health": "/health"}

    @api.get("/health")
    def health():
        with transaction() as db:
            data = db.execute("SELECT (SELECT count(*) FROM restaurants) AS restaurants, "
                              "(SELECT count(*) FROM dishes) AS dishes").fetchone()
        if data != {"restaurants": 120, "dishes": 3000}:
            raise Denied("SEED", "Load the v1 dataset first.", 503)
        return {"status": "ok", **data}

    @api.get("/api/restaurants")
    def search(filters: Search = Query(), uid: UUID = Depends(current)) -> Result:
        return commerce.search_restaurants(uid, filters)

    @api.get("/api/restaurants/{restaurant_id}/menu")
    def menu(restaurant_id: str, uid: UUID = Depends(current)) -> Result:
        return commerce.get_menu(uid, restaurant_id)

    @api.get("/api/cart")
    def cart(uid: UUID = Depends(current)) -> Result:
        return commerce.view_cart(uid)

    @api.post("/api/cart/items")
    def edit(change: Edit, uid: UUID = Depends(current)) -> Result:
        return commerce.add_to_cart(uid, change)

    @api.post("/api/orders/preview")
    def preview(uid: UUID = Depends(current)) -> Result:
        return commerce.preview_order(uid)

    @api.post("/api/orders")
    def place(body: Place, uid: UUID = Depends(current)) -> Result:
        return commerce.place_order(uid, body.confirmation_id)

    @api.get("/api/orders")
    def orders(uid: UUID = Depends(current)) -> list[Order]:
        return commerce.history(uid)

    @api.get("/api/orders/{order_id}")
    def track(order_id: UUID, uid: UUID = Depends(current)) -> Result:
        return commerce.track_order(uid, order_id)

    @api.post("/api/orders/{order_id}/cancel")
    def cancel(order_id: UUID, uid: UUID = Depends(current)) -> Result:
        return commerce.track_order(uid, order_id, True)

    return api


app = create_api()
