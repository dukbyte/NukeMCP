import ast
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock
from zipfile import ZipFile

from nukemcp.agent import generate, instructions, local_plan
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

    def test_local_intent(self):
        for question in ["How do I create a Blur?", "Do not create a Blur",
                         "Create a Blur and save my script", "Create a Write node",
                         "Explain how to make a Grade", "Create a Blur if this is safe"]:
            self.assertIsNone(local_plan(question))
        self.assertEqual(local_plan("Please create a Blur node.")["target"], "Blur")
        self.assertEqual(local_plan("Create a color correct node")["target"], "ColorCorrect")
        self.assertEqual(local_plan("make a merge node")["target"], "Merge2")
        self.assertEqual(local_plan("add a grade and a blur after Read1")["classes"], ["Grade", "Blur"])
        self.assertEqual(local_plan("create 2 blur nodes")["action"], "batch")
        self.assertEqual(local_plan("Set its size to 17", "Blur3")["target"], "Blur3")
        self.assertEqual(local_plan("Connect Read1 to Blur1 and set its size to 20")["edits"][1]["value"], 20)
        with self.assertRaises(ValueError):
            local_plan("create 20 blur nodes")
        with self.assertRaises(ValueError):
            local_plan("Add a grade after the selected node")

    def test_create_batch(self):
        host = MagicMock()
        review = Review()
        plan = local_plan("Create a Grade and a Blur with size 10")
        receipt = review.propose(host, plan)
        result = review.decide(host, True, receipt["id"])
        self.assertEqual(result["applied"], 2)
        host.nodes.Grade.assert_called_once()
        host.nodes.Blur.return_value["size"].setValue.assert_called_once_with(10)
        host.Undo().begin.assert_called_once()
        host.Undo().end.assert_called_once()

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
