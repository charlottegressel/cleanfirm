"""Visual identity of the app: a grid-operator console (dark slate, amber and teal)."""
from __future__ import annotations

import matplotlib.pyplot as plt

BG, PANEL, LINE, TEXT, DIM = "#0b1220", "#121c2e", "#22314a", "#d5dde8", "#7d8ba1"
AMBER, TEAL, RED, BLUE, GREEN = "#ffb000", "#2ec4b6", "#ff5d5d", "#4ea8de", "#8bd17c"

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;600&family=IBM+Plex+Sans+Condensed:wght@400;600&display=swap');
html, body, [class*="css"], .stMarkdown, .stText, label, p, li {{
  font-family: 'IBM Plex Sans Condensed', 'Arial Narrow', sans-serif; }}
code, .mono, [data-testid="stMetricValue"], [data-testid="stDataFrame"] * {{
  font-family: 'IBM Plex Mono', 'Consolas', monospace !important; }}
.stApp {{ background:
  radial-gradient(circle at 1px 1px, #16233a 1px, transparent 0) 0 0 / 22px 22px, {BG}; }}
[data-testid="stSidebar"] {{ background: #0e1727; border-right: 1px solid {LINE}; }}
[data-testid="stHeader"] {{ background: transparent; }}
h1, h2, h3 {{ font-family: 'IBM Plex Mono', monospace !important; letter-spacing: .04em; text-transform: uppercase; }}
h2, h3 {{ font-size: .95rem !important; color: {AMBER} !important; border-bottom: 1px solid {LINE}; padding-bottom: .35rem; }}
.logo-card {{ background:#ffffff; border-radius:6px; padding:10px 12px; margin:-2.2rem 0 1.2rem 0; }}
.logo-card img {{ width:100%; display:block; }}
.app-header {{ margin:-2.6rem 0 1.1rem 0; padding:0 0 .7rem 0; border-bottom:2px solid {AMBER}; }}
.app-header .t {{ font-size:1.9rem; font-weight:600; color:{TEXT}; line-height:1.2; }}
.app-header .s {{ font-family:'IBM Plex Mono',monospace; font-size:.82rem; color:{DIM}; margin-top:.35rem; letter-spacing:.03em; }}
.console-bar {{ display:flex; justify-content:space-between; align-items:center; border:1px solid {LINE};
  background:{PANEL}; padding:.55rem .9rem; margin-bottom:.9rem; }}
.console-bar .title {{ font-family:'IBM Plex Mono',monospace; font-weight:600; letter-spacing:.12em; color:{TEXT}; }}
.console-bar .title b {{ color:{AMBER}; }}
.chips span {{ font-family:'IBM Plex Mono',monospace; font-size:.72rem; border:1px solid {LINE}; padding:.15rem .5rem;
  margin-left:.4rem; color:{DIM}; }}
.chips span.on {{ color:{TEAL}; border-color:{TEAL}; }}
.strip {{ display:grid; grid-template-columns:repeat(var(--n),1fr); gap:0; border:1px solid {LINE}; margin:.4rem 0 1rem; }}
.cell {{ padding:.6rem .8rem; border-right:1px solid {LINE}; background:{PANEL}; }}
.cell:last-child {{ border-right:none; }}
.cell .k {{ font-size:.68rem; letter-spacing:.14em; text-transform:uppercase; color:{DIM}; }}
.cell .v {{ font-family:'IBM Plex Mono',monospace; font-size:1.45rem; color:{TEXT}; line-height:1.3; }}
.cell .d {{ font-family:'IBM Plex Mono',monospace; font-size:.75rem; }}
.up {{ color:{RED}; }} .down {{ color:{TEAL}; }} .flat {{ color:{DIM}; }}
.note {{ border-left:3px solid {AMBER}; padding:.4rem .7rem; background:#141f33; color:{DIM}; font-size:.85rem; margin:.4rem 0 .8rem; }}
.stTabs [data-baseweb="tab-list"] {{ gap:0; border-bottom:1px solid {LINE}; }}
.stTabs [data-baseweb="tab"] {{ font-family:'IBM Plex Mono',monospace; text-transform:uppercase; letter-spacing:.08em;
  font-size:.78rem; border:1px solid {LINE}; border-bottom:none; background:{PANEL}; margin-right:-1px; padding:.45rem 1rem; }}
.stTabs [aria-selected="true"] {{ color:{AMBER} !important; border-top:2px solid {AMBER}; }}
.stButton button[kind="primary"] {{ font-family:'IBM Plex Mono',monospace; letter-spacing:.12em; border-radius:0;
  background:{AMBER}; color:#121212; border:none; }}
.stButton button, .stDownloadButton button {{ border-radius:0; font-family:'IBM Plex Mono',monospace; }}
div[data-baseweb="input"], div[data-baseweb="select"] > div {{ border-radius:0 !important; }}
.streamlit-expanderHeader, [data-testid="stExpander"] summary {{ font-family:'IBM Plex Mono',monospace; }}
</style>
"""


def console_bar(title: str, chips: list[tuple[str, bool]]) -> str:
    c = "".join(f'<span class="{"on" if on else ""}">{t}</span>' for t, on in chips)
    return f'<div class="console-bar"><div class="title">{title}</div><div class="chips">{c}</div></div>'


def strip(cells: list[tuple[str, str, str, str]]) -> str:
    """cells: (label, value, delta text, direction 'up'|'down'|'flat')."""
    html = "".join(f'<div class="cell"><div class="k">{k}</div><div class="v">{v}</div>'
                   f'<div class="d {cls}">{d}</div></div>' for k, v, d, cls in cells)
    return f'<div class="strip" style="--n:{len(cells)}">{html}</div>'


def mpl():
    plt.rcParams.update({
        "figure.facecolor": BG, "axes.facecolor": PANEL, "savefig.facecolor": BG,
        "axes.edgecolor": LINE, "axes.labelcolor": DIM, "xtick.color": DIM, "ytick.color": DIM,
        "text.color": TEXT, "axes.titlecolor": TEXT, "axes.grid": True, "grid.color": LINE, "grid.linewidth": .6,
        "axes.spines.top": False, "axes.spines.right": False, "font.family": "monospace", "font.size": 8.5,
        "legend.frameon": False, "axes.titlesize": 9, "axes.titleweight": "bold", "axes.titlelocation": "left",
    })


def logo_card() -> str:
    """Institution logo on a white card (the logo is drawn for light backgrounds)."""
    import base64
    from pathlib import Path
    p = Path(__file__).parent / "assets" / "logo.png"
    if not p.exists():
        return ""
    b = base64.b64encode(p.read_bytes()).decode()
    return f'<div class="logo-card"><img src="data:image/png;base64,{b}" alt="logo"></div>'


def app_header(title: str, subtitle: str) -> str:
    return f'<div class="app-header"><div class="t">{title}</div><div class="s">{subtitle}</div></div>'
