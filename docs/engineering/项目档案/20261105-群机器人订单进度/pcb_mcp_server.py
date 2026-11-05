"""Loopback-only MCP adapter for the project-scoped JLC PCB query."""
import hmac
import os
from pathlib import Path

from mcp.server.fastmcp import FastMCP
from starlette.responses import PlainTextResponse
import uvicorn

from pcb_order_query import query

server = FastMCP("AI控制器PCB订单", stateless_http=True, json_response=True)


@server.tool()
def query_controller_pcb_orders(days: int = 365) -> dict:
    """每次调用实时只读查询嘉立创 PCB 订单工序、预计发货及物流，不使用服务端缓存。以返回查询时间标记查询发起时间；最近记录不代表工厂确认当前工序。"""
    if not 1 <= days <= 365:
        raise ValueError("查询天数必须在 1 到 365 之间")
    return query(days)


inner = server.streamable_http_app()
token_path = Path(os.environ["PCB_MCP_TOKEN_FILE"])
token = token_path.read_text(encoding="utf-8").strip()
if len(token) < 32:
    raise RuntimeError("MCP token is missing or too short")


async def app(scope, receive, send):
    if scope["type"] == "http":
        headers = dict(scope.get("headers", []))
        supplied = headers.get(b"authorization", b"").decode("latin-1")
        if not hmac.compare_digest(supplied, "Bearer " + token):
            return await PlainTextResponse("Unauthorized", status_code=401)(scope, receive, send)
    return await inner(scope, receive, send)


if __name__ == "__main__":
    uvicorn.run(app, host=os.environ.get("PCB_MCP_BIND_HOST", "127.0.0.1"), port=18791, access_log=False)
