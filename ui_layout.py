"""
ui_layout.py — additive UI layer for SEO Smart Crawler (Streamlit).

Sirf display helpers hain. Koi crawl / database / extraction logic is file me nahi hai,
is liye purane working functions par iska koi asar nahi parta.
"""
from html import escape

import requests
import streamlit as st

_CARD_COLORS = {
    "indigo": ("#6366f1", "linear-gradient(135deg, #f5f3ff 0%, #ede9fe 100%)"),
    "teal": ("#0ea5e9", "linear-gradient(135deg, #f0f9ff 0%, #e0f2fe 100%)"),
    "amber": ("#f59e0b", "linear-gradient(135deg, #fffbeb 0%, #fef3c7 100%)"),
    "green": ("#10b981", "linear-gradient(135deg, #ecfdf5 0%, #d1fae5 100%)"),
    "red": ("#ef4444", "linear-gradient(135deg, #fef2f2 0%, #fee2e2 100%)"),
}

_CARD_COLORS_DARK = {
    "indigo": ("#818cf8", "rgba(99,102,241,.14)"),
    "teal": ("#38bdf8", "rgba(14,165,233,.14)"),
    "amber": ("#fbbf24", "rgba(245,158,11,.14)"),
    "green": ("#34d399", "rgba(16,185,129,.14)"),
    "red": ("#f87171", "rgba(239,68,68,.14)"),
}

_CSS = """
<style>
.ui-stat-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(195px, 1fr));
    gap: 14px;
    margin: 8px 0 18px 0;
}
.ui-stat-card {
    border: 1px solid rgba(148, 163, 184, .28);
    border-left-width: 4px;
    border-radius: 14px;
    padding: 14px 18px;
    box-shadow: 0 2px 10px rgba(15, 23, 42, .04);
    transition: transform .15s ease, box-shadow .15s ease;
}
.ui-stat-card:hover {
    transform: translateY(-1px);
    box-shadow: 0 6px 18px rgba(15, 23, 42, .08);
}
.ui-stat-label { font-size: 12.5px; font-weight: 600; opacity: .78; margin-bottom: 4px; }
.ui-stat-value { font-size: 25px; font-weight: 800; line-height: 1.2; letter-spacing: -0.3px; }
.ui-stat-note {
    display: inline-block;
    margin-top: 8px;
    font-size: 11px;
    font-weight: 700;
    padding: 2px 10px;
    border-radius: 999px;
    background: rgba(255, 255, 255, .65);
    color: #334155;
}
.ui-chip-row { display: flex; flex-wrap: wrap; gap: 8px; margin: 4px 0 14px 0; }
.ui-chip {
    font-size: 12px;
    font-weight: 700;
    padding: 5px 12px;
    border-radius: 999px;
    border: 1px solid rgba(148, 163, 184, .30);
    display: inline-flex;
    align-items: center;
    gap: 5px;
}
.ui-chip.green { background: #ecfdf5; color: #047857; border-color: #a7f3d0; }
.ui-chip.amber { background: #fffbeb; color: #b45309; border-color: #fde68a; }
.ui-chip.red { background: #fef2f2; color: #b91c1c; border-color: #fecaca; }
.ui-chip.blue { background: #eff6ff; color: #1d4ed8; border-color: #bfdbfe; }
</style>
"""


def inject_css() -> None:
    st.markdown(_CSS, unsafe_allow_html=True)


def stat_cards(items) -> None:
    """items: list of (label, value, color, note). color in indigo/teal/amber/green/red."""
    inject_css()
    is_dark = st.session_state.get("theme_mode", "Light") == "Dark"
    palette = _CARD_COLORS_DARK if is_dark else _CARD_COLORS
    cards = []
    for label, value, color, *rest in items:
        note = rest[0] if rest else ""
        border, bg = palette.get(color, palette["indigo"])
        note_html = f'<div class="ui-stat-note">{escape(str(note))}</div>' if note else ""
        cards.append(
            f'<div class="ui-stat-card" style="border-left-color:{border};background:{bg};">'
            f'<div class="ui-stat-label">{escape(str(label))}</div>'
            f'<div class="ui-stat-value">{escape(str(value))}</div>{note_html}</div>'
        )
    st.markdown(f'<div class="ui-stat-grid">{"".join(cards)}</div>', unsafe_allow_html=True)


def status_chips(items) -> None:
    """items: list of (text, color) where color in green/amber/red/blue."""
    inject_css()
    chips = "".join(f'<span class="ui-chip {c}">{escape(str(t))}</span>' for t, c in items)
    st.markdown(f'<div class="ui-chip-row">{chips}</div>', unsafe_allow_html=True)


def cancel_workflow_runs(repo: str, workflow_file: str, token: str, headers: dict) -> int:
    """GitHub Actions ke queued / in_progress runs cancel karta hai. Cancelled runs ki ginti return karta hai."""
    cancelled = 0
    for state in ("in_progress", "queued"):
        resp = requests.get(
            f"https://api.github.com/repos/{repo}/actions/workflows/{workflow_file}/runs",
            params={"status": state, "per_page": 20}, headers=headers, timeout=60,
        )
        resp.raise_for_status()
        for run in resp.json().get("workflow_runs", []):
            res = requests.post(
                f"https://api.github.com/repos/{repo}/actions/runs/{run['id']}/cancel",
                headers=headers, timeout=60,
            )
            if res.status_code in (202, 204):
                cancelled += 1
    return cancelled


# ---------------------------------------------------------------------------
# Modern theme (sidebar, top bar, page headers, cards, buttons, tabs, tables)
# Sirf CSS hai — kisi page ka logic ya data touch nahi hota.
# ---------------------------------------------------------------------------
_MODERN_CSS = """
<style>
.stApp, [data-testid="stMain"], [data-testid="stAppViewContainer"] { background: __BG__ !important; }
[data-testid="stHeader"] { background: transparent !important; border-bottom: none !important; }
.block-container { max-width: 1520px !important; padding-top: 0.9rem !important; }

/* ---------- Sidebar ---------- */
section[data-testid="stSidebar"], section[data-testid="stSidebar"] > div {
    background: __SIDEBAR__ !important;
    border-right: 1px solid __BORDER__ !important;
}
section[data-testid="stSidebar"] .brand-title { font-size: 18px !important; font-weight: 800 !important; color: __TEXT__ !important; }
section[data-testid="stSidebar"] .brand-box {
    display: flex !important; align-items: center !important; gap: 11px !important;
    padding: 12px 10px 10px 10px !important; margin: 2px 0 7px 0 !important;
    border: 1px solid __BORDER__ !important; border-radius: 13px !important;
    background: linear-gradient(135deg, __CARD__ 0%, __SIDEBAR__ 100%) !important;
    box-shadow: 0 5px 18px __SHADOW__ !important;
}
section[data-testid="stSidebar"] .brand-box > span:first-child {
    display: inline-flex !important; align-items: center !important; justify-content: center !important;
    width: 39px !important; height: 39px !important; border-radius: 11px !important;
    background: linear-gradient(135deg, #f05a28, #ff8a3d) !important;
    box-shadow: 0 5px 15px rgba(37,99,235,.22) !important;
}
section[data-testid="stSidebar"] .plan-pill {
    display: inline-flex !important; align-items: center !important; gap: 6px !important;
    margin: 0 0 15px 4px !important; padding: 5px 10px !important;
    border: 1px solid __BORDER__ !important; border-radius: 999px !important;
    background: __ACCENT_SOFT__ !important; color: __ACCENT__ !important;
}
section[data-testid="stSidebar"] div.stButton { margin: 3px 0 !important; }
section[data-testid="stSidebar"] div.stButton > button {
    min-height: 40px !important; transition: background .16s ease, border-color .16s ease, color .16s ease !important;
}
section[data-testid="stSidebar"] div.stButton > button[kind="primary"] {
    background: linear-gradient(100deg, __ACCENT_SOFT__, rgba(255,100,45,.12)) !important;
    border-left: 3px solid __ACCENT__ !important;
    box-shadow: inset 0 0 0 1px __BORDER__ !important;
}
section[data-testid="stSidebar"] [data-testid="stExpander"] {
    margin-top: 5px !important; box-shadow: 0 4px 14px __SHADOW__ !important;
}
.app-topbar-title {
    display: flex !important; align-items: center !important; gap: 9px !important;
    min-height: 46px !important; flex-wrap: wrap !important;
}
.app-topbar-status { gap: 8px !important; flex-wrap: wrap !important; }
.status-pill { white-space: nowrap !important; box-shadow: 0 2px 7px rgba(0,0,0,.08) !important; }
.page-header-wrap, .ef-head { padding-bottom: 10px !important; border-bottom: 1px solid __BORDER__ !important; }
.page-main-title, .ef-crumb { line-height: 1.25 !important; }

section[data-testid="stSidebar"] .ver-badge {
    background: __ACCENT_SOFT__ !important; color: __ACCENT__ !important; border: none !important;
    font-size: 10.5px !important; border-radius: 999px !important; padding: 2px 8px !important; font-weight: 700 !important;
}
section[data-testid="stSidebar"] .plan-pill {
    background: transparent !important; border: none !important; color: __MUTED__ !important;
    padding-left: 0 !important; font-size: 11px !important;
}
section[data-testid="stSidebar"] div.stButton > button {
    width: 100% !important; justify-content: flex-start !important; text-align: left !important;
    border-radius: 10px !important; padding: 0.48rem 0.85rem !important; font-size: 13.8px !important;
    box-shadow: none !important; transform: none !important; border: none !important;
    border-left: 3px solid transparent !important; margin-bottom: 2px !important;
}
section[data-testid="stSidebar"] div.stButton > button[kind="secondary"] {
    background: transparent !important; color: __MUTED__ !important;
    -webkit-text-fill-color: __MUTED__ !important; font-weight: 500 !important;
}
section[data-testid="stSidebar"] div.stButton > button[kind="secondary"]:hover {
    background: __HOVER__ !important; color: __TEXT__ !important; -webkit-text-fill-color: __TEXT__ !important;
}
section[data-testid="stSidebar"] div.stButton > button[kind="primary"] {
    background: __ACCENT_SOFT__ !important; color: __ACCENT__ !important; -webkit-text-fill-color: __ACCENT__ !important;
    border-left: 3px solid __ACCENT__ !important; font-weight: 700 !important;
}

/* ---------- Top bar ---------- */
.app-topbar-title strong { font-size: 18px !important; font-weight: 800 !important; color: __TEXT__ !important; }
.app-topbar-title span { color: __TEXT__ !important; font-size: 15px !important; font-weight: 600 !important; }
.app-topbar-title small { color: __MUTED__ !important; background: __HOVER__; padding: 2px 8px; border-radius: 999px; }
.status-pill {
    font-size: 11.5px !important; padding: 5px 12px !important; border-radius: 999px !important;
    display: inline-flex !important; align-items: center; gap: 6px; font-weight: 700 !important;
}
.status-pill::before { content: ""; width: 7px; height: 7px; border-radius: 50%; background: currentColor; display: inline-block; }
.status-active { background: #ecfdf5 !important; color: #047857 !important; border: 1px solid #a7f3d0 !important; }
.status-ready { background: #eff6ff !important; color: #1d4ed8 !important; border: 1px solid #bfdbfe !important; }
.status-idle { background: __HOVER__ !important; color: __MUTED__ !important; border: 1px solid __BORDER__ !important; }

/* ---------- Page header ---------- */
.page-header-wrap { margin-bottom: 14px !important; }
.page-header-wrap .eyebrow { display: none !important; }
.page-main-title { font-size: 23px !important; font-weight: 800 !important; color: __TEXT__ !important; letter-spacing: -0.3px !important; }
.page-sub-desc { color: __MUTED__ !important; font-size: 13.5px !important; }

/* ---------- Cards / containers ---------- */
[data-testid="stVerticalBlockBorderWrapper"] {
    background: __CARD__ !important; border: 1px solid __BORDER__ !important; border-radius: 14px !important;
    padding: 18px 20px !important; box-shadow: 0 2px 10px __SHADOW__ !important;
}
div[data-testid="stMetric"] {
    background: __CARD__ !important; border: 1px solid __BORDER__ !important; border-left: 4px solid __ACCENT__ !important;
    border-radius: 12px !important; box-shadow: none !important; transform: none !important; padding: 12px 16px !important;
}
div[data-testid="stMetric"]:hover { transform: none !important; box-shadow: 0 4px 12px __SHADOW__ !important; border-color: __BORDER__ !important; border-left-color: __ACCENT__ !important; }
div[data-testid="stMetric"] [data-testid="stMetricValue"] {
    background: none !important; -webkit-background-clip: initial !important;
    color: __TEXT__ !important; -webkit-text-fill-color: __TEXT__ !important; font-size: 25px !important; font-weight: 800 !important;
}
div[data-testid="stMetric"] [data-testid="stMetricLabel"] { color: __MUTED__ !important; }

/* ---------- Buttons ---------- */
.main div.stButton > button[kind="primary"] {
    background: linear-gradient(100deg, #7c3aed, #a855f7) !important; color: #ffffff !important; -webkit-text-fill-color: #ffffff !important;
    border: none !important; border-radius: 10px !important; font-weight: 650 !important; box-shadow: none !important;
}
.main div.stButton > button[kind="primary"]:hover { filter: brightness(1.06); transform: none !important; box-shadow: 0 4px 14px rgba(124,58,237,.30) !important; }
.main div.stButton > button[kind="secondary"] {
    background: __CARD__ !important; border: 1px solid __BORDER__ !important; border-radius: 10px !important;
    color: __TEXT__ !important; -webkit-text-fill-color: __TEXT__ !important; box-shadow: none !important; font-weight: 600 !important;
}
.main div.stButton > button[kind="secondary"]:hover { background: __HOVER__ !important; border-color: __ACCENT__ !important; transform: none !important; box-shadow: none !important; }
div[data-testid="stDownloadButton"] button { border-radius: 10px !important; box-shadow: none !important; }

/* ---------- Inputs / tabs / tables / progress ---------- */
div[data-baseweb="input"] > div, div[data-baseweb="select"] > div, [data-testid="stTextInput"] input, textarea { border-radius: 10px !important; }
[data-testid="stTabs"] [role="tablist"] { border-bottom: 1px solid __BORDER__ !important; gap: 6px; }
[data-testid="stTabs"] button[role="tab"] { font-weight: 600 !important; color: __MUTED__ !important; }
[data-testid="stTabs"] button[aria-selected="true"] { color: __ACCENT__ !important; }
[data-testid="stTabs"] [data-baseweb="tab-highlight"] { background-color: __ACCENT__ !important; }
[data-testid="stDataFrame"], [data-testid="stDataEditor"] {
    border: 1px solid __BORDER__ !important; border-radius: 12px !important;
    overflow: hidden !important; box-shadow: 0 3px 14px __SHADOW__ !important;
}
[data-testid="stDataFrame"] [role="grid"], [data-testid="stDataEditor"] [role="grid"] {
    background: __CARD__ !important; color: __TEXT__ !important;
}
[data-testid="stFileUploader"] section {
    background: __CARD__ !important; border: 1px dashed __BORDER__ !important; border-radius: 12px !important;
}
[data-testid="stExpander"] {
    background: __CARD__ !important; border: 1px solid __BORDER__ !important; border-radius: 12px !important;
}
[data-testid="stExpander"] summary { color: __TEXT__ !important; font-weight: 650 !important; }
[data-testid="stCheckbox"] label, [data-testid="stRadio"] label,
[data-testid="stToggle"] label, [data-testid="stSlider"] label { color: __TEXT__ !important; }
[data-baseweb="popover"], [data-baseweb="menu"], [role="listbox"] {
    background: __CARD__ !important; color: __TEXT__ !important; border-color: __BORDER__ !important;
}
[data-baseweb="popover"] li, [role="option"] { color: __TEXT__ !important; }
[data-baseweb="popover"] li:hover, [role="option"]:hover { background: __HOVER__ !important; }
[data-testid="stProgress"] [role="progressbar"] > div { background-color: __ACCENT__ !important; }
.empty-state { border: 1px dashed __BORDER__ !important; border-radius: 14px !important; background: __CARD__ !important; }
</style>
"""


# Phase 3: complete form/input and action-control polish.
_PHASE3_CSS = """
<style>
/* Form fields */
[data-testid="stTextInput"], [data-testid="stTextArea"],
[data-testid="stNumberInput"], [data-testid="stDateInput"],
[data-testid="stTimeInput"], [data-testid="stSelectbox"],
[data-testid="stMultiSelect"], [data-testid="stRadio"],
[data-testid="stCheckbox"], [data-testid="stToggle"],
[data-testid="stSlider"], [data-testid="stFileUploader"] {
    margin-bottom: 10px !important;
}
[data-testid="stTextInput"] label, [data-testid="stTextArea"] label,
[data-testid="stNumberInput"] label, [data-testid="stDateInput"] label,
[data-testid="stTimeInput"] label, [data-testid="stSelectbox"] label,
[data-testid="stMultiSelect"] label, [data-testid="stFileUploader"] label {
    color: __TEXT__ !important;
    font-size: 13px !important; font-weight: 650 !important;
    margin-bottom: 5px !important;
}
div[data-baseweb="input"] > div, div[data-baseweb="textarea"] > div,
div[data-baseweb="select"] > div, [data-testid="stNumberInput"] button {
    background: __CARD__ !important;
    border: 1px solid __BORDER__ !important;
    color: __TEXT__ !important;
    border-radius: 10px !important;
    min-height: 40px !important;
    box-shadow: none !important;
}
div[data-baseweb="input"] > div:focus-within,
div[data-baseweb="textarea"] > div:focus-within,
div[data-baseweb="select"] > div:focus-within {
    border-color: __ACCENT__ !important;
    box-shadow: 0 0 0 2px __ACCENT_SOFT__ !important;
}
div[data-baseweb="input"] input, div[data-baseweb="textarea"] textarea,
div[data-baseweb="select"] input {
    color: __TEXT__ !important; -webkit-text-fill-color: __TEXT__ !important;
}
div[data-baseweb="input"] input::placeholder,
div[data-baseweb="textarea"] textarea::placeholder {
    color: __MUTED__ !important; opacity: .8 !important;
}
[data-testid="stMultiSelect"] [data-baseweb="tag"] {
    background: __ACCENT_SOFT__ !important; border: 1px solid __BORDER__ !important;
    border-radius: 7px !important;
}
[data-testid="stMultiSelect"] [data-baseweb="tag"] span { color: __TEXT__ !important; }
[data-testid="stRadio"] [role="radiogroup"] { gap: 10px !important; }
[data-testid="stCheckbox"] label, [data-testid="stRadio"] label,
[data-testid="stToggle"] label { font-weight: 550 !important; }
[data-testid="stSlider"] [data-baseweb="slider"] div[role="slider"] {
    background: __ACCENT__ !important; border-color: __ACCENT__ !important;
}
[data-testid="stFileUploader"] section {
    padding: 16px !important; min-height: 118px !important;
}
[data-testid="stFileUploader"] button {
    border: 1px solid __ACCENT__ !important; border-radius: 8px !important;
    background: __ACCENT_SOFT__ !important; color: __ACCENT__ !important;
    font-weight: 700 !important;
}
[data-testid="stFileUploader"] small { color: __MUTED__ !important; }

/* Buttons and action blocks */
.main div.stButton > button, .main div.stDownloadButton > button,
.main [data-testid="stFormSubmitButton"] button,
.main [data-testid="stLinkButton"] a {
    min-height: 39px !important; padding: 7px 15px !important;
    border-radius: 10px !important; font-weight: 700 !important;
    transition: filter .15s ease, box-shadow .15s ease !important;
}
.main div.stButton > button[kind="primary"],
.main [data-testid="stFormSubmitButton"] button {
    background: linear-gradient(105deg, #2563eb, #0891b2) !important;
    color: #fff !important; -webkit-text-fill-color: #fff !important;
    border: 1px solid rgba(56,189,248,.35) !important;
}
.main div.stButton > button[kind="primary"]:hover,
.main [data-testid="stFormSubmitButton"] button:hover { filter: brightness(1.1) !important; }
.main div.stDownloadButton > button {
    background: rgba(16,185,129,.16) !important; color: #34d399 !important;
    -webkit-text-fill-color: #34d399 !important; border: 1px solid rgba(16,185,129,.4) !important;
}
.main div.stDownloadButton > button:hover { background: rgba(16,185,129,.24) !important; }
.main div.stButton > button[kind="secondary"] {
    border: 1px solid __BORDER__ !important; background: __CARD__ !important;
    color: __TEXT__ !important; -webkit-text-fill-color: __TEXT__ !important;
}
.main div.stButton > button:focus-visible,
.main div.stDownloadButton > button:focus-visible { outline: 2px solid __ACCENT__ !important; outline-offset: 2px !important; }

/* Form, expander and table action areas */
[data-testid="stForm"] {
    background: __CARD__ !important; border: 1px solid __BORDER__ !important;
    border-radius: 14px !important; padding: 16px !important;
}
[data-testid="stForm"] [data-testid="stFormSubmitButton"] { margin-top: 8px !important; }
[data-testid="stHorizontalBlock"] { align-items: center !important; }
[data-testid="stPagination"], .pagination, .page-controls {
    display: flex !important; align-items: center !important; gap: 7px !important;
}
[data-testid="stDataFrame"] [role="columnheader"],
[data-testid="stDataEditor"] [role="columnheader"] {
    font-weight: 750 !important;
}
[data-testid="stAlert"] { border-radius: 11px !important; }
[data-testid="stToast"] { border-radius: 12px !important; }
hr { border-color: __BORDER__ !important; opacity: .8 !important; }
</style>
"""

_THEMES = {
    "Light": {
        # Midnight Graphite: deep navy surfaces with electric blue and violet accents.
        "BG": "#081426", "SIDEBAR": "#071224", "CARD": "#101f36", "BORDER": "#263b5b", "TEXT": "#edf4ff",
        "MUTED": "#9aacc7", "ACCENT": "#2878ff", "ACCENT_SOFT": "#172f55", "HOVER": "#142641", "SHADOW": "rgba(0,0,0,.28)",
    },
    "Dark": {
        # Keep the selected Midnight Graphite look consistent in either setting.
        "BG": "#081426", "SIDEBAR": "#071224", "CARD": "#101f36", "BORDER": "#263b5b", "TEXT": "#edf4ff",
        "MUTED": "#9aacc7", "ACCENT": "#2878ff", "ACCENT_SOFT": "#172f55", "HOVER": "#142641", "SHADOW": "rgba(0,0,0,.28)",
    },
}



# Phase 4: page sections, workflow panels, result areas and table toolbars.
_PHASE4_CSS = """
<style>
/* Page section rhythm and nested workflow panels */
.main [data-testid="stVerticalBlockBorderWrapper"] {
    background: linear-gradient(145deg, __CARD__ 0%, __BG__ 100%) !important;
    border: 1px solid __BORDER__ !important; border-radius: 15px !important;
    padding: 17px 19px !important; box-shadow: 0 5px 18px __SHADOW__ !important;
    transition: border-color .16s ease, box-shadow .16s ease !important;
}
.main [data-testid="stVerticalBlockBorderWrapper"]:hover {
    border-color: rgba(255,100,45,.38) !important; box-shadow: 0 7px 22px __SHADOW__ !important;
}
.main [data-testid="stVerticalBlockBorderWrapper"] h1,
.main [data-testid="stVerticalBlockBorderWrapper"] h2,
.main [data-testid="stVerticalBlockBorderWrapper"] h3 {
    color: __TEXT__ !important; letter-spacing: -.2px !important;
}
.main [data-testid="stCaptionContainer"], .main small, .main [data-testid="stMarkdownContainer"] p {
    color: __TEXT__ !important;
}
.main [data-testid="stCaptionContainer"] { opacity: .78 !important; }
/* Tabs become clear page-level workspaces */
.main [data-testid="stTabs"] [role="tab"] {
    padding: 9px 14px !important; border-radius: 9px 9px 0 0 !important;
    transition: color .15s ease, background .15s ease !important;
}
.main [data-testid="stTabs"] [role="tab"]:hover { background: __HOVER__ !important; }
.main [data-testid="stTabs"] [role="tab"][aria-selected="true"] {
    background: __ACCENT_SOFT__ !important; font-weight: 750 !important;
}
/* Dataframe toolbar and table surroundings */
.main [data-testid="stDataFrame"], .main [data-testid="stDataEditor"] {
    background: __CARD__ !important; border: 1px solid __BORDER__ !important;
    border-radius: 13px !important; padding: 3px !important;
}
.main [data-testid="stDataFrame"] button, .main [data-testid="stDataEditor"] button {
    border-radius: 8px !important;
}
.main [data-testid="stDataFrame"] [data-testid="stToolbar"],
.main [data-testid="stDataEditor"] [data-testid="stToolbar"] {
    background: __CARD__ !important; border-bottom: 1px solid __BORDER__ !important;
}
/* Expandable result/detail sections */
.main [data-testid="stExpander"] {
    border: 1px solid __BORDER__ !important; border-radius: 12px !important;
    background: __CARD__ !important; margin: 7px 0 !important;
}
.main [data-testid="stExpander"] summary {
    padding: 10px 13px !important; font-weight: 700 !important; color: __TEXT__ !important;
}
.main [data-testid="stExpander"] summary:hover { background: __HOVER__ !important; }
/* Alerts, code/output previews and empty states */
.main [data-testid="stAlert"] {
    border: 1px solid __BORDER__ !important; border-radius: 12px !important;
    box-shadow: 0 3px 12px __SHADOW__ !important;
}
.main pre, .main [data-testid="stCode"] {
    background: #07111f !important; border: 1px solid __BORDER__ !important;
    border-radius: 11px !important;
}
.main [data-testid="stProgress"] { margin: 8px 0 12px 0 !important; }
.main [data-testid="stDivider"] { border-color: __BORDER__ !important; }
/* Consistent action groups and compact secondary controls */
.main [data-testid="stHorizontalBlock"] { gap: 12px !important; }
.main div.stButton > button:disabled, .main div.stDownloadButton > button:disabled {
    opacity: .48 !important; cursor: not-allowed !important;
}
.main [data-testid="stForm"] { box-shadow: 0 4px 16px __SHADOW__ !important; }
</style>
"""



# Phase 7: spreadsheet, empty-state and results-toolbar polish.
_PHASE7_CSS = """
<style>
/* Email Filters spreadsheet title and selection summary */
.main .ef-card-title {
    color: __TEXT__ !important; font-size: 15px !important;
    font-weight: 800 !important; letter-spacing: -.2px !important;
    padding: 11px 14px !important; margin: 3px 0 10px 0 !important;
    border: 1px solid __BORDER__ !important; border-left: 3px solid __ACCENT__ !important;
    border-radius: 10px !important; background: __CARD__ !important;
}
/* Helpful empty states instead of bare blank space */
.main .empty-state {
    text-align: center !important; padding: 38px 20px !important;
    margin: 10px 0 16px 0 !important; border: 1px dashed __BORDER__ !important;
    border-radius: 14px !important;
    background: linear-gradient(145deg, __CARD__, __BG__) !important;
}
.main .empty-state h3 { color: __TEXT__ !important; margin: 8px 0 5px 0 !important; }
.main .empty-state p { color: __MUTED__ !important; font-size: 12.5px !important; }
/* Dataframe toolbar and result wrappers */
.main [data-testid="stDataFrame"] [data-testid="stToolbar"],
.main [data-testid="stDataEditor"] [data-testid="stToolbar"] {
    background: __CARD__ !important;
}
.main [data-testid="stDataFrame"] button,
.main [data-testid="stDataEditor"] button {
    border-radius: 7px !important;
}
.main [data-testid="stDataFrame"] canvas,
.main [data-testid="stDataEditor"] canvas {
    border-radius: 8px !important;
}
/* Filter/search controls get consistent visual weight */
.main [data-testid="stTextInput"] input,
.main [data-testid="stTextArea"] textarea,
.main [data-testid="stNumberInput"] input {
    border-radius: 9px !important;
}
.main [data-baseweb="select"] > div {
    border-radius: 9px !important;
}
/* Small helper captions and status chips */
.main [data-testid="stCaptionContainer"] {
    padding-top: 2px !important; padding-bottom: 2px !important;
}
.main [data-testid="stAlert"] [data-testid="stMarkdownContainer"] p {
    font-size: 12.5px !important;
}
.main hr {
    border-color: __BORDER__ !important; opacity: .85 !important;
}
@media (max-width: 760px) {
    .main .empty-state { padding: 26px 13px !important; }
    .main .ef-card-title { font-size: 13px !important; padding: 9px 11px !important; }
}
</style>
"""

# Phase 6: detailed tool-page workspace styling (visual-only; no workflow changes).
_PHASE6_CSS = """
<style>
/* Tool-page hero headers */
.main .page-header-wrap, .main .ef-head {
    position: relative !important; padding: 17px 20px 16px 20px !important;
    margin: 0 0 17px 0 !important; border: 1px solid __BORDER__ !important;
    border-left: 4px solid __ACCENT__ !important; border-radius: 13px !important;
    background: linear-gradient(112deg, __CARD__ 0%, __BG__ 100%) !important;
    box-shadow: 0 5px 18px __SHADOW__ !important;
}
.main .page-header-wrap .eyebrow {
    display: block !important; margin-bottom: 5px !important;
    color: __ACCENT__ !important; font-size: 10px !important;
    font-weight: 800 !important; letter-spacing: 1.15px !important;
}
.main .page-header-wrap .page-main-title, .main .ef-head .ef-crumb {
    color: __TEXT__ !important; font-size: clamp(20px, 2vw, 26px) !important;
    font-weight: 820 !important; line-height: 1.28 !important;
}
.main .page-header-wrap .page-sub-desc, .main .ef-head .page-sub-desc {
    color: __MUTED__ !important; margin: 7px 0 0 0 !important;
    max-width: 1050px !important; font-size: 12.8px !important;
}
/* Workflow containers */
.main [data-testid="stVerticalBlockBorderWrapper"] {
    position: relative !important; overflow: visible !important;
    background: linear-gradient(145deg, __CARD__ 0%, rgba(255,255,255,.012) 100%) !important;
    border: 1px solid __BORDER__ !important; border-radius: 14px !important;
    box-shadow: 0 5px 18px __SHADOW__ !important;
}
.main [data-testid="stVerticalBlockBorderWrapper"] h3 {
    padding-bottom: 7px !important; border-bottom: 1px solid __BORDER__ !important;
}
/* Input focus and field labels */
.main [data-testid="stTextInput"] label, .main [data-testid="stTextArea"] label,
.main [data-testid="stSelectbox"] label, .main [data-testid="stMultiSelect"] label,
.main [data-testid="stFileUploader"] label, .main [data-testid="stNumberInput"] label {
    color: __TEXT__ !important; font-size: 12px !important; font-weight: 680 !important;
}
.main input:focus, .main textarea:focus, .main [data-baseweb="select"]:focus-within {
    border-color: __ACCENT__ !important; box-shadow: 0 0 0 1px __ACCENT__ !important;
}
/* Tabs: clear active state and comfortable hit targets */
.main [data-testid="stTabs"] [role="tablist"] {
    gap: 5px !important; padding: 5px !important;
    border: 1px solid __BORDER__ !important; border-radius: 11px !important;
    background: __BG__ !important;
}
.main [data-testid="stTabs"] button[role="tab"] {
    min-height: 37px !important; padding: 7px 13px !important;
    border-radius: 8px !important; color: __MUTED__ !important;
    font-size: 12px !important; font-weight: 650 !important;
}
.main [data-testid="stTabs"] button[role="tab"][aria-selected="true"] {
    color: __TEXT__ !important; background: __ACCENT_SOFT__ !important;
    box-shadow: inset 0 0 0 1px __BORDER__ !important;
}
/* Primary run / analyze actions */
.main [data-testid="stButton"] button[kind="primary"],
.main [data-testid="stFormSubmitButton"] button {
    min-height: 39px !important; border-radius: 9px !important;
    background: linear-gradient(105deg, #f05a28, #ff7a36) !important;
    border: 1px solid rgba(255,190,150,.30) !important;
    color: #fff !important; font-weight: 720 !important;
    box-shadow: 0 4px 12px rgba(240,90,40,.22) !important;
}
.main [data-testid="stButton"] button[kind="primary"]:hover,
.main [data-testid="stFormSubmitButton"] button:hover {
    filter: brightness(1.1) !important; transform: translateY(-1px) !important;
}
/* Result tables and export controls */
.main [data-testid="stDataFrame"], .main [data-testid="stDataEditor"] {
    border: 1px solid __BORDER__ !important; border-radius: 10px !important;
    overflow: hidden !important; background: __CARD__ !important;
}
.main [data-testid="stDownloadButton"] button {
    min-height: 35px !important; border-radius: 9px !important;
    border: 1px solid __BORDER__ !important; background: __ACCENT_SOFT__ !important;
    color: __TEXT__ !important; font-weight: 650 !important;
}
.main [data-testid="stDownloadButton"] button:hover {
    border-color: __ACCENT__ !important; filter: brightness(1.08) !important;
}
/* Upload areas and status messages */
.main [data-testid="stFileUploader"] section {
    border: 1px dashed __BORDER__ !important; border-radius: 11px !important;
    background: __BG__ !important;
}
.main [data-testid="stAlert"] { border-radius: 10px !important; }
.main [data-testid="stProgress"] > div > div { background: __ACCENT__ !important; }
@media (max-width: 760px) {
    .main .page-header-wrap, .main .ef-head { padding: 13px 14px !important; }
    .main [data-testid="stTabs"] [role="tablist"] { overflow-x: auto !important; }
    .main [data-testid="stVerticalBlockBorderWrapper"] { padding: 13px !important; }
}
</style>
"""

# Phase 5: consistent visual hierarchy across every tool page.
_PHASE5_CSS = """
<style>
/* Shared page title and description system across all tool pages */
.main .page-header-wrap {
    margin: 3px 0 18px 0 !important; padding: 0 0 13px 0 !important;
    border-bottom: 1px solid __BORDER__ !important;
}
.main .page-main-title, .main .ef-crumb {
    color: __TEXT__ !important; font-size: clamp(21px, 2vw, 27px) !important;
    font-weight: 820 !important; letter-spacing: -.55px !important;
}
.main .page-sub-desc, .main .page-header-wrap p {
    color: __MUTED__ !important; font-size: 13px !important;
    line-height: 1.65 !important; max-width: 1050px !important;
}
/* Section headings and descriptions */
.main h1, .main h2, .main h3 {
    color: __TEXT__ !important; letter-spacing: -.25px !important;
}
.main h2 { font-size: 20px !important; font-weight: 780 !important; margin-bottom: 10px !important; }
.main h3 { font-size: 16px !important; font-weight: 740 !important; margin-bottom: 8px !important; }
.main [data-testid="stMarkdownContainer"] p { line-height: 1.55 !important; }
/* Keep columns and multi-step layouts readable on narrower screens */
.main [data-testid="stHorizontalBlock"] { align-items: stretch !important; }
.main [data-testid="column"] { min-width: 0 !important; }
.main [data-testid="stVerticalBlock"] { gap: .72rem !important; }
/* Page-level metrics and summary strips */
.main [data-testid="stMetric"] {
    min-height: 96px !important; display: flex !important; flex-direction: column !important;
    justify-content: center !important; overflow: hidden !important;
}
.main [data-testid="stMetricLabel"] p { color: __MUTED__ !important; font-size: 12px !important; font-weight: 650 !important; }
.main [data-testid="stMetricDelta"] { font-size: 11px !important; }
/* Consistent results tables and data tools */
.main [data-testid="stDataFrame"], .main [data-testid="stDataEditor"] {
    width: 100% !important; max-width: 100% !important; margin: 5px 0 12px 0 !important;
}
.main [data-testid="stDataFrame"] [role="gridcell"],
.main [data-testid="stDataEditor"] [role="gridcell"] { font-size: 12.5px !important; }
/* Inputs inside page panels inherit a predictable width */
.main [data-testid="stTextInput"], .main [data-testid="stTextArea"],
.main [data-testid="stSelectbox"], .main [data-testid="stMultiSelect"],
.main [data-testid="stNumberInput"], .main [data-testid="stDateInput"],
.main [data-testid="stTimeInput"], .main [data-testid="stFileUploader"] {
    width: 100% !important; min-width: 0 !important;
}
/* Subtle distinction between primary task and supporting controls */
.main [data-testid="stForm"] > div { gap: .7rem !important; }
.main [data-testid="stExpander"] details summary p { font-size: 13px !important; }
.main [data-testid="stAlert"] p { line-height: 1.5 !important; }
/* Compact footer/caption metadata */
.main [data-testid="stCaptionContainer"] p {
    color: __MUTED__ !important; font-size: 11.5px !important; line-height: 1.5 !important;
}
</style>
"""

# Phase 8: accessibility, keyboard navigation and narrow-screen resilience.
_PHASE8_CSS = """
<style>
/* Clear keyboard focus without changing normal pointer styling */
.main button:focus-visible, .main a:focus-visible,
.main input:focus-visible, .main textarea:focus-visible,
.main [role="tab"]:focus-visible, .main [role="button"]:focus-visible,
section[data-testid="stSidebar"] button:focus-visible {
    outline: 2px solid __ACCENT__ !important;
    outline-offset: 3px !important;
    box-shadow: 0 0 0 4px __ACCENT_SOFT__ !important;
}
/* Keep long URLs, filenames and generated output inside their panels */
.main [data-testid="stMarkdownContainer"],
.main [data-testid="stCaptionContainer"] {
    min-width: 0 !important;
    overflow-wrap: anywhere !important;
}
.main pre, .main code {
    max-width: 100% !important;
}
.main pre {
    overflow-x: auto !important;
}
/* Prevent wide result grids and toolbars from stretching the page */
.main [data-testid="stDataFrame"],
.main [data-testid="stDataEditor"] {
    max-width: 100% !important;
    min-width: 0 !important;
}
.main [data-testid="stTabs"] [role="tablist"] {
    max-width: 100% !important;
    scrollbar-width: thin !important;
}
/* More usable spacing and stacked controls on small screens */
@media (max-width: 640px) {
    .main [data-testid="stHorizontalBlock"] {
        flex-wrap: wrap !important;
        gap: 10px !important;
    }
    .main [data-testid="stHorizontalBlock"] > [data-testid="column"] {
        min-width: 100% !important;
        flex: 1 1 100% !important;
    }
    .main [data-testid="stButton"] button,
    .main [data-testid="stDownloadButton"] button,
    .main [data-testid="stFormSubmitButton"] button {
        min-height: 42px !important;
    }
    .main [data-testid="stDataFrame"],
    .main [data-testid="stDataEditor"] {
        font-size: 12px !important;
    }
}
/* Respect operating-system reduced-motion preference */
@media (prefers-reduced-motion: reduce) {
    .main *, section[data-testid="stSidebar"] * {
        scroll-behavior: auto !important;
        animation-duration: .01ms !important;
        animation-iteration-count: 1 !important;
        transition-duration: .01ms !important;
    }
}
</style>
"""



# Phase 9: sidebar navigation, branding and settings panel refinement.
_PHASE9_CSS = """
<style>
section[data-testid="stSidebar"] .brand-box {
    display: flex !important; align-items: center !important; gap: 10px !important;
    padding: 13px 12px !important; margin: 2px 0 9px 0 !important;
    border: 1px solid __BORDER__ !important; border-radius: 13px !important;
    background: linear-gradient(135deg, __CARD__, __BG__) !important;
    box-shadow: 0 5px 16px __SHADOW__ !important;
}
section[data-testid="stSidebar"] .brand-title {
    color: __TEXT__ !important; font-size: 14px !important;
    font-weight: 820 !important; line-height: 1.35 !important;
}
section[data-testid="stSidebar"] .ver-badge {
    display: inline-block !important; padding: 2px 6px !important; margin-left: 3px !important;
    border-radius: 6px !important; color: __ACCENT__ !important;
    background: __ACCENT_SOFT__ !important; font-size: 9px !important; font-weight: 800 !important;
}
section[data-testid="stSidebar"] .plan-pill {
    display: block !important; padding: 7px 10px !important; margin: 0 0 13px 0 !important;
    border: 1px solid __BORDER__ !important; border-radius: 9px !important;
    background: __ACCENT_SOFT__ !important; color: __TEXT__ !important;
    text-align: center !important; font-size: 11px !important; font-weight: 750 !important;
}
section[data-testid="stSidebar"] div.stButton > button {
    min-height: 39px !important; padding: 7px 11px !important; border-radius: 9px !important;
    text-align: left !important; font-size: 12px !important; font-weight: 650 !important;
    border: 1px solid transparent !important;
    transition: background .16s ease, border-color .16s ease, transform .16s ease !important;
}
section[data-testid="stSidebar"] div.stButton > button[kind="secondary"] {
    color: __MUTED__ !important; background: transparent !important;
}
section[data-testid="stSidebar"] div.stButton > button[kind="secondary"]:hover {
    color: __TEXT__ !important; background: __HOVER__ !important;
    border-color: __BORDER__ !important; transform: translateX(2px) !important;
}
section[data-testid="stSidebar"] div.stButton > button[kind="primary"] {
    color: __TEXT__ !important; background: __ACCENT_SOFT__ !important;
    border-color: __ACCENT__ !important;
    box-shadow: inset 3px 0 0 __ACCENT__, 0 3px 10px __SHADOW__ !important;
    font-weight: 780 !important;
}
section[data-testid="stSidebar"] [data-testid="stExpander"] {
    background: __CARD__ !important; border: 1px solid __BORDER__ !important;
    border-radius: 11px !important; overflow: hidden !important;
}
section[data-testid="stSidebar"] [data-testid="stExpander"] summary {
    padding: 10px 12px !important; color: __TEXT__ !important;
    font-size: 12px !important; font-weight: 750 !important;
}
section[data-testid="stSidebar"] [data-testid="stExpander"] summary:hover { background: __HOVER__ !important; }
section[data-testid="stSidebar"] hr { border-color: __BORDER__ !important; opacity: .8 !important; }
section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {
    color: __MUTED__ !important; font-size: 10.5px !important; line-height: 1.5 !important;
}
@media (max-width: 760px) {
    section[data-testid="stSidebar"] .brand-box { padding: 10px !important; }
    section[data-testid="stSidebar"] div.stButton > button { min-height: 42px !important; }
}
</style>
"""


# Phase 10: dashboard metrics, result-table headers and expander consistency.
_PHASE10_CSS = """
<style>
/* Metric cards: consistent hierarchy and subtle theme accent */
.main [data-testid="stMetric"] {
    padding: 13px 15px !important;
    border: 1px solid __BORDER__ !important;
    border-radius: 12px !important;
    background: linear-gradient(145deg, __CARD__, __BG__) !important;
    box-shadow: 0 4px 14px __SHADOW__ !important;
}
.main [data-testid="stMetricLabel"] {
    color: __MUTED__ !important;
    font-size: 11px !important;
    font-weight: 700 !important;
}
.main [data-testid="stMetricValue"] {
    color: __TEXT__ !important;
    font-size: clamp(20px, 2vw, 27px) !important;
    font-weight: 820 !important;
    letter-spacing: -.45px !important;
}
.main [data-testid="stMetricDelta"] {
    font-size: 11px !important;
    font-weight: 650 !important;
}
/* Result table headers and toolbar surfaces */
.main [data-testid="stDataFrame"] [role="columnheader"],
.main [data-testid="stDataEditor"] [role="columnheader"] {
    font-weight: 750 !important;
}
.main [data-testid="stDataFrame"] canvas,
.main [data-testid="stDataEditor"] canvas {
    border-radius: 8px !important;
}
.main [data-testid="stDataFrame"] [data-testid="stElementToolbar"],
.main [data-testid="stDataEditor"] [data-testid="stElementToolbar"] {
    border-radius: 8px !important;
}
/* Expanders: cleaner summary row and readable expanded content */
.main [data-testid="stExpander"] {
    border: 1px solid __BORDER__ !important;
    border-radius: 11px !important;
    background: __CARD__ !important;
    overflow: hidden !important;
}
.main [data-testid="stExpander"] details summary {
    min-height: 40px !important;
    padding: 8px 12px !important;
    color: __TEXT__ !important;
    font-size: 12.5px !important;
    font-weight: 720 !important;
}
.main [data-testid="stExpander"] details summary:hover {
    background: __HOVER__ !important;
}
.main [data-testid="stExpander"] details[open] summary {
    border-bottom: 1px solid __BORDER__ !important;
}
.main [data-testid="stExpander"] details > div {
    padding-top: 10px !important;
}
/* Keep captions and secondary table notes visually subordinate */
.main [data-testid="stDataFrame"] + [data-testid="stCaptionContainer"],
.main [data-testid="stDataEditor"] + [data-testid="stCaptionContainer"] {
    margin-top: 3px !important;
}
@media (max-width: 640px) {
    .main [data-testid="stMetric"] {
        min-height: 82px !important;
        padding: 10px 11px !important;
    }
    .main [data-testid="stMetricValue"] {
        font-size: 20px !important;
    }
}
</style>
"""


# Phase 11: selection controls, form fields and secondary action polish.
_PHASE11_CSS = """
<style>
/* Checkbox, radio and toggle labels */
.main [data-testid="stCheckbox"] label,
.main [data-testid="stRadio"] label,
.main [data-testid="stToggle"] label {
    color: __TEXT__ !important;
    font-size: 12.5px !important;
    font-weight: 620 !important;
}
.main [data-testid="stCheckbox"] label p,
.main [data-testid="stRadio"] label p,
.main [data-testid="stToggle"] label p {
    color: __TEXT__ !important;
}
/* Selection control accent colour */
.main [data-testid="stCheckbox"] input:checked + div,
.main [data-testid="stRadio"] input:checked + div {
    border-color: __ACCENT__ !important;
}
.main [data-testid="stCheckbox"] [data-baseweb="checkbox"] > div,
.main [data-testid="stRadio"] [data-baseweb="radio"] > div {
    border-color: __BORDER__ !important;
}
/* Multiselect tags and selected values */
.main [data-testid="stMultiSelect"] [data-baseweb="tag"] {
    background: __ACCENT_SOFT__ !important;
    border: 1px solid __BORDER__ !important;
    border-radius: 7px !important;
}
.main [data-testid="stMultiSelect"] [data-baseweb="tag"] span {
    color: __TEXT__ !important;
    font-weight: 650 !important;
}
/* Secondary buttons and form action buttons */
.main [data-testid="stButton"] button[kind="secondary"],
.main [data-testid="stForm"] button {
    min-height: 37px !important;
    border: 1px solid __BORDER__ !important;
    border-radius: 9px !important;
    color: __TEXT__ !important;
    font-weight: 650 !important;
    transition: border-color .16s ease, background .16s ease, transform .16s ease !important;
}
.main [data-testid="stButton"] button[kind="secondary"]:hover,
.main [data-testid="stForm"] button:hover {
    border-color: __ACCENT__ !important;
    background: __ACCENT_SOFT__ !important;
}
/* Date/time and number controls follow the shared field style */
.main [data-testid="stDateInput"] input,
.main [data-testid="stTimeInput"] input,
.main [data-testid="stNumberInput"] input {
    color: __TEXT__ !important;
}
.main [data-testid="stDateInput"] [data-baseweb="input"],
.main [data-testid="stTimeInput"] [data-baseweb="input"],
.main [data-testid="stNumberInput"] [data-baseweb="input"] {
    border-radius: 9px !important;
}
/* Consistent disabled state remains legible */
.main button:disabled,
.main input:disabled,
.main textarea:disabled {
    opacity: .55 !important;
    cursor: not-allowed !important;
}
</style>
"""

# Phase 12: premium sidebar layout refinement (visual only).
_PHASE12_CSS = """
<style>
/* Sidebar surface and spacing */
section[data-testid="stSidebar"] {
    min-width: 286px !important;
    max-width: 286px !important;
}
section[data-testid="stSidebar"] > div {
    padding: 1.15rem .85rem 1.25rem .85rem !important;
}
section[data-testid="stSidebar"] [data-testid="stSidebarContent"] {
    gap: 0 !important;
}
section[data-testid="stSidebar"] .brand-box {
    position: relative !important;
    display: flex !important;
    align-items: center !important;
    gap: 12px !important;
    min-height: 66px !important;
    padding: 13px 12px !important;
    margin: 2px 0 10px 0 !important;
    border: 1px solid __BORDER__ !important;
    border-radius: 15px !important;
    background: linear-gradient(145deg, __CARD__ 0%, __SIDEBAR__ 100%) !important;
    box-shadow: 0 8px 22px __SHADOW__ !important;
}
section[data-testid="stSidebar"] .brand-box > span:first-child {
    flex: 0 0 42px !important;
    width: 42px !important;
    height: 42px !important;
    border-radius: 12px !important;
    font-size: 22px !important;
    background: linear-gradient(145deg, #f05a28 0%, #ff8a3d 100%) !important;
    box-shadow: 0 5px 14px rgba(255,100,45,.22) !important;
}
section[data-testid="stSidebar"] .brand-title {
    display: block !important;
    font-size: 13px !important;
    line-height: 1.45 !important;
    letter-spacing: -.15px !important;
    font-weight: 800 !important;
}
section[data-testid="stSidebar"] .ver-badge {
    margin-left: 4px !important;
    vertical-align: middle !important;
    padding: 2px 6px !important;
    border-radius: 6px !important;
    font-size: 9px !important;
}
section[data-testid="stSidebar"] .plan-pill {
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
    min-height: 32px !important;
    margin: 0 0 15px 0 !important;
    border: 1px solid __BORDER__ !important;
    border-radius: 9px !important;
    background: __ACCENT_SOFT__ !important;
    color: __ACCENT__ !important;
    font-size: 10.5px !important;
    font-weight: 800 !important;
    letter-spacing: .35px !important;
}
/* Navigation buttons */
section[data-testid="stSidebar"] div.stButton {
    margin: 0 0 5px 0 !important;
}
section[data-testid="stSidebar"] div.stButton > button {
    display: flex !important;
    align-items: center !important;
    min-height: 42px !important;
    width: 100% !important;
    padding: 8px 12px !important;
    border: 1px solid transparent !important;
    border-left: 3px solid transparent !important;
    border-radius: 10px !important;
    text-align: left !important;
    justify-content: flex-start !important;
    font-size: 12.5px !important;
    font-weight: 650 !important;
    letter-spacing: .05px !important;
    transition: background .16s ease, border-color .16s ease, transform .16s ease !important;
}
section[data-testid="stSidebar"] div.stButton > button[kind="secondary"] {
    color: __MUTED__ !important;
    -webkit-text-fill-color: __MUTED__ !important;
    background: transparent !important;
}
section[data-testid="stSidebar"] div.stButton > button[kind="secondary"]:hover {
    color: __TEXT__ !important;
    -webkit-text-fill-color: __TEXT__ !important;
    background: __HOVER__ !important;
    border-color: __BORDER__ !important;
    transform: translateX(2px) !important;
}
section[data-testid="stSidebar"] div.stButton > button[kind="primary"] {
    color: __ACCENT__ !important;
    -webkit-text-fill-color: __ACCENT__ !important;
    background: __ACCENT_SOFT__ !important;
    border-color: __BORDER__ !important;
    border-left: 3px solid __ACCENT__ !important;
    box-shadow: 0 4px 12px __SHADOW__ !important;
    font-weight: 800 !important;
}
section[data-testid="stSidebar"] div.stButton > button:focus-visible {
    outline: 2px solid __ACCENT__ !important;
    outline-offset: 2px !important;
}
/* Settings panel and footer */
section[data-testid="stSidebar"] [data-testid="stExpander"] {
    margin-top: 7px !important;
    border: 1px solid __BORDER__ !important;
    border-radius: 12px !important;
    background: __CARD__ !important;
    box-shadow: 0 5px 16px __SHADOW__ !important;
}
section[data-testid="stSidebar"] [data-testid="stExpander"] summary {
    min-height: 42px !important;
    padding: 10px 12px !important;
    font-size: 12px !important;
    font-weight: 750 !important;
}
section[data-testid="stSidebar"] hr {
    margin: 12px 2px !important;
    border-color: __BORDER__ !important;
    opacity: .8 !important;
}
section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] {
    padding: 2px 5px !important;
}
section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {
    color: __MUTED__ !important;
    font-size: 10px !important;
    line-height: 1.55 !important;
}
@media (max-width: 760px) {
    section[data-testid="stSidebar"] { min-width: 270px !important; max-width: 270px !important; }
    section[data-testid="stSidebar"] div.stButton > button { min-height: 44px !important; }
}
</style>
"""


# Phase 13: full-white canvas with colourful UI surfaces (visual-only).
_PHASE13_CSS = """
<style>
/* White canvas with a fresh emerald-and-teal visual identity. */
html, body, .stApp, .stAppViewContainer, [data-testid="stAppViewContainer"],
[data-testid="stMain"], [data-testid="stMainBlockContainer"],
section[data-testid="stSidebar"], section[data-testid="stSidebar"] > div {
    background: #ffffff !important; color: #172b2a !important;
}
[data-testid="stHeader"] { background: #ffffff !important; border-bottom: 1px solid #e4efec !important; }
.main, .main p, .main li, .main label, .main h1, .main h2, .main h3,
.main [data-testid="stMarkdownContainer"], .main [data-testid="stWidgetLabel"] { color: #172b2a !important; }
.main [data-testid="stCaptionContainer"], .main [data-testid="stCaptionContainer"] p { color: #647875 !important; }
/* White cards, mint highlights and emerald accent edges. */
.main [data-testid="stVerticalBlockBorderWrapper"], .main [data-testid="stForm"],
.main [data-testid="stExpander"], .main [data-testid="stDataFrame"], .main [data-testid="stDataEditor"] {
    background: #ffffff !important; border-color: #e0ebe8 !important;
    box-shadow: 0 5px 18px rgba(16,75,64,.065) !important;
}
.main [data-testid="stMetric"] {
    background: linear-gradient(145deg,#ffffff 55%,#effaf6 100%) !important;
    border: 1px solid #d5eee5 !important; border-top: 3px solid #07966f !important;
    box-shadow: 0 5px 16px rgba(7,150,111,.08) !important;
}
.main [data-testid="stMetricValue"] { color: #172b2a !important; -webkit-text-fill-color: #172b2a !important; }
.main [data-testid="stMetricLabel"] { color: #647875 !important; }
/* Emerald primary actions; teal secondary and green download actions. */
.main div.stButton > button[kind="primary"], .main [data-testid="stFormSubmitButton"] button {
    background: linear-gradient(110deg,#07865f,#0d9488) !important;
    color: #ffffff !important; -webkit-text-fill-color: #ffffff !important;
    border: 1px solid #07865f !important; box-shadow: 0 4px 12px rgba(7,134,95,.20) !important;
}
.main div.stButton > button[kind="secondary"] {
    background: #effaf7 !important; color: #087b70 !important;
    -webkit-text-fill-color: #087b70 !important; border: 1px solid #ccebe2 !important;
}
.main [data-testid="stDownloadButton"] button {
    background: #eaf8f0 !important; color: #087b55 !important;
    -webkit-text-fill-color: #087b55 !important; border: 1px solid #bde8d0 !important;
}
section[data-testid="stSidebar"] div.stButton > button[kind="primary"] {
    background: #e8f7f1 !important; color: #07865f !important;
    -webkit-text-fill-color: #07865f !important; border-left: 3px solid #07966f !important;
}
section[data-testid="stSidebar"] div.stButton > button[kind="secondary"] {
    color: #526965 !important; -webkit-text-fill-color: #526965 !important;
}
/* Clean white form fields with teal focus states and mint selection chips. */
div[data-baseweb="input"] > div, div[data-baseweb="textarea"] > div,
div[data-baseweb="select"] > div, .main input, .main textarea {
    background: #ffffff !important; color: #172b2a !important;
    -webkit-text-fill-color: #172b2a !important; border-color: #d7e5e1 !important;
}
div[data-baseweb="input"] > div:focus-within, div[data-baseweb="textarea"] > div:focus-within,
div[data-baseweb="select"] > div:focus-within {
    border-color: #07966f !important; box-shadow: 0 0 0 2px #c9f0e2 !important;
}
.main [data-testid="stMultiSelect"] [data-baseweb="tag"] { background: #e6f7f2 !important; border: 1px solid #c9eadf !important; }
.main [data-testid="stMultiSelect"] [data-baseweb="tag"] span { color: #087b70 !important; }
.main [data-testid="stTabs"] button[role="tab"][aria-selected="true"] { background: #e8f7f1 !important; color: #07865f !important; }
.main [data-testid="stTabs"] [data-baseweb="tab-highlight"] { background: #07966f !important; }
.main [data-testid="stProgress"] [role="progressbar"] > div { background: #07966f !important; }
.main [data-testid="stAlert"] { background: #f0faf7 !important; border-color: #ccebe2 !important; }
.main pre, .main [data-testid="stCode"] { background: #f5faf8 !important; color: #172b2a !important; }
.main hr, .main [data-testid="stDivider"] { border-color: #e0ebe8 !important; }
</style>
"""

# Phase 14: Modern SaaS Blue visual identity (visual-only; preserves all app workflows).
_PHASE14_CSS = """
<style>
/* Bright white canvas and crisp blue typography. */
html, body, .stApp, .stAppViewContainer, [data-testid="stAppViewContainer"],
[data-testid="stMain"], [data-testid="stMainBlockContainer"],
section[data-testid="stSidebar"], section[data-testid="stSidebar"] > div {
    background: #ffffff !important; color: #102a56 !important;
}
[data-testid="stHeader"] { background: #ffffff !important; border-bottom: 1px solid #e5efff !important; }
.main, .main p, .main li, .main label, .main h1, .main h2, .main h3,
.main [data-testid="stMarkdownContainer"], .main [data-testid="stWidgetLabel"] { color: #102a56 !important; }
.main [data-testid="stCaptionContainer"], .main [data-testid="stCaptionContainer"] p { color: #64748b !important; }
/* Clean white panels with subtle blue borders and shadows. */
.main [data-testid="stVerticalBlockBorderWrapper"], .main [data-testid="stForm"],
.main [data-testid="stExpander"], .main [data-testid="stDataFrame"], .main [data-testid="stDataEditor"] {
    background: #ffffff !important; border-color: #dbeafe !important;
    box-shadow: 0 5px 20px rgba(22,119,242,.07) !important;
}
.main [data-testid="stMetric"] {
    background: linear-gradient(145deg,#ffffff 48%,#edf5ff 100%) !important;
    border: 1px solid #d7e8ff !important; border-top: 3px solid #1677f2 !important;
    box-shadow: 0 5px 16px rgba(22,119,242,.08) !important;
}
.main [data-testid="stMetricValue"] { color: #102a56 !important; -webkit-text-fill-color: #102a56 !important; }
.main [data-testid="stMetricLabel"] { color: #64748b !important; }
/* Blue-to-cyan primary actions, soft blue secondary actions. */
.main div.stButton > button[kind="primary"], .main [data-testid="stFormSubmitButton"] button {
    background: linear-gradient(105deg,#1266dc,#079fe8) !important;
    color: #ffffff !important; -webkit-text-fill-color: #ffffff !important;
    border: 1px solid #1677f2 !important; box-shadow: 0 4px 13px rgba(22,119,242,.20) !important;
}
.main div.stButton > button[kind="primary"]:hover, .main [data-testid="stFormSubmitButton"] button:hover {
    filter: brightness(1.06) !important; box-shadow: 0 6px 16px rgba(22,119,242,.24) !important;
}
.main div.stButton > button[kind="secondary"] {
    background: #f1f7ff !important; color: #155fc0 !important;
    -webkit-text-fill-color: #155fc0 !important; border: 1px solid #cfe2ff !important;
}
.main [data-testid="stDownloadButton"] button {
    background: #eaf8ff !important; color: #087eae !important;
    -webkit-text-fill-color: #087eae !important; border: 1px solid #bfe9ff !important;
}
/* Sidebar brand, active navigation and version accents. */
section[data-testid="stSidebar"] .brand-box { border-color: #dbeafe !important; background: linear-gradient(135deg,#ffffff,#f3f8ff) !important; }
section[data-testid="stSidebar"] .brand-box > span:first-child {
    background: linear-gradient(135deg,#1677f2,#08a5e8) !important;
    box-shadow: 0 5px 14px rgba(22,119,242,.22) !important;
}
section[data-testid="stSidebar"] .brand-title { color: #102a56 !important; }
section[data-testid="stSidebar"] .ver-badge { color: #1266dc !important; background: #eaf3ff !important; }
section[data-testid="stSidebar"] div.stButton > button[kind="primary"] {
    background: #eaf3ff !important; color: #1266dc !important;
    -webkit-text-fill-color: #1266dc !important; border-left: 3px solid #1677f2 !important;
}
section[data-testid="stSidebar"] div.stButton > button[kind="secondary"] {
    color: #526782 !important; -webkit-text-fill-color: #526782 !important;
}
section[data-testid="stSidebar"] div.stButton > button[kind="secondary"]:hover { background: #f4f8ff !important; color: #102a56 !important; }
/* Inputs, focus rings, tabs, chips and progress indicators. */
div[data-baseweb="input"] > div, div[data-baseweb="textarea"] > div,
div[data-baseweb="select"] > div, .main input, .main textarea {
    background: #ffffff !important; color: #102a56 !important;
    -webkit-text-fill-color: #102a56 !important; border-color: #d5e3f5 !important;
}
div[data-baseweb="input"] > div:focus-within, div[data-baseweb="textarea"] > div:focus-within,
div[data-baseweb="select"] > div:focus-within {
    border-color: #1677f2 !important; box-shadow: 0 0 0 2px #dcecff !important;
}
.main [data-testid="stMultiSelect"] [data-baseweb="tag"] { background: #eaf3ff !important; border: 1px solid #cfe2ff !important; }
.main [data-testid="stMultiSelect"] [data-baseweb="tag"] span { color: #155fc0 !important; }
.main [data-testid="stTabs"] button[role="tab"][aria-selected="true"] { background: #eaf3ff !important; color: #1266dc !important; }
.main [data-testid="stTabs"] [data-baseweb="tab-highlight"] { background: #1677f2 !important; }
.main [data-testid="stProgress"] [role="progressbar"] > div { background: linear-gradient(90deg,#1677f2,#08a5e8) !important; }
.main [data-testid="stAlert"] { background: #f1f7ff !important; border-color: #cfe2ff !important; }
.main pre, .main [data-testid="stCode"] { background: #f5f9ff !important; color: #102a56 !important; }
.main hr, .main [data-testid="stDivider"] { border-color: #e2ecfa !important; }
/* Subtle colour variety in dashboard metric cards. */
.main [data-testid="stMetric"]:nth-of-type(4n+2) { border-top-color: #10b8a5 !important; }
.main [data-testid="stMetric"]:nth-of-type(4n+3) { border-top-color: #8b5cf6 !important; }
.main [data-testid="stMetric"]:nth-of-type(4n+4) { border-top-color: #f59e0b !important; }
</style>
"""

# Phase 15: Midnight Graphite dashboard layout (visual-only; all existing tools remain intact).
_PHASE15_CSS = """
<style>
/* Full deep-graphite workspace and sidebar. */
html, body, .stApp, .stAppViewContainer, [data-testid="stAppViewContainer"],
[data-testid="stMain"], [data-testid="stMainBlockContainer"],
section[data-testid="stSidebar"], section[data-testid="stSidebar"] > div,
[data-testid="stHeader"] {
    background: #081426 !important; color: #edf4ff !important;
}
[data-testid="stHeader"] { border-bottom: 1px solid #1c3150 !important; }
.main, .main p, .main li, .main label, .main h1, .main h2, .main h3,
.main [data-testid="stMarkdownContainer"], .main [data-testid="stWidgetLabel"],
section[data-testid="stSidebar"] { color: #edf4ff !important; }
.main [data-testid="stCaptionContainer"], .main [data-testid="stCaptionContainer"] p { color: #9aacc7 !important; }
/* Layered graphite panels, subtle borders and depth. */
.main [data-testid="stVerticalBlockBorderWrapper"], .main [data-testid="stForm"],
.main [data-testid="stExpander"], .main [data-testid="stDataFrame"], .main [data-testid="stDataEditor"] {
    background: #101f36 !important; border-color: #263b5b !important;
    box-shadow: 0 8px 24px rgba(0,0,0,.22) !important;
}
.main [data-testid="stMetric"] {
    background: linear-gradient(145deg,#132944 0%,#102039 68%,#172c49 100%) !important;
    border: 1px solid #294566 !important; border-top: 3px solid #2878ff !important;
    border-radius: 15px !important; box-shadow: 0 8px 20px rgba(0,0,0,.18) !important;
}
.main [data-testid="stMetricValue"], .main [data-testid="stMetricLabel"],
.main [data-testid="stMetricDelta"] { color: #edf4ff !important; -webkit-text-fill-color: #edf4ff !important; }
/* Electric-blue primary actions and refined secondary controls. */
.main div.stButton > button[kind="primary"], .main [data-testid="stFormSubmitButton"] button {
    background: linear-gradient(105deg,#7138e8 0%,#246bfa 55%,#08b8e8 100%) !important;
    color: #ffffff !important; -webkit-text-fill-color: #ffffff !important;
    border: 1px solid #397cf5 !important; box-shadow: 0 5px 16px rgba(37,107,250,.25) !important;
}
.main div.stButton > button[kind="secondary"] {
    background: #172a45 !important; color: #dceaff !important;
    -webkit-text-fill-color: #dceaff !important; border: 1px solid #30496d !important;
}
.main [data-testid="stDownloadButton"] button {
    background: #10364a !important; color: #42d8ed !important;
    -webkit-text-fill-color: #42d8ed !important; border: 1px solid #17627c !important;
}
/* Sidebar brand, active navigation and user plan surfaces. */
section[data-testid="stSidebar"] [data-testid="stVerticalBlockBorderWrapper"] {
    background: #0d1c32 !important; border-color: #243a5c !important;
}
section[data-testid="stSidebar"] .brand-box {
    background: linear-gradient(135deg,#14294a,#101c35) !important; border-color: #304a75 !important;
}
section[data-testid="stSidebar"] .brand-box > span:first-child {
    background: linear-gradient(135deg,#7138e8,#087ff5) !important;
    box-shadow: 0 5px 18px rgba(61,103,255,.28) !important;
}
section[data-testid="stSidebar"] .brand-title { color: #f2f6ff !important; }
section[data-testid="stSidebar"] .ver-badge { color: #b9d4ff !important; background: #1b3558 !important; }
section[data-testid="stSidebar"] div.stButton > button[kind="primary"] {
    background: linear-gradient(100deg,#5930c7,#245ee8) !important;
    color: #ffffff !important; -webkit-text-fill-color: #ffffff !important;
    border: 1px solid #654ce5 !important; box-shadow: 0 4px 14px rgba(87,57,210,.2) !important;
}
section[data-testid="stSidebar"] div.stButton > button[kind="secondary"] {
    background: transparent !important; color: #c1cee2 !important; -webkit-text-fill-color: #c1cee2 !important;
}
section[data-testid="stSidebar"] div.stButton > button[kind="secondary"]:hover { background: #142945 !important; color: #ffffff !important; }
/* Dark inputs, dropdowns, tags, tabs, alerts and code areas. */
div[data-baseweb="input"] > div, div[data-baseweb="textarea"] > div,
div[data-baseweb="select"] > div, .main input, .main textarea {
    background: #0b1a2e !important; color: #edf4ff !important;
    -webkit-text-fill-color: #edf4ff !important; border-color: #304765 !important;
}
div[data-baseweb="input"] > div:focus-within, div[data-baseweb="textarea"] > div:focus-within,
div[data-baseweb="select"] > div:focus-within {
    border-color: #3985ff !important; box-shadow: 0 0 0 2px rgba(40,120,255,.22) !important;
}
.main [data-testid="stMultiSelect"] [data-baseweb="tag"] { background: #20375c !important; border: 1px solid #365b91 !important; }
.main [data-testid="stMultiSelect"] [data-baseweb="tag"] span { color: #d8e8ff !important; }
.main [data-testid="stTabs"] button[role="tab"] { color: #aebed5 !important; }
.main [data-testid="stTabs"] button[role="tab"][aria-selected="true"] { background: #1b3558 !important; color: #80b6ff !important; }
.main [data-testid="stTabs"] [data-baseweb="tab-highlight"] { background: #3985ff !important; }
.main [data-testid="stProgress"] [role="progressbar"] > div { background: linear-gradient(90deg,#7138e8,#2878ff,#08b8e8) !important; }
.main [data-testid="stAlert"] { background: #142945 !important; border-color: #34547e !important; color: #e4efff !important; }
.main pre, .main [data-testid="stCode"] { background: #0a1729 !important; color: #d8e8ff !important; }
.main hr, .main [data-testid="stDivider"] { border-color: #263b5b !important; }
/* Data grid and charts retain legible contrast on the dark canvas. */
.main [data-testid="stDataFrame"] *, .main [data-testid="stDataEditor"] * { color: #e3edfc !important; }
.main svg text { fill: #c6d5eb !important; }
</style>
"""


# ---------------------------------------------------------------------------
# Phase 16 — consistent responsive polish across every existing tool page.
# Presentation only: no crawler, database, or widget behavior is changed.
# ---------------------------------------------------------------------------
_PHASE16_CSS = """
<style>
/* Consistent page heading hierarchy across all 17 tool screens. */
.main .page-header-wrap, .main .ef-head {
    padding: 4px 0 16px !important;
    margin: 0 0 18px !important;
    border-bottom: 1px solid #263b5b !important;
}
.main .page-header-wrap .eyebrow, .main .ef-crumb {
    color: #62b8ff !important;
    font-size: 10px !important;
    font-weight: 800 !important;
    letter-spacing: 1.25px !important;
    text-transform: uppercase !important;
}
.main .page-main-title {
    color: #f4f7ff !important;
    font-size: clamp(22px, 2.2vw, 30px) !important;
    font-weight: 800 !important;
    letter-spacing: -.65px !important;
    line-height: 1.2 !important;
    margin: 7px 0 6px !important;
}
.main .page-sub-desc {
    color: #a9bad2 !important;
    font-size: 13px !important;
    line-height: 1.65 !important;
    max-width: 940px !important;
}
/* Tool panels use one consistent surface and depth. */
.main [data-testid="stVerticalBlockBorderWrapper"],
.main [data-testid="stForm"], .main [data-testid="stExpander"] {
    border-radius: 14px !important;
}
.main [data-testid="stVerticalBlockBorderWrapper"] {
    transition: border-color .18s ease, box-shadow .18s ease !important;
}
.main [data-testid="stVerticalBlockBorderWrapper"]:hover {
    border-color: #365782 !important;
    box-shadow: 0 10px 28px rgba(0,0,0,.25) !important;
}
.main h1, .main h2, .main h3 {
    letter-spacing: -.35px !important;
}
.main [data-testid="stWidgetLabel"] label,
.main [data-testid="stWidgetLabel"] p {
    color: #d6e3f5 !important;
    font-weight: 650 !important;
}
/* More legible, consistent controls and keyboard focus. */
.main div.stButton > button, .main [data-testid="stDownloadButton"] button,
.main [data-testid="stFormSubmitButton"] button {
    min-height: 40px !important;
    border-radius: 10px !important;
    font-weight: 700 !important;
    transition: transform .15s ease, filter .15s ease, box-shadow .15s ease !important;
}
.main div.stButton > button:hover, .main [data-testid="stDownloadButton"] button:hover,
.main [data-testid="stFormSubmitButton"] button:hover {
    filter: brightness(1.1) !important;
    transform: translateY(-1px) !important;
}
.main input:focus, .main textarea:focus {
    outline: none !important;
}
.main [data-testid="stDataFrame"], .main [data-testid="stDataEditor"] {
    border: 1px solid #263b5b !important;
    border-radius: 12px !important;
    overflow: hidden !important;
}
.main [data-testid="stTabs"] [role="tab"] {
    font-weight: 700 !important;
    padding: 9px 13px !important;
}
.main [data-testid="stAlert"] { border-radius: 11px !important; }
.main [data-testid="stProgress"] { margin: 8px 0 !important; }
/* Smaller screens: avoid cramped cards, clipped tabs, and oversized padding. */
@media (max-width: 900px) {
    .block-container { padding-left: 1rem !important; padding-right: 1rem !important; }
    .main .page-main-title { font-size: 23px !important; }
    .main [data-testid="stHorizontalBlock"] { gap: .7rem !important; }
}
@media (max-width: 640px) {
    .block-container { padding-top: .55rem !important; }
    .main .page-header-wrap, .main .ef-head { margin-bottom: 12px !important; }
    .main .page-main-title { font-size: 21px !important; }
    .main [data-testid="stTabs"] [role="tab"] { font-size: 12px !important; padding: 7px 9px !important; }
    .main div.stButton > button, .main [data-testid="stDownloadButton"] button { min-height: 42px !important; }
}
</style>
"""

def apply_modern_theme(mode: str = "Light") -> None:
    """Screenshot-style look: clean sidebar, top bar, cards, buttons. Purani theme ke baad call karein."""
    css = _MODERN_CSS + _PHASE3_CSS + _PHASE4_CSS + _PHASE5_CSS + _PHASE6_CSS + _PHASE7_CSS + _PHASE8_CSS + _PHASE9_CSS + _PHASE10_CSS + _PHASE11_CSS + _PHASE12_CSS + _PHASE13_CSS + _PHASE14_CSS + _PHASE15_CSS + _PHASE16_CSS
    for key, value in _THEMES.get(mode, _THEMES["Light"]).items():
        css = css.replace(f"__{key}__", value)
    st.markdown(css, unsafe_allow_html=True)
