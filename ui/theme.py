"""Renkler ve yazı tipleri (tasarım dokümanı: siyah tema, koyu kırmızı vurgu)."""
import sys

BG = "#000000"
WINDOW = "#0a0a0a"
PANEL = "#141414"
PANEL_DARK = "#0f0f0f"
CHIP = "#1a1a1a"
BORDER = "#262626"
BORDER_LIGHT = "#3d3d3d"
ACCENT = "#8b1e2b"
ACCENT_LINE = "#b3303f"
ACCENT_HOVER = "#a32533"
TEXT = "#f0e6d2"
MUTED = "#a09b8c"
DIM = "#8a867c"
GOOD = "#7fd18b"
WHITE = "#ffffff"
BAN = "#d44242"

LANE_COLORS = {"top": "#e08a3c", "jungle": "#5cb85c", "middle": "#9b8cf2", "bottom": "#e6c04a", "utility": "#4fc3d9"}
TREE_COLORS = {8000: "#c8aa6e", 8100: "#d44242", 8200: "#9faafc", 8400: "#a1d586", 8300: "#49aab9"}
SHARD_COLOR = "#c8aa6e"

FAMILY = "Segoe UI" if sys.platform == "win32" else "DejaVu Sans"


def font(size: int = 10, weight: str = "normal"):
    return (FAMILY, size, weight)
