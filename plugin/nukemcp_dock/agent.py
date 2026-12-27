"""Translate a small model-supplied recipe into a reviewable Nuke file."""
import json
from pathlib import Path
import re
from typing import NamedTuple

from .graph import CREATABLE, RANGES, validate_value


def instructions(selection, version, gizmo="", mode="Auto", request=""):
    prompt = json.loads(Path(__file__).with_name("agent_prompt.json").read_text(encoding="utf-8"))
    prompt["standalone_node_types"] = list(CREATABLE)
    prompt["context"] = dict(selection=selection, nuke_version=version, current_gizmo=gizmo)
    prompt["requested_output"] = {
        "Auto": "For requests to create or edit nodes, return only the JSON plan. No tutorials, code blocks or how-to steps. For questions, answer in text.",
        "Explain": "Answer in plain text only. Do not propose a change.",
        "Nodes": "Propose a graph operation.",
        "Gizmo": "Generate a gizmo recipe.",
        "Plugin": "Generate a plugin recipe.",
    }[mode]
    if mode in ("Auto", "Nodes") and wants_creation(request):
        prompt["requested_output"] = (
            "The artist requested a build. Return one JSON action object matching the examples. "
            "NukeMCP runs the validated action in Nuke. Do not describe manual steps or call other tools. "
            "If missing input or unsupported, ask one short question or state the exact limitation.")
    return json.dumps(prompt, ensure_ascii=False)


# Only full, explicit commands typed into the composer qualify for local execution.
# Model replies, clipboard imports and saved conversations never enter this parser.
_NODE_TYPES = {kind.lower(): kind for kind in CREATABLE}
_NODE_TYPES.update({"merge": "Merge2", "shuffle": "Shuffle2", "color correct": "ColorCorrect",
                    "no op": "NoOp", "no-op": "NoOp"})
_PREFIX = r"(?:(?:can|could|would) you |i (?:want|need) you to )?(?:please )?(?:now )?"
_CREATE = _PREFIX + r"(?:create|make|add|insert|build) (?:(?:me|for me) )?(.+)"
_NAME = r"[A-Za-z_][A-Za-z_0-9]*"
_SETTING = r"(size|gamma|rotate|rotation)(?: (?:of|to)|\s*[:=])? (-?(?:\d+(?:\.\d+)?|\.\d+))"


def _knob(name):
    return "rotate" if name.lower() == "rotation" else name.lower()


def _create(part):
    match = re.fullmatch(
        r"(?:(?:a|an|one|new|another) )*(?P<kind>" + "|".join(map(re.escape, _NODE_TYPES)) + r")(?: nodes?)?"
        r"(?:(?: with| and set| set)? (?:the |its |a )?" + _SETTING + r")?", part, re.I)
    if match:
        kind, setting, value = match.groups()
        target = _NODE_TYPES[kind.lower()]
        plan = dict(action="create", target=target)
        if setting:
            plan["knobs"] = {_knob(setting): float(value)}
        return plan


def wants_creation(text):
    """Recognize an imperative for provider guidance, never for parsing a model reply."""
    return bool(re.fullmatch(_CREATE, " ".join(text.split()), re.I))


def local_plan(text, previous=None, selected=None):
    """Match complete commands or defer the entire request to the provider."""
    text = " ".join(text.split()).rstrip(".!?")
    text = re.sub(r" (?:please|for me|in nuke)$", "", text, flags=re.I)
    create = re.fullmatch(_CREATE, text, re.I)
    if create:
        body = create[1]
        after = re.fullmatch(r"(.+?) (?:after|and connect it to) ((?:the )?selected node|" + _NAME + r")", body, re.I)
        if after:
            body = after[1]
        parts = re.split(r"\s*,\s*(?:and )?|\s+and\s+(?!set )", body, flags=re.I)
        edits = []
        for part in parts:
            count = re.fullmatch(r"([0-9]{1,2}) (.+)", part)
            edit = _create(count[2] if count else part)
            if not edit:
                return None
            amount = int(count[1]) if count else 1
            if amount < 1 or len(edits) + amount > 16:
                raise ValueError("Request 1 to 16 nodes at a time.")
            edits.extend([edit] * amount)
        if after:
            if after[2].lower() in ("selected", "selection", "selected node", "the selected node"):
                source = selected() if selected else None
                if not source:
                    raise ValueError("Select one root node as the input.")
            elif after[2].lower() in ("it", "that"):
                if not previous:
                    raise ValueError("Which input node? Try: Add a Grade after Read1.")
                source = previous
            else:
                source = after[2]
            chain = dict(action="chain", source=source, classes=[edit["target"] for edit in edits])
            if any("knobs" in edit for edit in edits):
                chain["settings"] = [edit.get("knobs", {}) for edit in edits]
            return chain
        return edits[0] if len(edits) == 1 else dict(action="batch", edits=edits)

    connect = re.fullmatch(_PREFIX + r"connect (" + _NAME + r") to (" + _NAME +
                           r")(?: input ([01]))?(?: and (?:set|change) (?:its |the )?" + _SETTING + r")?", text, re.I)
    if connect:
        source, target, index, setting, value = connect.groups()
        wire = dict(action="connect", source=source, target=target, index=int(index or 0))
        if not setting:
            return wire
        change = dict(action="set", target=target, knob=_knob(setting), value=float(value))
        return dict(action="batch", edits=[wire, change])

    change = re.fullmatch(_PREFIX + r"(?:set|change) (" + _NAME + r")[. ]" + _SETTING, text, re.I)
    if change:
        name, knob, value = change.groups()
        if name.lower() in ("it", "its", "the"):
            name = previous
        if not name:
            raise ValueError("Which node should change? Try: Set Blur1 size to 12.")
        return dict(action="set", target=name, knob=_knob(knob), value=float(value))
    return None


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
