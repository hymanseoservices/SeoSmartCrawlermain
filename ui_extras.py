"""
ui_extras.py — additive, display-only helpers (CSS + metric chips + step headers)
for SEO Smart Crawler's upgraded layout.

Is file mein koi crawl / database / extraction logic nahi hai.
"""
from html import escape

import streamlit as st

import ui_layout

# Category -> chip colour name (see .mc-* CSS below)
CATEGORY_COLORS = {
    "Info": "blue", "Admin": "amber", "Sales": "green", "Marketing": "purple",
    "Names": "teal", "Support": "pink", "Other": "slate",
}

# Category -> (background, text) for spreadsheet "Type" cells.
CATEGORY_BADGES = {
    "Info": ("#dbeafe", "#1e40af"), "Admin": ("#fef3c7", "#92400e"), "Sales": ("#d1fae5", "#065f46"),
    "Marketing": ("#ede9fe", "#5b21b6"), "Names": ("#ccfbf1", "#115e59"),
    "Support": ("#fce7f3", "#9d174d"), "Other": ("#e2e8f0", "#334155"),
}

_CHIP_TOKENS = {
    "Light": {
        "CHIP_BLUE": "#1d4ed8", "CHIP_GREEN": "#047857", "CHIP_AMBER": "#b45309", "CHIP_TEAL": "#0f766e",
        "CHIP_PURPLE": "#6d28d9", "CHIP_PINK": "#be185d", "CHIP_SLATE": "#475569",
    },
    "Dark": {
        "CHIP_BLUE": "#93c5fd", "CHIP_GREEN": "#6ee7b7", "CHIP_AMBER": "#fcd34d", "CHIP_TEAL": "#5eead4",
        "CHIP_PURPLE": "#c4b5fd", "CHIP_PINK": "#f9a8d4", "CHIP_SLATE": "#cbd5e1",
    },
}

_EXTRA_CSS = """
<style>
/* ---------- Page head (breadcrumb style) ---------- */
.ef-head { margin: 2px 0 14px 0; }
.ef-crumb { font-size: 24px; font-weight: 800; color: __TEXT__; letter-spacing: -0.3px; line-height: 1.25; }
.ef-crumb .sep { color: __MUTED__; font-weight: 500; margin: 0 9px; }
.ef-head .page-sub-desc { margin: 4px 0 0 0; font-size: 13.5px; color: __MUTED__; }
.ef-card-title { font-size: 17px; font-weight: 750; color: __TEXT__; padding-top: 4px; }
.ef-label { font-size: 12.5px; font-weight: 650; color: __MUTED__; margin: 0 0 6px 0; }

/* ---------- Step header badge (Backlink Finder 1/2/3) ---------- */
.step-head { display: flex; align-items: center; gap: 10px; margin: 0 0 10px 0; }
.step-num {
    width: 24px; height: 24px; border-radius: 7px;
    display: inline-flex; align-items: center; justify-content: center;
    font-size: 12.5px; font-weight: 800; color: #ffffff !important;
    background: linear-gradient(135deg, #4f46e5, #7c3aed);
    flex-shrink: 0;
}
.step-num.teal { background: linear-gradient(135deg, #0d9488, #10b981); }
.step-num.purple { background: linear-gradient(135deg, #7c3aed, #6366f1); }
.step-title { font-size: 15px; font-weight: 750; color: __TEXT__; }

/* ---------- Metric chips ---------- */
.mc-row { display: flex; flex-wrap: wrap; gap: 9px; margin: 2px 0; }
.mc-chip {
    display: inline-flex; align-items: center; gap: 7px;
    padding: 7px 13px; border-radius: 10px; font-size: 13.5px; font-weight: 600; white-space: nowrap;
}
.mc-chip b { font-weight: 800; }
.mc-blue { background: rgba(59,130,246,.12); color: __CHIP_BLUE__; }
.mc-green { background: rgba(16,185,129,.12); color: __CHIP_GREEN__; }
.mc-amber { background: rgba(245,158,11,.14); color: __CHIP_AMBER__; }
.mc-teal { background: rgba(20,184,166,.12); color: __CHIP_TEAL__; }
.mc-purple { background: rgba(139,92,246,.12); color: __CHIP_PURPLE__; }
.mc-pink { background: rgba(236,72,153,.12); color: __CHIP_PINK__; }
.mc-slate { background: rgba(148,163,184,.18); color: __CHIP_SLATE__; }

/* ---------- Table footer bar ---------- */
.ef-foot {
    display: flex; justify-content: space-between; align-items: center; gap: 14px; flex-wrap: wrap;
    font-size: 12.5px; color: __MUTED__; padding: 10px 4px 0 4px;
    border-top: 1px solid __BORDER__; margin-top: 6px;
}

/* ---------- Sidebar: Crawler Settings card ---------- */
section[data-testid="stSidebar"] [data-testid="stExpander"] {
    border: 1px solid __BORDER__ !important; border-radius: 12px !important; background: __CARD__ !important;
}
section[data-testid="stSidebar"] [data-testid="stExpander"] summary {
    font-weight: 700 !important; color: __TEXT__ !important;
}
</style>
"""

_DARK_FIXES_CSS = """
<style>
.status-active { background: rgba(16,185,129,.16) !important; color: #6ee7b7 !important; border-color: rgba(16,185,129,.40) !important; }
.status-ready { background: rgba(59,130,246,.16) !important; color: #93c5fd !important; border-color: rgba(59,130,246,.40) !important; }
.ui-chip.green { color: #6ee7b7 !important; }
.ui-chip.amber { color: #fcd34d !important; }
.ui-chip.red { color: #fca5a5 !important; }
.ui-chip.blue { color: #93c5fd !important; }
</style>
"""


def apply(mode: str = "Light") -> None:
    """Inject the extra CSS. ui_layout.apply_modern_theme() ke baad call karein."""
    mode = mode if mode in _CHIP_TOKENS else "Light"
    css = _EXTRA_CSS + (_DARK_FIXES_CSS if mode == "Dark" else "")
    tokens = {**ui_layout._THEMES.get(mode, ui_layout._THEMES["Light"]), **_CHIP_TOKENS[mode]}
    for key, value in tokens.items():
        css = css.replace(f"__{key}__", value)
    st.markdown(css, unsafe_allow_html=True)


def page_header(section: str, subtitle: str, desc: str = "") -> None:
    """Breadcrumb page header matching the reference layout."""
    desc_html = f'<p class="page-sub-desc">{escape(desc)}</p>' if desc else ""
    st.markdown(
        f'<div class="ef-head">'
        f'<div class="ef-crumb">{escape(section)} <span class="sep">›</span> {escape(subtitle)}</div>'
        f'{desc_html}</div>',
        unsafe_allow_html=True,
    )


def step_header(num: str, title: str, color: str = "") -> None:
    """Numbered step badge header (1, 2, 3) for workflow cards."""
    cls = f"step-num {escape(color)}".strip()
    st.markdown(
        f'<div class="step-head"><span class="{cls}">{escape(str(num))}</span>'
        f'<span class="step-title">{escape(title)}</span></div>',
        unsafe_allow_html=True,
    )


def metric_chips(items) -> None:
    """items: list of (label, value, color); color in blue/green/amber/teal/purple/pink/slate."""
    chips = "".join(
        f'<span class="mc-chip mc-{escape(str(color))}"><span>{escape(str(label))}:</span><b>{escape(str(value))}</b></span>'
        for label, value, color in items
    )
    st.markdown(f'<div class="mc-row">{chips}</div>', unsafe_allow_html=True)
