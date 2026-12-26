from mcp.server.fastmcp import FastMCP

from .bridge import call

server = FastMCP("NukeMCP")


@server.tool()
def nuke_status() -> dict:
    """Inspect the connected Nuke runtime and application mode."""
    return call("status")


@server.tool()
def nuke_nodes() -> list:
    """List node names and classes in the current graph context."""
    return call("nodes")


@server.tool()
def nuke_selection() -> list:
    """List selected node names and classes."""
    return call("selection")


@server.tool()
def nuke_propose_edit(plan: dict) -> dict:
    """Queue ONE edit for human review. Pending never means applied.
    Exact plan keys by action:
    create: action, target (class Blur, Grade, Transform, Merge2, NoOp).
    chain: action, source (existing root name), classes (1-8 Grade, Blur, Transform or NoOp).
    Other actions target an existing root node name of those classes.
    move: action, target, x, y (integer coordinates).
    set: action, target, knob, value (Blur size 0..500, Grade gamma 0.01..10,
    Transform rotate -360..360; static numeric values only).
    connect: action, target, index, source (existing root node name).
    disconnect: action, target, index. Input index 0 or also 1 for Merge2.
    """
    return call("propose", plan)


def main():
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
