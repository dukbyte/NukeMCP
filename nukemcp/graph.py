"""One reviewed graph operation at a time, exclusively on the GUI thread."""
import re
from copy import deepcopy

CLASSES = ("Blur", "Grade", "Transform", "Merge2", "NoOp")
RANGES = {("Blur", "size"): (0, 500), ("Grade", "gamma"): (0.01, 10),
          ("Transform", "rotate"): (-360, 360)}
FIELDS = {"chain": {"source", "classes"}, "create": {"target"}, "set": {"target", "knob", "value"},
          "move": {"target", "x", "y"}, "connect": {"target", "source", "index"},
          "disconnect": {"target", "index"}}


def resolve(nuke, plan):
    action = plan.get("action")
    if action not in FIELDS or set(plan) != FIELDS[action] | {"action"}:
        raise ValueError("Unexpected operation or fields")
    target = plan.get("target")
    if action == "create":
        if target not in CLASSES:
            raise ValueError("Unsupported node class")
        return (nuke.root(),)

    def lookup(name):
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*", name):
            raise ValueError("Expected a root-level node name")
        node = nuke.toNode(name)
        if node is None or node.fullName() != name:
            raise ValueError("Node unavailable")
        return node

    if action == "chain":
        classes = plan["classes"]
        if (not isinstance(classes, list) or not 1 <= len(classes) <= 8 or
                any(kind not in ("Grade", "Blur", "Transform", "NoOp") for kind in classes)):
            raise ValueError("Expected 1 to 8 supported single-input nodes")
        source = lookup(plan["source"])
        return source, source.xpos(), source.ypos()

    node = lookup(target)
    kind = node.Class()
    if kind not in CLASSES:
        raise ValueError("Unsupported target")
    if action == "move":
        if any(type(plan[k]) is not int or abs(plan[k]) > 100000 for k in ("x", "y")):
            raise ValueError("Invalid position")
        return node, node.xpos(), node.ypos()
    if action == "set":
        name, value = plan["knob"], plan["value"]
        bounds = RANGES.get((kind, name))
        if not bounds or type(value) not in (float, int) or not bounds[0] <= value <= bounds[1]:
            raise ValueError("Unsupported knob or value")
        knob = node[name]
        if knob.isAnimated() or knob.hasExpression():
            raise ValueError("Animated or expression-driven knob")
        return node, knob.value()
    index = plan["index"]
    if type(index) is not int or not 0 <= index < (2 if kind == "Merge2" else 1):
        raise ValueError("Unsupported input")
    source = lookup(plan["source"]) if action == "connect" else None
    if source is not None and (source == node or not node.canSetInput(index, source)):
        raise ValueError("Invalid connection")
    return node, node.input(index), source


class Review:
    pending = None

    def propose(self, nuke, plan):
        if self.pending:
            raise ValueError("Review the existing proposal first")
        if not isinstance(plan, dict):
            raise ValueError("Expected an operation")
        self.pending = (deepcopy(plan), nuke.root(), resolve(nuke, plan))
        return {"state": "pending", "next": "Use NukeMCP > Review edit in Nuke"}

    def decide(self, nuke, approve):
        plan, root, before = self.pending
        self.pending = None
        if not approve:
            return
        if root != nuke.root() or before != resolve(nuke, plan):
            raise ValueError("Graph changed. Request a fresh proposal.")
        action = plan["action"]
        node = before[0]
        undo = nuke.Undo()
        undo.begin("NukeMCP " + action)
        try:
            if action == "chain":
                created = []
                with root:
                    for i, kind in enumerate(plan["classes"], 1):
                        child = getattr(nuke.nodes, kind)(inputs=[node])
                        child.setXYpos(before[1], before[2] + i * 100)
                        created.append(child.fullName())
                        node = child
                return {"created": created, "source": plan["source"]}
            if action == "create":
                with root:
                    getattr(nuke.nodes, plan["target"])(inputs=[])
            elif action == "move":
                node.setXYpos(plan["x"], plan["y"])
            elif action == "set":
                node[plan["knob"]].setValue(plan["value"])
            elif not node.setInput(plan["index"], before[2]):
                raise ValueError("Nuke refused the connection")
        finally:
            undo.end()


review = Review()
