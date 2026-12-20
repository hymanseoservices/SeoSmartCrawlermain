"""
ui_extras.py — Dual-Theme additive, display-only helpers (CSS + metric chips + step headers)
for SEO Smart Crawler.

Supports BOTH Light (Clean SaaS inner pages) and Dark (Cosmic Midnight Neon).
Is file mein koi crawl / database / extraction logic nahi hai.
"""
from html import escape

import streamlit as st

import ui_layout

CATEGORY_COLORS = {
    "Info": "blue", "Admin": "amber", "Sales": "green", "Marketing": "purple",
    "Names": "teal", "Support": "pink", "Other": "slate",
}

CATEGORY_BADGES = {
    "Info": ("#dbeafe", "#1e40af"), "Admin": ("#fef3c7", "#92400e"), "Sales": ("#d1fae5", "#065f46"),
    "Marketing": ("#ede9fe", "#5b21b6"), "Names": ("#ccfbf1", "#115e59"),
    "Support": ("#fce7f3", "#9d174d"), "Other": ("#e2e8f0", "#334155"),
}

_CHIP_TOKENS = {
    "Light": {
        "CHIP_BLUE": "#1d4ed8", "CHIP_BLUE_BG": "#eff6ff", "CHIP_BLUE_BD": "#bfdbfe",
        "CHIP_GREEN": "#047857", "CHIP_GREEN_BG": "#ecfdf5", "CHIP_GREEN_BD": "#a7f3d0",
        "CHIP_AMBER": "#b45309", "CHIP_AMBER_BG": "#fffbeb", "CHIP_AMBER_BD": "#fde68a",
        "CHIP_TEAL": "#0e7490", "CHIP_TEAL_BG": "#ecfeff", "CHIP_TEAL_BD": "#a5f3fc",
        "CHIP_PURPLE": "#6d28d9", "CHIP_PURPLE_BG": "#f5f3ff", "CHIP_PURPLE_BD": "#ddd6fe",
        "CHIP_PINK": "#be185d", "CHIP_PINK_BG": "#fdf2f8", "CHIP_PINK_BD": "#fbcfe8",
        "CHIP_SLATE": "#334155", "CHIP_SLATE_BG": "#f1f5f9", "CHIP_SLATE_BD": "#cbd5e1",
    },
    "Dark": {
        "CHIP_BLUE": "#93c5fd", "CHIP_BLUE_BG": "rgba(59,130,246,.16)", "CHIP_BLUE_BD": "rgba(59,130,246,.36)",
        "CHIP_GREEN": "#6ee7b7", "CHIP_GREEN_BG": "rgba(16,185,129,.16)", "CHIP_GREEN_BD": "rgba(16,185,129,.36)",
        "CHIP_AMBER": "#fcd34d", "CHIP_AMBER_BG": "rgba(245,158,11,.16)", "CHIP_AMBER_BD": "rgba(245,158,11,.36)",
        "CHIP_TEAL": "#5eead4", "CHIP_TEAL_BG": "rgba(20,184,166,.16)", "CHIP_TEAL_BD": "rgba(20,184,166,.36)",
        "CHIP_PURPLE": "#c4b5fd", "CHIP_PURPLE_BG": "rgba(139,92,246,.16)", "CHIP_PURPLE_BD": "rgba(139,92,246,.36)",
        "CHIP_PINK": "#f9a8d4", "CHIP_PINK_BG": "rgba(236,72,153,.16)", "CHIP_PINK_BD": "rgba(236,72,153,.36)",
        "CHIP_SLATE": "#cbd5e1", "CHIP_SLATE_BG": "rgba(148,163,184,.16)", "CHIP_SLATE_BD": "rgba(148,163,184,.30)",
    },
}

_EXTRA_CSS = """
<style>
.ef-head { margin: 2px 0 14px 0; }
.ef-crumb { font-size: 22px; font-weight: 800; color: __TEXT__; letter-spacing: -0.3px; line-height: 1.25; }
.ef-crumb .sep { color: __MUTED__; font-weight: 500; margin: 0 9px; }
.ef-head .page-sub-desc { margin: 4px 0 0 0; font-size: 13.5px; color: __MUTED__; }
.ef-card-title { font-size: 16.5px; font-weight: 800; color: __TEXT__; padding-top: 4px; }
.ef-label { font-size: 12.5px; font-weight: 650; color: __MUTED__; margin: 0 0 6px 0; }

/* Numbered step badge header (Backlink Finder 1/2/3) */
.step-head { display: flex; align-items: center; gap: 10px; margin: 0 0 10px 0; }
.step-num {
    width: 26px; height: 26px; border-radius: 8px;
    display: inline-flex; align-items: center; justify-content: center;
    font-size: 12.5px; font-weight: 800; color: #ffffff !important;
    background: linear-gradient(135deg, #4f46e5, #6366f1);
    flex-shrink: 0;
}
.step-num.teal { background: linear-gradient(135deg, #0d9488, #0891b2); }
.step-num.purple { background: linear-gradient(135deg, #7c3aed, #9333ea); }
.step-title { font-size: 15px; font-weight: 750; color: __TEXT__; }

/* Pastel / Neon Metric Chips */
.mc-row { display: flex; flex-wrap: wrap; gap: 9px; margin: 2px 0; }
.mc-chip {
    display: inline-flex; align-items: center; gap: 7px;
    padding: 7px 13px; border-radius: 10px; font-size: 13px; font-weight: 600; white-space: nowrap;
}
.mc-chip b { font-weight: 800; }
.mc-blue { background: __CHIP_BLUE_BG__; color: __CHIP_BLUE__; border: 1px solid __CHIP_BLUE_BD__; }
.mc-green { background: __CHIP_GREEN_BG__; color: __CHIP_GREEN__; border: 1px solid __CHIP_GREEN_BD__; }
.mc-amber { background: __CHIP_AMBER_BG__; color: __CHIP_AMBER__; border: 1px solid __CHIP_AMBER_BD__; }
.mc-teal { background: __CHIP_TEAL_BG__; color: __CHIP_TEAL__; border: 1px solid __CHIP_TEAL_BD__; }
.mc-purple { background: __CHIP_PURPLE_BG__; color: __CHIP_PURPLE__; border: 1px solid __CHIP_PURPLE_BD__; }
.mc-pink { background: __CHIP_PINK_BG__; color: __CHIP_PINK__; border: 1px solid __CHIP_PINK_BD__; }
.mc-slate { background: __CHIP_SLATE_BG__; color: __CHIP_SLATE__; border: 1px solid __CHIP_SLATE_BD__; }

/* Table footer bar */
.ef-foot {
    display: flex; justify-content: space-between; align-items: center; gap: 14px; flex-wrap: wrap;
    font-size: 12.5px; color: __MUTED__; padding: 10px 4px 0 4px;
    border-top: 1px solid __BORDER__; margin-top: 6px;
}
</style>
"""


def apply(mode: str = "Light") -> None:
    """Inject the dual-theme extra CSS. ui_layout.apply_modern_theme() ke baad call karein."""
    mode = "Dark" if mode == "Dark" else "Light"
    css = _EXTRA_CSS
    tokens = {**ui_layout._THEMES.get(mode, ui_layout._THEMES["Light"]), **_CHIP_TOKENS[mode]}
    for key, value in tokens.items():
        css = css.replace(f"__{key}__", value)
    st.markdown(css, unsafe_allow_html=True)


def page_header(section: str, subtitle: str, desc: str = "") -> None:
    desc_html = f'<p class="page-sub-desc">{escape(desc)}</p>' if desc else ""
    st.markdown(
        f'<div class="ef-head">'
        f'<div class="ef-crumb">{escape(section)} <span class="sep">›</span> {escape(subtitle)}</div>'
        f'{desc_html}</div>',
        unsafe_allow_html=True,
    )


def step_header(num: str, title: str, color: str = "") -> None:
    cls = f"step-num {escape(color)}".strip()
    st.markdown(
        f'<div class="step-head"><span class="{cls}">{escape(str(num))}</span>'
        f'<span class="step-title">{escape(title)}</span></div>',
        unsafe_allow_html=True,
    )


def metric_chips(items) -> None:
    chips = "".join(
        f'<span class="mc-chip mc-{escape(str(color))}"><span>{escape(str(label))}:</span><b>{escape(str(value))}</b></span>'
        for label, value, color in items
    )
    st.markdown(f'<div class="mc-row">{chips}</div>', unsafe_allow_html=True)
