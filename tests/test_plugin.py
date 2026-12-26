import asyncio
import os
import sys
import time
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from nukemcp.graph import review
from nukemcp.bridge import Bridge, call
from nukemcp.platform.windows import add_launchers


class PluginTests(unittest.TestCase):
    def test_windows(self):
        with tempfile.TemporaryDirectory() as folder:
            found = {}
            for name in ("Nuke15.1.exe", "Nuke17.0.exe", "nukeCrashFeedback.exe"):
                (Path(folder) / name).touch()
            add_launchers(found, Path(folder), "test")
            self.assertEqual(len(found), 2)

    def setUp(self):
        self.bridge = Bridge(("127.0.0.1", 0), "a"*32)
        self.addCleanup(self.bridge.server_close)
        self.addCleanup(self.bridge.shutdown)
        env = patch.dict(os.environ, NUKEMCP_TOKEN="a"*32,
                         NUKEMCP_PORT=str(self.bridge.server_address[1]))
        env.start()
        self.addCleanup(env.stop)
        node = SimpleNamespace(fullName=lambda: "Blur1", Class=lambda: "Blur")
        self.addCleanup(setattr, review, "pending", None)
        self.host = SimpleNamespace(root=lambda: node, selectedNodes=lambda: [node], allNodes=lambda: [node],
                                    NUKE_VERSION_STRING="15.1v3", GUI=True, env={})

    def test_rejections(self):
        with self.assertRaisesRegex(RuntimeError, "Unknown"):
            call("execute")
        os.environ["NUKEMCP_TOKEN"] = "b"*32
        with self.assertRaisesRegex(RuntimeError, "Authentication"):
            call("nodes")
        self.assertTrue(self.bridge.jobs.empty())

    def test_dispatch(self):
        with ThreadPoolExecutor() as pool:
            result = pool.submit(call, "selection")
            while not result.done():
                self.bridge.dispatch(self.host)
                time.sleep(.02)
            self.assertEqual(result.result(), [{"name": "Blur1", "class": "Blur"}])

    def test_stdio(self):
        try:
            from mcp import ClientSession, StdioServerParameters
            from mcp.client.stdio import stdio_client
        except ImportError:
            self.skipTest("Install the server extra")

        async def run():
            params = StdioServerParameters(command=sys.executable,
                args=["-m", "nukemcp.server"], env=dict(os.environ))
            async with stdio_client(params) as streams:
                async with ClientSession(*streams) as session:
                    session_info = await session.initialize()
                    tools = (await session.list_tools()).tools
                    names = {tool.name for tool in tools}
                    self.assertTrue({"node_list", "node_create", "nuke_get_status"} <= names)
                    self.assertIn("inspect", session_info.instructions.lower())
                    self.assertEqual(len((await session.list_resources()).resources), 2)
                    self.assertTrue((await session.list_prompts()).prompts)
                    for tool in tools:
                        if tool.name not in ("nuke_status", "nuke_nodes", "nuke_selection", "nuke_propose_edit"):
                            continue
                        args = {}
                        if tool.name == "nuke_propose_edit":
                            args = {"plan": {"action": "create", "target": "Blur"}}
                        task = asyncio.create_task(session.call_tool(tool.name, args))
                        while not task.done():
                            self.bridge.dispatch(self.host)
                            await asyncio.sleep(.02)
                        self.assertFalse(task.result().isError)
                    self.assertIsNotNone(review.pending)
        asyncio.run(run())
