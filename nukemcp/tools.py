"""SDK-side declarations only. Never loaded in embedded Python."""
from dataclasses import dataclass
from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, create_model

from .graph import BATCH_ACTIONS, CREATABLE, DESTRUCTIVE, FIELDS

Name = Annotated[str, Field(pattern=r"^[A-Za-z_][A-Za-z_0-9]*$", max_length=256)]
Label = Annotated[str, Field(pattern=r"^[\w .,:()/-]*$", max_length=100)]
Names = Annotated[list[Name], Field(min_length=1, max_length=50)]
Coordinate = Annotated[int, Field(ge=-100000, le=100000)]
Index = Annotated[int, Field(ge=0, le=1)]
ClassName = Literal[CREATABLE]
Chain = Annotated[list[Literal["Blur", "Grade", "Transform", "NoOp"]], Field(min_length=1, max_length=8)]
Receipt = Annotated[str, Field(pattern="^[a-f0-9]{32}$")]
FIELDS_TYPES = dict(target=Name, name=Name, source=Name, names=Names, index=Index, label=Label,
                    classes=Chain, x=Coordinate, y=Coordinate, knob=Literal["gamma", "size", "rotate"],
                    value=Annotated[float, Field(ge=-360, le=500)], id=Receipt)


class Arguments(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


def schema(name, fields, action=None):
    params = {key: (FIELDS_TYPES[key], ...) for key in sorted(fields)}
    if action == "create":
        params["target"] = (ClassName, ...)
    return create_model(name, __base__=Arguments, **params)


@dataclass(frozen=True)
class Tool:
    command: str
    description: str
    args: type[Arguments]
    level: str = "read"


TOOLS = {}


def read(name, command, description, *fields):
    TOOLS[name] = Tool(command, description, schema(name, fields))


read("nuke_get_status", "status", "Query the Nuke main thread for runtime, PID, mode and permission.")
read("nuke_get_version", "version", "Get Nuke and embedded Python versions.")
read("nuke_get_application_mode", "mode", "Get GUI, Studio, NukeX and Assist flags.")
read("nuke_get_connection_status", "status", "Check authenticated bridge and main-thread readiness now.")
read("project_get_info", "project", "Get script name, modified flag, frame and node count.")
read("project_get_settings", "settings", "Get frame range, fps, format dimensions and pixel aspect.")
read("project_get_path", "path", "Read the current script path, which may be sensitive. Null if untitled.")
read("node_list", "nodes", "List node names and classes in the current graph context.")
read("node_get_selected", "selection", "List selected node names and classes.")
read("node_get_details", "details", "Get a root node's class, position and supported numeric knobs.", "name")
read("node_get_connections", "connections", "Get root node inputs and downstream sockets.", "name")
read("graph_analyze", "analyze", "Inspect direct input topology, terminals and isolated nodes. No deletion advice.")
read("viewer_get_info", "viewer", "Inspect active viewer and input metadata without capturing pixels.")
read("nuke_get_errors", "errors", "List nodes reporting errors. Does not force renders.")
read("nuke_get_logs", "logs", "Recent bridge events only. No application or filesystem log access.")
read("nuke_review_status", "receipt", "Get review state or approved result by private receipt ID.", "id")
read("roto_get_capabilities", "roto_capabilities", "Before rotoscoping, check Mocha Pro OFX, source size and current frame.", "source")

Pixel = Annotated[float, Field(ge=0)]
Vertex = Annotated[list[Pixel], Field(min_length=2, max_length=2)]


class RotoPlan(Arguments):
    source: Name
    frame: int
    points: Annotated[list[Vertex], Field(min_length=3, max_length=128,
        description="Ordered [x,y] outline in source pixels from bottom left. Do not repeat the first vertex.")]
    name: Annotated[Name, Field(max_length=64)] = "Mask"
    backend: Literal["auto", "mocha", "nuke"] = "auto"
    snap: Literal["off", "red", "green", "blue", "alpha"] = Field(default="off",
        description="Optional channel for local contrast snapping within four pixels of each vertex.")


TOOLS["roto_create"] = Tool(
    "roto", "Review one contour on the current frame. Auto prefers a connected Mocha Pro node with a "
    "manual Script Editor step. Native Nuke draws an editable shape directly. Check shape_created after approval.",
    RotoPlan, "review")

for alias, name in [("nuke_status", "nuke_get_status"), ("nuke_nodes", "node_list"),
                    ("nuke_selection", "node_get_selected")]:
    TOOLS[alias] = TOOLS[name]

for name, action, description in [
    ("project_save", "save", "Back up and overwrite the existing named .nk script."),
    ("node_create", "create", "Create one disconnected node. target is the class. For actual masks use roto_create."),
    ("node_set_knobs", "set", "Change one static knob: Blur size 0..500, Grade gamma 0.01..10 or Transform rotate -360..360."),
    ("node_connect", "connect", "Connect source to target input 0, or 1 for Merge2. May replace a wire."),
    ("node_disconnect", "disconnect", "Disconnect input 0 or Merge2 input 1."),
    ("node_delete", "delete", "Delete one supported root node."),
    ("node_set_position", "move", "Move a supported root node to x,y."),
    ("node_set_label", "label", "Set a plain-text label on a supported node."),
    ("graph_auto_layout", "layout", "Arrange named root nodes vertically in supplied order, anchored at first."),
    ("graph_create_backdrop", "backdrop", "Create a labelled backdrop around specified nodes."),
    ("graph_group_nodes", "group", "Collapse the exact current selection of supported root nodes into a group."),
    ("graph_create_chain", "chain", "Create 1-8 vertically connected nodes after source."),
    ("viewer_capture", "capture", "Request a JPEG from one supported Viewer framebuffer. Requires preview confirmation."),
]:
    level = "destructive" if action in DESTRUCTIVE else "review"
    TOOLS[name] = Tool(action, description + " Check the returned applied or pending state.",
                       schema(name, FIELDS[action], action), level)


def variant(action):
    args = schema(action + "Fields", FIELDS[action], action)
    return create_model(action.title(), __base__=args, action=(Literal[action], ...))


BatchEdit = Annotated[Union[tuple(variant(k) for k in BATCH_ACTIONS)], Field(discriminator="action")]


class BatchPlan(Arguments):
    edits: Annotated[list[BatchEdit], Field(min_length=1, max_length=16)]


TOOLS["graph_apply_edits"] = Tool(
    "batch", "Use one ordered batch to create nodes, connect existing nodes and set knobs, move or label them. "
    "Each edit needs action and target. Check applied or pending before continuing.", BatchPlan, "review")


class LegacyPlan(Arguments):
    plan: Annotated[Union[tuple(variant(k) for k in FIELDS if k not in DESTRUCTIVE)],
                    Field(discriminator="action")]


TOOLS["nuke_propose_edit"] = Tool("legacy", "Submit one structured edit for human review.", LegacyPlan, "review")

