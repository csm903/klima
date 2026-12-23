"""Pure rendering: data and a Frame in, styled text out. No widgets, no I/O."""

from klima.views.compare import render_compare
from klima.views.dashboard import render_dashboard
from klima.views.frame import Frame
from klima.views.help import render_help
from klima.views.home import render_home
from klima.views.hourly import render_hourly
from klima.views.info import render_info

__all__ = [
    "Frame",
    "render_compare",
    "render_dashboard",
    "render_help",
    "render_home",
    "render_hourly",
    "render_info",
]
