from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import Response

router = APIRouter(tags=["widget"])

_SCRIPT = (Path(__file__).resolve().parents[2] / "static" / "widget.js").read_bytes()


@router.get("/widget.js", include_in_schema=False)
async def widget_script() -> Response:
    """The embeddable chat widget. Sites load it with a <script> tag; see the admin console's Embed tab."""
    return Response(
        _SCRIPT,
        media_type="text/javascript; charset=utf-8",
        headers={"Cache-Control": "public, max-age=300", "X-Content-Type-Options": "nosniff"},
    )
