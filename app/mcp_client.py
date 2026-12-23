from contextlib import asynccontextmanager
import os

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from app.models import Result

TOOLS = {"search_restaurants", "get_menu", "add_to_cart", "view_cart", "preview_order",
         "place_order", "track_order", "cancel_order"}


@asynccontextmanager
async def connect(token, base_url=None):
    origin = base_url or "http://127.0.0.1:" + os.getenv("PORT", "8000")
    async with httpx.AsyncClient(headers={"Authorization": f"Bearer {token}"},
                                 timeout=40, trust_env=False) as client:
        async with streamable_http_client(origin.rstrip("/") + "/mcp", http_client=client) as (read, write, _):
            async with ClientSession(read, write) as session:
                await session.initialize()
                yield session


async def invoke(session, name, arguments):
    if name not in TOOLS:
        raise ValueError("Unknown MCP tool")
    result = await session.call_tool(name, arguments=arguments)
    if result.isError or not result.structuredContent:
        return Result(ok=False, code="TOOL_ERROR", message="Tool rejected that request.")
    return Result.model_validate(result.structuredContent)
