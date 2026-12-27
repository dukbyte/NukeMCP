"""Translate a small model-supplied recipe into a reviewable Nuke file."""
import json
from pathlib import Path
import re
from typing import NamedTuple

from .graph import RANGES, validate_value


def instructions(selection, version, gizmo="", mode="Auto"):
    prompt = json.loads(Path(__file__).with_name("agent_prompt.json").read_text(encoding="utf-8"))
    prompt["context"] = dict(selection=selection, nuke_version=version, current_gizmo=gizmo)
    prompt["requested_output"] = {
        "Auto": "Infer intent from the user's request.",
        "Explain": "Answer in plain text only. Do not propose a change.",
        "Nodes": "Propose a graph operation.",
        "Gizmo": "Generate a gizmo recipe.",
        "Plugin": "Generate a plugin recipe.",
    }[mode]
    return json.dumps(prompt, ensure_ascii=False)


class Artifact(NamedTuple):
    name: str
    filename: str
    content: str

    def save(self, parent):
        folder = Path(parent) / self.name
        folder.mkdir(exist_ok=False)
        output = folder / self.filename
        with output.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(self.content)
        return output


def generate(plan):
    if set(plan) != {"action", "name", "nodes"} or plan["action"] not in ("gizmo", "plugin"):
        raise ValueError("Expected a Gizmo or plugin recipe.")
    name, nodes = plan["name"], plan["nodes"]
    if not isinstance(name, str) or not re.fullmatch("[A-Z][a-zA-Z0-9_]{0,47}", name):
        raise ValueError("Choose a simple tool name starting with a capital letter.")
    if re.fullmatch(r"CON|PRN|AUX|NUL|COM\d|LPT\d", name, re.I):
        raise ValueError("Choose another name. This one is reserved on Windows.")
    if not isinstance(nodes, list) or not 1 <= len(nodes) <= 8:
        raise ValueError("A tool needs 1 to 8 nodes.")
    steps = []
    for node in nodes:
        if not isinstance(node, dict) or node.get("type") not in ("Grade", "Transform", "Blur", "NoOp"):
            raise ValueError("Choose Grade, Transform, Blur or NoOp.")
        kind = node["type"]
        values = {}
        for knob, value in node.items():
            if knob == "type":
                continue
            validate_value(kind, knob, value)
            values[knob] = value
        steps.append((kind, values))

    if plan["action"] == "plugin":
        return Artifact(name, "menu.py", plugin(name, steps))
    lines = ["Gizmo {", " inputs 1", " name " + name, " addUserKnob {20 Controls}"]
    for i, (kind, _) in enumerate(steps, 1):
        for cls, knob in RANGES:
            if cls == kind:
                lines.append(" addUserKnob {41 %s%d l %s%d T %s%d.%s}" % (knob, i, knob, i, kind, i, knob))
    lines.extend(["}", " Input {", "  inputs 0", "  name Input1", " }"])
    for i, (kind, values) in enumerate(steps, 1):
        lines.extend([" " + kind + " {", "  name " + kind + str(i), "  ypos " + str(i * 100)])
        lines.extend("  %s %s" % pair for pair in values.items())
        lines.append(" }")
    lines.extend([" Output {", "  name Output1", "  ypos " + str((len(steps) + 1) * 100), " }", "end_group", ""])
    return Artifact(name, name + ".gizmo", "\n".join(lines))


def plugin(name, steps):
    return '''"""Generated Nuke menu tool. Select a node to build its downstream chain."""
import nuke


def build_%s():
    selected = nuke.selectedNodes()
    if len(selected) != 1:
        nuke.message("Select one input node.")
        return
    source = selected[0]
    undo = nuke.Undo()
    undo.begin("%s")
    try:
        for kind, values in %r:
            node = getattr(nuke.nodes, kind)(inputs=[source])
            node.setXYpos(source.xpos(), source.ypos() + 100)
            for knob, value in values.items():
                node[knob].setValue(value)
            source = node
    finally:
        undo.end()


nuke.menu("Nuke").addCommand("Artist Tools/%s", build_%s)
''' % (name, name, steps, name, name)
