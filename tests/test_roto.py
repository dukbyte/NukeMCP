import os
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, patch

from nukemcp.graph import Review
from nukemcp.operations import inspect_graph
from nukemcp.roto import mocha_script, snap_points

try:
    from nukemcp.server import create_server
except ImportError:
    create_server = None


POINTS = [[10, 10], [15, 10], [20, 10], [20, 20], [10, 20]]
PLUGIN = "OFXcom.borisfx.MochaPro"


class RotoTests(unittest.TestCase):
    def setUp(self):
        self.host = MagicMock()
        self.host.nodes = SimpleNamespace(Roto=Mock())
        self.source = self.host.toNode.return_value
        self.source.fullName.return_value = "Read1"
        self.source.width.return_value = 1920
        self.source.height.return_value = 1080
        self.host.frame.return_value = 1001
        self.node = MagicMock()
        self.node.fullName.return_value = "Roto1"
        self.node.input.return_value = self.source
        self.host.nodes.Roto.return_value = self.node
        self.plan = dict(action="roto", source="Read1", frame=1001, name="Car", backend="auto",
                         points=POINTS, snap="off")
        self.review = Review()
        self.review.auto_accept = True

    def capabilities(self):
        return inspect_graph(self.host, "roto_capabilities", {"source": "Read1"})

    def test_native_review_and_shape(self):
        self.assertEqual(self.capabilities()["preferred"], "nuke")
        receipt = self.review.propose(self.host, self.plan)
        self.assertEqual(receipt["state"], "pending")
        self.host.nodes.Roto.assert_not_called()
        rp = Mock()
        with patch.dict(sys.modules, nuke=SimpleNamespace(rotopaint=rp)):
            result = self.review.decide(self.host, True)
        self.host.nodes.Roto.assert_called_once_with(inputs=[self.source])
        curves = self.node["curves"]
        rp.Shape.assert_called_once_with(curves, *map(tuple, POINTS))
        curves.rootLayer.append.assert_called_once_with(rp.Shape.return_value)
        curves.changed.assert_called_once()
        self.host.Undo().end.assert_called_once()
        self.assertTrue(result["shape_created"])
        self.assertEqual(result["created"], ["Roto1"])
        self.host.sample.assert_not_called()

    def test_local_edge_snap(self):
        self.host.sample.side_effect = lambda source, channel, x, y: float(y >= 12)
        snapped = snap_points(self.host, self.source, POINTS, "alpha", 1920, 1080)
        self.assertEqual(snapped[1], [15, 11.5])
        self.assertEqual(self.host.sample.call_count, 9 * len(POINTS))
        self.host.sample.side_effect = None
        self.host.sample.return_value = 1
        self.assertEqual(snap_points(self.host, self.source, POINTS, "red", 1920, 1080), POINTS)

    def test_mocha_preferred_and_local_script(self):
        factory = Mock(return_value=self.node)
        setattr(self.host.nodes, PLUGIN, factory)
        self.assertEqual(self.capabilities()["preferred"], "mocha")
        receipt = self.review.propose(self.host, self.plan)
        self.assertEqual(self.review.describe()["method"], PLUGIN)
        result = self.review.decide(self.host, True)
        self.assertNotIn("points", self.review.result(receipt["id"])["result"])
        factory.assert_called_once_with(inputs=[self.source])
        self.host.nodes.Roto.assert_not_called()
        self.assertFalse(result["shape_created"])
        project = Mock()
        api = SimpleNamespace(get_current_project=lambda: project, View=int,
                              BezierControlPointData=lambda **kwargs: kwargs)
        with patch.dict(sys.modules, {"mocha.project": api, "mocha.ui": SimpleNamespace(get_current_frame=lambda: 5)}):
            exec(mocha_script(result), {})
        project.add_layer.assert_called_once_with(project.default_trackable_clip, name="Car", frame_number=5, view=0)
        frame, vertices, view = project.add_layer.return_value.add_bezier_contour.call_args.args
        self.assertEqual((frame, view), (5, 0))
        self.assertEqual([[v["x"], v["y"]] for v in vertices], POINTS)
        self.review.propose(self.host, dict(self.plan, backend="nuke"))
        self.assertEqual(self.review.describe()["method"], "Native Nuke Roto")
        self.review.decide(self.host, False)

    def test_no_menu_execution(self):
        menu = self.host.toolbar().findItem()
        menu.script.return_value = 'nuke.createNode("OFXcom.other.MochaPro")'
        self.assertIsNone(self.capabilities()["mocha_class"])
        menu.script.return_value = 'nuke.createNode("OFXcom.imagineersystems.MochaPro")'
        self.assertEqual(self.capabilities()["preferred"], "mocha")
        menu.invoke.assert_not_called()

    def test_stale_and_failure_cleanup(self):
        self.review.propose(self.host, self.plan)
        self.host.frame.return_value = 1002
        with self.assertRaises(ValueError):
            self.review.decide(self.host, True)
        self.host.nodes.Roto.assert_not_called()
        self.host.frame.return_value = 1001
        self.review.propose(self.host, self.plan)
        self.host.plugins.return_value = [PLUGIN]
        with self.assertRaises(ValueError):
            self.review.decide(self.host, True)
        self.host.plugins.return_value = []
        self.review.propose(self.host, self.plan)
        self.node.input.return_value = None
        with self.assertRaises(ValueError):
            self.review.decide(self.host, True)
        self.host.delete.assert_called_once_with(self.node)

    def test_invalid_fields(self):
        for change in (dict(points=POINTS[:2]), dict(points=POINTS[:3]), dict(points=POINTS + [[10, 10]]),
                       dict(points=POINTS + [[10, 1081]]), dict(points=POINTS + [[True, 10]]),
                       dict(points=POINTS + [[float("nan"), 20]]), dict(name="Bad()"),
                       dict(backend="mocha"), dict(backend="Write"), dict(script="code"), dict(snap="other")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.review.propose(self.host, dict(self.plan, **change))
        self.assertFalse(self.review.queue)


@unittest.skipUnless(create_server, "server extra required")
class SchemaTests(unittest.IsolatedAsyncioTestCase):
    async def test_tools(self):
        invoke = Mock(return_value={"state": "pending"})
        server = create_server(transport_call=invoke)
        plan = dict(source="Read1", frame=1001, points=POINTS)
        with patch.dict(os.environ, NUKEMCP_PERMISSION="review"):
            names = {tool.name for tool in await server.list_tools()}
            self.assertTrue({"roto_create", "roto_get_capabilities"} <= names)
            for invalid in (dict(points=POINTS[:2]), dict(frame=True), dict(points=[[1, 2, 3]] * 3),
                            dict(name="Bad()"), dict(extra=1), dict(backend="arbitrary")):
                self.assertTrue((await server.call_tool("roto_create", dict(plan, **invalid))).isError)
            invoke.assert_not_called()
            self.assertFalse((await server.call_tool("roto_create", plan)).isError)
            self.assertEqual(invoke.call_args.args, ("propose", dict(plan, action="roto", name="Mask",
                                                                      backend="auto", snap="off")))
        with patch.dict(os.environ, NUKEMCP_PERMISSION="read"):
            self.assertTrue((await server.call_tool("roto_create", plan)).isError)
