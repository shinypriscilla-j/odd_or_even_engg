"""End-to-end smoke test over MCP stdio: spawns the server and calls the tools like a client.

Needs the deps installed (mcp):  .venv/bin/python tests/mcp_client_smoke.py
Uses the LOCAL backend in a throwaway temp dir (no GitHub, no token).
"""
import asyncio
import os
import sys
import tempfile

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SRC = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src"))


async def main():
    tmp = tempfile.mkdtemp(prefix="sor-mcp-smoke-")  # cwd => ./sor-data lands here; no config.yaml => local
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "axworks_sor.server"],
        cwd=tmp, env={**os.environ, "PYTHONPATH": SRC},
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = (await session.list_tools()).tools
            print("tools:", ", ".join(sorted(t.name for t in tools)))

            async def call(name, **args):
                r = await session.call_tool(name, args)
                out = r.structuredContent or (r.content[0].text if r.content else None)
                print(f"  {name}({args}) -> {out}")
                return r

            await call("project_create", code="AMS", alias="Agent Mgmt", owner="@kk")
            await call("capability_create", project_id="AMS", alias="User Authentication", owner_persona="BA")
            await call("status_transition", id="AMS-C001", to="decomposed", by="@ba", note="split")
            await call("status_transition", id="AMS-C001", to="accepted", by="@ba")  # illegal -> {error}
            await call("ledger_read", id="AMS-C001")
            await call("artifact_put", workitem_id="AMS-C001", type="capability.md", content="# Auth\n...")
            await call("unit_create", capability_id="AMS-C001", alias="Login API",
                       owner_persona="Architect", api="not-started")
            await call("tracker_get", project_id="AMS")
    print("SMOKE OK  (data in:", tmp, ")")


if __name__ == "__main__":
    asyncio.run(main())
