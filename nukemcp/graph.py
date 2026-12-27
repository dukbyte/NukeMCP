"""One reviewed graph operation at a time, exclusively on the GUI thread."""
import re
import shutil
import time
import uuid
from collections import OrderedDict
from pathlib import Path
from copy import deepcopy

CLASSES = ("Blur", "Grade", "Transform", "Merge2", "NoOp")
CREATABLE = CLASSES + ("Constant", "Dot", "Roto", "ColorCorrect", "Shuffle2", "Sharpen",
                       "Crop", "Reformat", "Invert", "Premult", "Unpremult", "Defocus")
RANGES = {("Blur", "size"): (0, 500), ("Grade", "gamma"): (0.01, 10),
          ("Transform", "rotate"): (-360, 360)}
BATCH_ACTIONS = ("create", "connect", "disconnect", "set", "move", "label")
AUTO_ACTIONS = BATCH_ACTIONS + ("batch", "chain", "layout", "backdrop")
DESTRUCTIVE = ("delete", "save", "group", "capture")
FIELDS = {"save": set(), "capture": set(), "delete": {"target"}, "label": {"target", "label"},
          "group": {"names"}, "layout": {"names"}, "backdrop": {"names", "label"},
          "chain": {"source", "classes"}, "create": {"target"}, "set": {"target", "knob", "value"},
          "move": {"target", "x", "y"}, "connect": {"target", "source", "index"},
          "disconnect": {"target", "index"}}


def lookup(nuke, name):
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*", name):
        raise ValueError("Expected a root-level node name")
    node = nuke.toNode(name)
    if node is None or node.fullName() != name:
        raise ValueError("Node unavailable")
    return node


def validate_value(kind, name, value):
    bounds = RANGES.get((kind, name))
    if not bounds or type(value) not in (float, int) or not bounds[0] <= value <= bounds[1]:
        raise ValueError("Unsupported knob or value")


def resolve(nuke, plan):
    action = plan.get("action")
    if action == "roto":
        from . import roto
        return roto.resolve(nuke, lookup(nuke, plan.get("source")), plan)
    if action == "batch":
        edits = plan.get("edits")
        if set(plan) != {"action", "edits"} or not isinstance(edits, list) or not 1 <= len(edits) <= 16:
            raise ValueError("A batch needs 1 to 16 edits")
        snapshots = []
        for edit in edits:
            if not isinstance(edit, dict) or edit.get("action") not in BATCH_ACTIONS:
                raise ValueError("Batch supports create, connect, disconnect, set, move and label only")
            snapshots.append(resolve(nuke, edit))
        return tuple(snapshots)
    if not isinstance(action, str) or action not in FIELDS:
        raise ValueError("Unexpected operation or fields")
    fields = FIELDS[action] | {"action"}
    if action == "create" and "knobs" in plan:
        fields.add("knobs")
    if action == "chain" and "settings" in plan:
        fields.add("settings")
    if set(plan) != fields:
        raise ValueError("Unexpected operation or fields")
    target = plan.get("target")
    if action == "create":
        if target not in CREATABLE:
            raise ValueError("Unsupported node class")
        values = plan.get("knobs", {})
        if not isinstance(values, dict):
            raise ValueError("Expected numeric node settings")
        for knob, value in values.items():
            validate_value(target, knob, value)
        return (nuke.root(),)

    if action == "save":
        path = Path(nuke.root().name())
        if not path.is_absolute() or path.suffix.lower() != ".nk" or path.is_symlink() or not path.is_file():
            raise ValueError("Save requires an existing named .nk script")
        return str(path), path.stat().st_mtime_ns
    if action == "capture":
        viewer = nuke.activeViewer()
        if not viewer:
            raise ValueError("No active Viewer")
        return viewer.node(), viewer.activeInput(), nuke.frame()
    if action in ("label", "backdrop"):
        if not isinstance(plan["label"], str) or not re.fullmatch(r"[\w .,:()/-]{0,100}", plan["label"]):
            raise ValueError("Use a short plain-text label")
    if action in ("group", "layout", "backdrop"):
        names = plan["names"]
        if not isinstance(names, list) or not 1 <= len(names) <= 50 or len(set(names)) != len(names):
            raise ValueError("Choose 1-50 unique root nodes")
        nodes = [lookup(nuke, name) for name in names]
        if action == "group" and (any(n.Class() not in CLASSES for n in nodes) or
                set(names) != {n.fullName() for n in nuke.selectedNodes()}):
            raise ValueError("Group only the exact selected set of supported nodes")
        return tuple((n, n.xpos(), n.ypos()) for n in nodes)

    if action == "chain":
        classes = plan["classes"]
        if (not isinstance(classes, list) or not 1 <= len(classes) <= 8 or
                any(kind not in ("Grade", "Blur", "Transform", "NoOp") for kind in classes)):
            raise ValueError("Expected 1 to 8 supported single-input nodes")
        settings = plan.get("settings", [{} for _ in classes])
        if not isinstance(settings, list) or len(settings) != len(classes):
            raise ValueError("Expected one settings object per node")
        for kind, values in zip(classes, settings):
            if not isinstance(values, dict):
                raise ValueError("Expected numeric node settings")
            for knob, value in values.items():
                validate_value(kind, knob, value)
        source = lookup(nuke, plan["source"])
        return source, source.xpos(), source.ypos()

    node = lookup(nuke, target)
    kind = node.Class()
    if kind not in CLASSES:
        raise ValueError("Unsupported target")
    if action == "label":
        return node, node["label"].value()
    if action == "delete":
        return node, node.Class(), tuple(node.input(i) for i in range(node.inputs())), tuple(node.dependent())
    if action == "move":
        if any(type(plan[k]) is not int or abs(plan[k]) > 100000 for k in ("x", "y")):
            raise ValueError("Invalid position")
        return node, node.xpos(), node.ypos()
    if action == "set":
        name, value = plan["knob"], plan["value"]
        validate_value(kind, name, value)
        knob = node[name]
        if knob.isAnimated() or knob.hasExpression():
            raise ValueError("Animated or expression-driven knob")
        return node, knob.value()
    index = plan["index"]
    if type(index) is not int or not 0 <= index < (2 if kind == "Merge2" else 1):
        raise ValueError("Unsupported input")
    source = lookup(nuke, plan["source"]) if action == "connect" else None
    if source is not None and (source == node or not node.canSetInput(index, source)):
        raise ValueError("Invalid connection")
    return node, node.input(index), source


class Review:
    """FIFO for external proposals. Local chat cannot accidentally approve an earlier client."""
    def __init__(self):
        self.queue = OrderedDict()
        self.results = OrderedDict()
        self.auto_accept = False
        self.deciding = False

    def expire(self):
        now = time.monotonic()
        for uid, (_, _, stamp) in list(self.queue.items()):
            if now - stamp > 300:
                self.queue.pop(uid)
                self.finish(uid, "expired")
        while self.results and (len(self.results) > 64 or now - next(iter(self.results.values()))[0] > 300):
            self.results.popitem(last=False)

    @property
    def pending(self):
        self.expire()
        return next(iter(self.queue.values()))[0] if self.queue else None

    @pending.setter
    def pending(self, value):
        if value is None:
            self.queue.clear()

    def describe(self):
        uid, ((plan, _, before), owner, _) = next(iter(self.queue.items()))
        details = dict(id=uid, client=owner, plan=plan, queued=len(self.queue))
        if plan["action"] == "roto":
            details["method"] = before[1] or "Native Nuke Roto"
            details["mocha"] = bool(before[1])
        if plan["action"] == "save":
            details["overwrite"] = before[0]
        if plan["action"] in DESTRUCTIVE:
            details["permission"] = "sensitive / destructive"
        return details

    def finish(self, uid, state, result=None):
        self.results[uid] = (time.monotonic(), dict(id=uid, state=state, result=result))

    def result(self, uid):
        self.expire()
        if uid in self.queue:
            return {"id": uid, "state": "pending"}
        if uid not in self.results:
            raise ValueError("Unknown or expired review receipt")
        return self.results[uid][1]

    def propose(self, nuke, plan, owner="local"):
        self.expire()
        if self.deciding or len(self.queue) >= 16 or (owner == "local" and self.queue):
            raise ValueError("Review the existing proposal first")
        if not isinstance(plan, dict):
            raise ValueError("Expected an operation")
        uid = uuid.uuid4().hex
        self.queue[uid] = ((deepcopy(plan), nuke.root(), resolve(nuke, plan)), owner, time.monotonic())
        if self.auto_accept and plan["action"] in AUTO_ACTIONS and len(self.queue) == 1:
            self.decide(nuke, True, uid)
            return self.result(uid)
        return {"state": "pending", "id": uid, "queued": len(self.queue),
                "next": "Review in Nuke. Poll nuke_review_status, then continue remaining tasks."}

    def decide(self, nuke, approve, expected=None):
        self.expire()
        if self.deciding or not self.queue or (expected and next(iter(self.queue)) != expected):
            raise ValueError("Review expired or changed")
        uid, ((plan, root, before), _, _) = self.queue.popitem(last=False)
        if not approve:
            self.finish(uid, "rejected")
            return
        self.deciding = True
        try:
            if root != nuke.root() or before != resolve(nuke, plan):
                raise ValueError("Graph changed. Request a fresh proposal.")
            result = self.apply(nuke, plan, root, before)
            receipt = result or {"action": plan["action"]}
            if plan["action"] == "roto":
                # Keep any image-derived contour coordinates in the artist's UI only.
                receipt = dict(receipt)
                receipt.pop("points", None)
            self.finish(uid, "applied", receipt)
            return result
        except Exception:
            self.finish(uid, "failed")
            raise
        finally:
            self.deciding = False

    @staticmethod
    def apply(nuke, plan, root, before):
        action = plan["action"]
        if action == "save":
            path = Path(before[0])
            backup = path.with_name(path.name + "." + uuid.uuid4().hex + ".bak")
            with path.open("rb") as src, backup.open("xb") as dst:
                shutil.copyfileobj(src, dst)
            if nuke.scriptSave() is False:
                raise ValueError("Nuke declined save")
            return {"saved": True, "backup": backup.name}
        if action == "capture":
            from .capture import capture
            return capture()
        node = before[0]
        undo = nuke.Undo()
        undo.begin("NukeMCP " + action)
        try:
            if action == "roto":
                from . import roto
                return roto.apply(nuke, root, plan, before)
            if action == "batch":
                created = []
                for index, edit in enumerate(plan["edits"], 1):
                    try:
                        # Earlier edits can change which connections are legal.
                        if edit["action"] == "create":
                            created.append(Review.create(nuke, root, edit, len(created)))
                        else:
                            Review.modify(edit, resolve(nuke, edit))
                    except Exception as exc:
                        raise ValueError("Edit %d failed. Check the graph and undo any partial batch." % index) from exc
                result = {"applied": len(plan["edits"])}
                if created:
                    result["created"] = created
                return result
            if action == "layout":
                x, y = before[0][1:]
                for i, (item, _, _) in enumerate(before):
                    item.setXYpos(x, y + i * 100)
            elif action == "backdrop":
                x, y = min(n[1] for n in before) - 40, min(n[2] for n in before) - 80
                right = max(xp + item.screenWidth() for item, xp, _ in before)
                bottom = max(yp + item.screenHeight() for item, _, yp in before)
                with root:
                    nuke.nodes.BackdropNode(xpos=x, ypos=y, bdwidth=right-x+40,
                                            bdheight=bottom-y+40, label=plan["label"])
            elif action == "group":
                nuke.collapseToGroup(False)
            elif action == "delete":
                nuke.delete(node)
            elif action == "chain":
                created = []
                with root:
                    for i, kind in enumerate(plan["classes"], 1):
                        child = getattr(nuke.nodes, kind)(inputs=[node])
                        if "settings" in plan:
                            for knob, value in plan["settings"][i - 1].items():
                                child[knob].setValue(value)
                        child.setXYpos(before[1], before[2] + i * 100)
                        created.append(child.fullName())
                        node = child
                return {"created": created, "source": plan["source"]}
            elif action == "create":
                return {"created": [Review.create(nuke, root, plan)]}
            else:
                Review.modify(plan, before)
        finally:
            undo.end()

    @staticmethod
    def create(nuke, root, plan, offset=0):
        with root:
            created = getattr(nuke.nodes, plan["target"])(inputs=[])
            if offset:
                created.setXYpos(created.xpos() + offset * 130, created.ypos())
            for knob, value in plan.get("knobs", {}).items():
                created[knob].setValue(value)
            return created.fullName()

    @staticmethod
    def modify(plan, before):
        node = before[0]
        action = plan["action"]
        if action == "move":
            node.setXYpos(plan["x"], plan["y"])
        elif action == "label":
            node["label"].setValue(plan["label"])
        elif action == "set":
            node[plan["knob"]].setValue(plan["value"])
        elif action in ("connect", "disconnect"):
            if not node.setInput(plan["index"], before[2]):
                raise ValueError("Nuke refused the connection")
        else:
            raise ValueError("Unsupported edit")


review = Review()
