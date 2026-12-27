"""Main-thread reads and bounded diagnostics. No Nuke or Qt imports."""
from collections import deque
import os
import platform
import re
import time

from .graph import RANGES, review, lookup

READS = ("status", "nodes", "selection", "version", "mode", "project", "settings", "path",
         "details", "connections", "analyze", "viewer", "errors", "logs", "receipt", "roto_capabilities")
AUDIT = deque(maxlen=100)
LEVELS = ("read", "review", "destructive")


def permission():
    level = os.getenv("NUKEMCP_PERMISSION", "review")
    return level if level in LEVELS else "read"


def record(event, outcome):
    AUDIT.append(dict(time=int(time.time()), event=event, outcome=outcome))


def simple(node):
    return {"name": node.fullName(), "class": node.Class()}


def inputs(node):
    return [{"index": i, "source": source.fullName()} for i in range(node.inputs())
            if (source := node.input(i)) is not None]


def inspect_graph(nuke, command, args=None):
    args = {} if args is None else args
    required = {"details": "name", "connections": "name", "receipt": "id", "roto_capabilities": "source"}.get(command)
    if not isinstance(args, dict) or set(args) != ({required} if required else set()):
        raise ValueError("Unexpected query fields")
    if command not in READS:
        raise ValueError("Unknown command")
    if command == "roto_capabilities":
        from .roto import capabilities
        return capabilities(nuke, lookup(nuke, args["source"]))
    if command == "receipt":
        if not re.fullmatch("[a-f0-9]{32}", args["id"]):
            raise ValueError("Invalid receipt")
        return review.result(args["id"])
    if command == "logs":
        return list(AUDIT)
    if command in ("mode", "status", "version"):
        mode = dict(gui=bool(nuke.GUI), studio=bool(nuke.env.get("studio")),
                    nukex=bool(nuke.env.get("nukex")), assist=bool(nuke.env.get("assist")))
        version = dict(version=nuke.NUKE_VERSION_STRING, python=platform.python_version())
        if command == "version":
            return version
        if command == "mode":
            return mode
        return dict(**mode, **version, pid=os.getpid(), ready=True, permission=permission(),
                    auto_accept=review.auto_accept and permission() != "read")
    if command in ("nodes", "selection"):
        return [simple(n) for n in (nuke.selectedNodes() if command == "selection" else nuke.allNodes())]
    if command in ("project", "settings", "path"):
        root = nuke.root()
        if command == "path":
            return {"path": root.name() if root.name() != "Root" else None}
        if command == "project":
            return dict(name=os.path.basename(root.name()), modified=bool(nuke.modified()),
                        frame=nuke.frame(), node_count=len(nuke.allNodes()))
        fmt = root.format()
        return dict(first=root.firstFrame(), last=root.lastFrame(), fps=root["fps"].value(),
                    width=fmt.width(), height=fmt.height(), pixel_aspect=fmt.pixelAspect())
    if command == "viewer":
        viewer = nuke.activeViewer()
        if viewer is None:
            return {"active": False}
        return dict(active=True, name=viewer.node().fullName(), index=viewer.activeInput(),
                    frame=nuke.frame(), inputs=inputs(viewer.node()))
    if command == "errors":
        return [simple(n) for n in nuke.allNodes() if n.hasError()]
    if command == "analyze":
        nodes = nuke.allNodes()
        edges = {n.fullName(): inputs(n) for n in nodes}
        used = {e["source"] for values in edges.values() for e in values}
        return dict(count=len(edges), inputs=edges, terminal=sorted(set(edges) - used),
                    isolated=sorted(k for k, v in edges.items() if not v and k not in used))
    node = lookup(nuke, args["name"])
    if command == "details":
        knobs = {name: node[name].value() for kind, name in RANGES if kind == node.Class()}
        return dict(**simple(node), x=node.xpos(), y=node.ypos(), knobs=knobs)
    outputs = [{"target": other.fullName(), "index": edge["index"]} for other in nuke.allNodes()
               for edge in inputs(other) if edge["source"] == node.fullName()]
    return dict(inputs=inputs(node), outputs=outputs)
