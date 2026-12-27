"""Reviewed single-frame contours. Only the host calls these functions."""
import math
import re

# Never accept a node class, menu command or script from an agent.
_MOCHA = re.compile(
    r"OFX[._]?(?:com|net)[._](?:borisfx|imagineersystems)[._](?:mocha[._])?"
    r"mocha[._]?pro(?:[._]?plugin)?(?:[._]?v?\d+(?:[._]\d+)*)?", re.I)
_MENUS = ("Boris FX Mocha/Mocha Pro", "Boris FX/Mocha Pro", "Imagineer Systems/Mocha Pro")


def mocha_class(nuke):
    names = set(dir(nuke.nodes))
    try:
        names.update(nuke.plugins(nuke.ALL | nuke.NODIR | nuke.REGISTERED, "OFX*"))
    except (AttributeError, TypeError, RuntimeError):
        pass
    try:
        names.update(node.Class() for node in nuke.allNodes())
    except (AttributeError, RuntimeError):
        pass
    for path in _MENUS:
        try:
            item = nuke.toolbar("Nodes").findItem(path)
            if item:
                # Inspect only literal class names. Never invoke a menu script.
                names.update(re.findall(r"\bOFX[\w.]+", item.script()))
        except (AttributeError, TypeError, RuntimeError):
            pass
    matches = [name for name in names if isinstance(name, str) and len(name) <= 128 and _MOCHA.fullmatch(name)]
    return max(matches, key=lambda s: (tuple(map(int, re.findall(r"\d+", s))), s), default=None)


def capabilities(nuke, source):
    plugin = mocha_class(nuke)
    return dict(source=source.fullName(), width=source.width(), height=source.height(),
                frame=nuke.frame(), mocha_class=plugin, preferred="mocha" if plugin else "nuke",
                units="Image pixels from bottom left. Supply ordered vertices without repeating the first.",
                mocha_step="Run the prepared contour in Mocha Pro's Script Editor on the matching frame."
                if plugin else "No supported Mocha Pro OFX class detected. Native Roto is available.")


def check_outline(points, width, height):
    if not isinstance(points, list) or not 3 <= len(points) <= 128:
        raise ValueError("Supply 3 to 128 ordered outline points")
    for point in points:
        if (not isinstance(point, list) or len(point) != 2 or
                any(type(v) not in (int, float) or not 0 <= v <= limit
                    for v, limit in zip(point, (width, height)))):
            raise ValueError("Expected [x, y] pairs in source image pixels")
    area = sum(x * points[i-1][1] - y * points[i-1][0] for i, (x, y) in enumerate(points))
    if not area or len(set(map(tuple, points))) != len(points):
        raise ValueError("Use distinct vertices enclosing an area. The last edge closes automatically.")


def resolve(nuke, source, plan):
    if set(plan) != {"action", "source", "frame", "name", "backend", "points", "snap"}:
        raise ValueError("Unexpected roto fields")
    if not isinstance(plan["name"], str) or not re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]{0,63}", plan["name"]):
        raise ValueError("Use a short shape name with letters, digits and underscores")
    if type(plan["frame"]) is not int or plan["frame"] != nuke.frame():
        raise ValueError("Return to the requested frame or request a fresh contour")
    if plan["backend"] not in ("auto", "mocha", "nuke") or plan["snap"] not in ("off", "red", "green", "blue", "alpha"):
        raise ValueError("Unknown roto method or edge channel")
    width, height = source.width(), source.height()
    check_outline(plan["points"], width, height)
    plugin = None if plan["backend"] == "nuke" else mocha_class(nuke)
    if plan["backend"] == "mocha" and not plugin:
        raise ValueError("Mocha Pro OFX was not detected. Check the plugin or choose native Nuke.")
    return source, plugin, width, height


def snap_points(nuke, source, points, channel, width, height):
    """Follow local contrast across each outline normal within four pixels."""
    result = []
    for i, (x, y) in enumerate(points):
        a, b = points[i-1], points[(i+1) % len(points)]
        dx, dy = a[1] - b[1], b[0] - a[0]
        length = math.hypot(dx, dy)
        dx, dy = dx / length, dy / length
        best, previous, chosen = 1e-6, None, [x, y]
        for offset in range(-4, 5):
            u, v = x + dx * offset, y + dy * offset
            if not (0 <= u < width and 0 <= v < height):
                continue
            value = nuke.sample(source, "rgba." + channel, u, v)
            if previous is not None:
                score = abs(value - previous) / (1 + 0.1 * abs(offset - 0.5))
                if score > best:
                    best, chosen = score, [u - dx * 0.5, v - dy * 0.5]
            previous = value
        result.append(chosen)
    check_outline(result, width, height)
    return result


def apply(nuke, root, plan, before):
    source, plugin, width, height = before
    points = plan["points"]
    if plan["snap"] != "off":
        points = snap_points(nuke, source, points, plan["snap"], width, height)
    with root:
        try:
            node = getattr(nuke.nodes, plugin or "Roto")(inputs=[source])
        except (AttributeError, RuntimeError) as exc:
            if plugin:
                raise ValueError("Cannot start Mocha Pro. Check its license or retry with backend nuke.") from exc
            raise
        try:
            if node.input(0) != source:
                raise ValueError("Could not connect the source")
            if not plugin:
                from nuke import rotopaint
                curves = node["curves"]
                shape = rotopaint.Shape(curves, *map(tuple, points))
                shape.name = plan["name"]
                curves.rootLayer.append(shape)
                curves.changed()
        except Exception:
            nuke.delete(node)
            raise
    result = dict(created=[node.fullName()], backend="mocha" if plugin else "nuke",
                  source=plan["source"], frame=plan["frame"], name=plan["name"],
                  vertices=len(points), shape_created=not plugin)
    if plugin:
        result.update(next="Mocha node connected. Finish the contour in Mocha Pro's Script Editor.",
                      points=points)
    return result


def mocha_script(result):
    """Fixed local template for the artist to review inside Mocha. No remote code."""
    return """# NukeMCP - verify the source clip and select the frame matching Nuke %d first.
from mocha.project import get_current_project, BezierControlPointData, View
from mocha.ui import get_current_frame
project = get_current_project()
frame = get_current_frame()
points = %r
data = tuple(BezierControlPointData(active=True, corner=True, x=float(x), y=float(y),
    edge_width=0.0, edge_angle_ratio=0.0, handle_offset_backward=(0.0, 0.0),
    handle_offset_forward=(0.0, 0.0)) for x, y in points)
layer = project.add_layer(project.default_trackable_clip, name=%r, frame_number=frame, view=0)
layer.add_bezier_contour(float(frame), data, View(0))
""" % (result["frame"], result["points"], result["name"])
