"""Read-only SDK client for stage-by-stage diagnostics on a Nuke workstation."""
import asyncio
import json
import os
import sys
from datetime import timedelta

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def launch():
    return {"command": sys.executable, "args": ["-I", "-m", "nukemcp.server"]}


async def check(command=None):
    result = dict(launched=False, handshake=False, discovered=False, bridge=False, ready=False)
    env = {k: v for k, v in os.environ.items() if k in {
        "NUKEMCP_TOKEN", "NUKEMCP_PORT", "NUKEMCP_PERMISSION", "PATH", "SYSTEMROOT",
        "USERPROFILE", "APPDATA", "LOCALAPPDATA", "HOME", "TEMP", "TMP"}}
    params = StdioServerParameters(**(command or launch()), env=env)
    try:
        async with stdio_client(params) as pipes:
            result["launched"] = True
            async with ClientSession(*pipes, read_timeout_seconds=timedelta(seconds=12)) as client:
                info = await client.initialize()
                result.update(handshake=True, protocol=info.protocolVersion)
                names = {t.name for t in (await client.list_tools()).tools}
                result["tools"] = len(names)
                result["discovered"] = {"nuke_get_connection_status", "node_list"} <= names
                if not result["discovered"]:
                    result["error"] = "Server tool catalog is incomplete."
                    return result
                status = await client.call_tool("nuke_get_connection_status", {})
                data = status.structuredContent or {}
                result["bridge"] = data.get("bridge_authenticated", False)
                if status.isError or not result["bridge"]:
                    result["error"] = data.get("message", "Bridge not ready.")
                    return result
                nodes = await client.call_tool("node_list", {})
                if nodes.isError:
                    result["error"] = "node_list failed. Check graph size and context."
                    return result
                result.update(ready=bool(data.get("ready")), version=data["version"], pid=data["pid"],
                              nodes=len(nodes.structuredContent["items"]), permission=data["permission"])
    except Exception:
        result["error"] = "MCP check stopped. Check Python, the server extra and the last successful stage."
    return result


def main():
    result = asyncio.run(asyncio.wait_for(check(), 45))
    print(json.dumps(result, indent=2))
    return 0 if result["ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
