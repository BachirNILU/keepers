"""Read-only MCP server: lets any MCP client (an IDE, a desktop assistant) search the library.
It has no tool that writes."""

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from keepers import agreement, search
from keepers.config import settings
from keepers.library import Library

mcp = MCPServer("keepers", instructions="Search and read a photo library. Read-only.")
READ_ONLY = ToolAnnotations(read_only_hint=True, destructive_hint=False, open_world_hint=False)
FIELDS = ("id", "name", "folder", "taken_at", "lens", "focal_length", "aperture", "iso", "caption",
          "keywords", "decision", "suggestion")  # fmt: skip


def library() -> Library:
    return Library(settings().db)


@mcp.tool(annotations=READ_ONLY)
def search_photos(query: str, limit: int = 10) -> list[dict]:
    """Find photos by description and settings, e.g. 'fog over water 85mm 2025 picks'."""
    found = search.search(library(), query, limit=max(1, min(limit, 50)))["results"]
    return [{k: p[k] for k in FIELDS} | {"why": p["why"]} for p in found]


@mcp.tool(annotations=READ_ONLY)
def get_photo(photo_id: int) -> dict:
    """Everything Keepers knows about one photo (no pixels, no GPS position)."""
    p = library().photo(photo_id)
    if not p:
        raise ValueError(f"no photo {photo_id}")
    return {k: v for k, v in p.items() if k not in ("path", "mtime")}


@mcp.tool(annotations=READ_ONLY)
def library_stats() -> dict:
    """Counts per folder, and how well suggestions agree with the photographer's choices."""
    lib = library()
    return {"folders": lib.folders(), "agreement": agreement.compare(lib)}


def main() -> None:
    mcp.run()
