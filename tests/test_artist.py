import ast
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock
from zipfile import ZipFile

from nukemcp.agent import generate, instructions
from nukemcp.graph import Review


class ArtistTests(unittest.TestCase):
    def setUp(self):
        self.plan = dict(action="gizmo", name="SoftPlate",
                         nodes=[{"type": "Grade", "gamma": 1.1}, {"type": "Blur", "size": 12}])

    def test_prompt_and_distribution(self):
        prompt = json.loads(instructions([], "15.1v3", mode="Gizmo"))
        self.assertEqual(prompt["context"]["selection"], [])
        self.assertIn("gizmo", prompt["requested_output"])
        for example in prompt["examples"]:
            if example["action"] in ("gizmo", "plugin"):
                generate(example)
        original = json.loads(Path("nukemcp/agent_prompt.json").read_bytes())
        for archive, folder in (("NukeMCP.zip", "NukeMCP"), ("NukeMCP-Windows.zip", "plugin")):
            with ZipFile(archive) as package:
                self.assertIsNone(package.testzip())
                self.assertEqual(json.loads(package.read(folder + "/nukemcp_dock/agent_prompt.json")), original)
                if folder == "plugin":
                    for key in ("install_windows.py", "Install NukeMCP.cmd", "nukemcp/agent_prompt.json"):
                        self.assertIn(key, package.namelist())

    def test_tool_exports(self):
        with tempfile.TemporaryDirectory() as tmp:
            tool = generate(self.plan)
            path = tool.save(tmp)
            self.assertEqual(path.name, "SoftPlate.gizmo")
            self.assertIn("Blur2.size", path.read_text())
            self.assertTrue(path.read_text().endswith("end_group\n"))
            with self.assertRaises(FileExistsError):
                tool.save(tmp)
            plugin = generate(dict(self.plan, action="plugin", name="SoftMenu"))
            self.assertEqual(plugin.filename, "menu.py")
            ast.parse(plugin.save(tmp).read_text())
            self.assertIn("Artist Tools/SoftMenu", plugin.content)

    def test_reject_invalid_recipes(self):
        for change in (dict(name="../test"), dict(name="Bad\\nCode"), dict(name="CON"),
                       dict(nodes=[{"type": "Write"}]), dict(nodes=[{"type": "Blur", "size": 900}]),
                       dict(nodes=[{"type": "Blur", "size": "1+1"}]), dict(code="invalid"),
                       dict(nodes=[{"type": "Blur", "onCreate": "anything"}])):
            with self.assertRaises(ValueError):
                generate(dict(self.plan, **change))

    def test_create_with_settings(self):
        host = MagicMock()
        review = Review()
        plan = dict(action="create", target="Blur", knobs={"size": 12})
        with self.assertRaises(ValueError):
            review.propose(host, dict(plan, knobs={"size": -1}))
        receipt = review.propose(host, plan)
        host.nodes.Blur.assert_not_called()
        review.decide(host, True, receipt["id"])
        host.nodes.Blur.return_value["size"].setValue.assert_called_once_with(12)
