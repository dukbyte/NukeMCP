import asyncio
import os
import socket
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, patch

from nukemcp.bridge import Bridge
from nukemcp.graph import review
from nukemcp.operations import inspect_graph

try:
    from nukemcp.server import create_server
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
except ImportError:
    create_server = None


@unittest.skipUnless(create_server, "server extra required")
class CoreTests(unittest.IsolatedAsyncioTestCase):
    async def test_schema_permission(self):
        invoke = Mock()
        server = create_server(transport_call=invoke)
        with patch.dict(os.environ, NUKEMCP_PERMISSION="review"):
            for name, args in [("node_set_position", dict(target="Blur1", x=True, y=2)),
                               ("node_create", dict(target="Write")),
                               ("node_create", dict(target="Blur", extra="code")),
                               ("nuke_propose_edit", dict(plan={"action":"delete","target":"Blur1"})),
                               ("node_set_label", dict(target="Blur1", label="[python x]")),
                               ("graph_apply_edits", {"edits": [{"action": "delete", "target": "Blur1"}]}),
                               ("graph_apply_edits", {"edits": []}),
                               ("project_save", {}), ("node_delete", dict(target="Blur1"))]:
                self.assertTrue((await server.call_tool(name, args)).isError)
        with patch.dict(os.environ, NUKEMCP_PERMISSION="read"):
            self.assertTrue((await server.call_tool("node_create", {"target":"Blur"})).isError)
        invoke.assert_not_called()

    async def test_two_clients_and_restart(self):
        import sys
        from contextlib import AsyncExitStack
        token = "x"*40
        bridge = Bridge(("127.0.0.1", 0), token)
        address = bridge.server_address
        self.addCleanup(lambda: bridge.close())
        self.addCleanup(review.queue.clear)
        host = SimpleNamespace(NUKE_VERSION_STRING="test", GUI=True, env={}, root=lambda: "Root")
        async def pump():
            while True:
                bridge.dispatch(host)
                await asyncio.sleep(0.01)
        async with AsyncExitStack() as stack:
            clients = []
            for _ in range(2):
                params = StdioServerParameters(command=sys.executable, args=["-m","nukemcp.server"],
                    env=dict(os.environ, NUKEMCP_TOKEN=token, NUKEMCP_PORT=str(address[1]),
                             NUKEMCP_PERMISSION="review"))
                pipes = await stack.enter_async_context(stdio_client(params))
                client = await stack.enter_async_context(ClientSession(*pipes))
                await client.initialize()
                clients.append(client)
            task = asyncio.create_task(pump())
            try:
                edits = await asyncio.gather(*(c.call_tool("node_create", {"target":"Blur"}) for c in clients))
                ids = {r.structuredContent["id"] for r in edits}
                self.assertEqual(len(ids), 2)
                self.assertEqual(set(review.queue), ids)
                for _ in ids:
                    review.decide(host, False)
                for uid in ids:
                    receipt = await client.call_tool("nuke_review_status", {"id":uid})
                    self.assertEqual(receipt.structuredContent["state"], "rejected")
                with patch.object(review, "auto_accept", True):
                    source, blur = MagicMock(), MagicMock()
                    source.fullName.return_value = "Read1"
                    blur.fullName.return_value = "Blur1"
                    blur.Class.return_value = "Blur"
                    blur["size"].isAnimated.return_value = False
                    blur["size"].hasExpression.return_value = False
                    host.toNode = {"Read1": source, "Blur1": blur}.get
                    host.Undo = MagicMock()
                    connect = dict(source="Read1", target="Blur1", index=0)
                    change = dict(target="Blur1", knob="size", value=12)
                    for name, args in (("node_connect", connect), ("node_set_knobs", change)):
                        reply = await client.call_tool(name, args)
                        self.assertEqual(reply.structuredContent["state"], "applied")
                    blur.setInput.assert_called_once_with(0, source)
                    blur["size"].setValue.assert_called_once_with(12)
                    reply = await client.call_tool("graph_apply_edits", {"edits": [
                        dict(connect, action="connect"), dict(change, action="set", value=20)]})
                    self.assertEqual(reply.structuredContent["result"], {"applied": 2})
                    blur["size"].setValue.assert_called_with(20)
                await asyncio.to_thread(bridge.close)
                self.assertTrue((await client.call_tool("nuke_get_status", {})).isError)
                bridge = Bridge(address, token)
                ok = await client.call_tool("nuke_get_status", {})
                self.assertEqual(ok.structuredContent["version"], "test")
            finally:
                task.cancel()

    async def test_status_unavailable(self):
        server = create_server(transport_call=Mock(side_effect=ConnectionRefusedError()))
        result = await server.call_tool("nuke_get_connection_status", {})
        self.assertFalse(result.structuredContent["ready"])
        self.assertTrue(result.isError)


class IntegrationReads(unittest.TestCase):
    def test_graph(self):
        node = Mock()
        node.inputs.return_value = 0
        node.fullName.return_value = "Blur1"
        host = Mock()
        host.allNodes.return_value = [node]
        self.assertEqual(inspect_graph(host, "analyze")["isolated"], ["Blur1"])

    def test_reject_nonlocal(self):
        with self.assertRaises(ValueError):
            Bridge(("0.0.0.0", 0), "x" * 40)

