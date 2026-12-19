"""
ui_layout.py — additive UI layer for SEO Smart Crawler (Streamlit).

Sirf display helpers hain. Koi crawl / database / extraction logic is file me nahi hai,
is liye purane working functions par iska koi asar nahi parta.
"""
from html import escape

import requests
import streamlit as st

_CARD_COLORS = {
    "indigo": ("#6366f1", "rgba(99,102,241,.08)"),
    "teal": ("#14b8a6", "rgba(20,184,166,.08)"),
    "amber": ("#f59e0b", "rgba(245,158,11,.10)"),
    "green": ("#10b981", "rgba(16,185,129,.08)"),
    "red": ("#ef4444", "rgba(239,68,68,.08)"),
}

_CSS = """
<style>
.ui-stat-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(200px,1fr)); gap:14px; margin:6px 0 16px 0; }
.ui-stat-card { border:1px solid rgba(148,163,184,.35); border-left-width:4px; border-radius:12px; padding:12px 16px; }
.ui-stat-label { font-size:12.5px; opacity:.75; margin-bottom:2px; }
.ui-stat-value { font-size:24px; font-weight:750; line-height:1.2; }
.ui-stat-note { display:inline-block; margin-top:6px; font-size:11.5px; font-weight:600; padding:2px 9px; border-radius:999px; background:rgba(148,163,184,.18); }
.ui-chip-row { display:flex; flex-wrap:wrap; gap:8px; margin:4px 0 14px 0; }
.ui-chip { font-size:12.5px; font-weight:650; padding:5px 12px; border-radius:8px; border:1px solid rgba(148,163,184,.35); }
.ui-chip.green { background:rgba(16,185,129,.10); color:#047857; }
.ui-chip.amber { background:rgba(245,158,11,.12); color:#b45309; }
.ui-chip.red { background:rgba(239,68,68,.10); color:#b91c1c; }
.ui-chip.blue { background:rgba(59,130,246,.10); color:#1d4ed8; }
</style>
"""


def inject_css() -> None:
    st.markdown(_CSS, unsafe_allow_html=True)


def stat_cards(items) -> None:
    """items: list of (label, value, color, note). color in indigo/teal/amber/green/red."""
    inject_css()
    cards = []
    for label, value, color, *rest in items:
        note = rest[0] if rest else ""
        border, bg = _CARD_COLORS.get(color, _CARD_COLORS["indigo"])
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
.block-container { max-width: 1480px !important; padding-top: 1rem !important; }

/* ---------- Sidebar ---------- */
section[data-testid="stSidebar"], section[data-testid="stSidebar"] > div { background: __SIDEBAR__ !important; border-right: 1px solid __BORDER__ !important; }
section[data-testid="stSidebar"] .brand-title { font-size: 19px !important; font-weight: 800 !important; color: __TEXT__ !important; }
section[data-testid="stSidebar"] .ver-badge { background: __ACCENT_SOFT__ !important; color: __ACCENT__ !important; border: none !important; font-size: 11px !important; border-radius: 999px !important; padding: 2px 9px !important; }
section[data-testid="stSidebar"] .plan-pill { background: transparent !important; border: none !important; color: __MUTED__ !important; padding-left: 0 !important; font-size: 11.5px !important; }
section[data-testid="stSidebar"] div.stButton > button {
    width: 100% !important; justify-content: flex-start !important; text-align: left !important;
    border-radius: 10px !important; padding: 0.5rem 0.85rem !important; font-size: 14.5px !important;
    box-shadow: none !important; transform: none !important; border: none !important; border-left: 3px solid transparent !important;
}
section[data-testid="stSidebar"] div.stButton > button[kind="secondary"] {
    background: transparent !important; color: __MUTED__ !important; -webkit-text-fill-color: __MUTED__ !important; font-weight: 500 !important;
}
section[data-testid="stSidebar"] div.stButton > button[kind="secondary"]:hover {
    background: __HOVER__ !important; color: __TEXT__ !important; -webkit-text-fill-color: __TEXT__ !important;
}
section[data-testid="stSidebar"] div.stButton > button[kind="primary"] {
    background: __ACCENT_SOFT__ !important; color: __ACCENT__ !important; -webkit-text-fill-color: __ACCENT__ !important;
    border-left: 3px solid __ACCENT__ !important; font-weight: 700 !important;
}
section[data-testid="stSidebar"] .sidebar-section-label {
    font-size: 12.5px !important; font-weight: 700 !important; color: __TEXT__ !important; letter-spacing: .02em; margin-bottom: 6px;
}

/* ---------- Top bar ---------- */
.app-topbar-title strong { font-size: 19px !important; font-weight: 800 !important; color: __TEXT__ !important; }
.app-topbar-title span { color: __TEXT__ !important; font-size: 17px !important; font-weight: 700 !important; }
.app-topbar-title small { color: __MUTED__ !important; background: __HOVER__; padding: 2px 8px; border-radius: 999px; }
.status-pill { font-size: 12px !important; padding: 6px 12px !important; display: inline-flex !important; align-items: center; gap: 6px; }
.status-pill::before { content: ""; width: 7px; height: 7px; border-radius: 50%; background: currentColor; display: inline-block; }
.status-active { background: #ecfdf5 !important; color: #047857 !important; border-color: #a7f3d0 !important; }
.status-ready { background: #eff6ff !important; color: #1d4ed8 !important; border-color: #bfdbfe !important; }
.status-idle { background: __HOVER__ !important; color: __MUTED__ !important; border-color: __BORDER__ !important; }

/* ---------- Page header ---------- */
.page-header-wrap { margin-bottom: 14px !important; }
.page-header-wrap .eyebrow { display: none !important; }
.page-main-title { font-size: 24px !important; font-weight: 800 !important; color: __TEXT__ !important; letter-spacing: -0.3px !important; }
.page-sub-desc { color: __MUTED__ !important; font-size: 14px !important; }

/* ---------- Cards / containers ---------- */
[data-testid="stVerticalBlockBorderWrapper"] {
    background: __CARD__ !important; border: 1px solid __BORDER__ !important; border-radius: 14px !important;
    padding: 18px 22px !important; box-shadow: 0 1px 3px __SHADOW__ !important;
}
div[data-testid="stMetric"] {
    background: __CARD__ !important; border: 1px solid __BORDER__ !important; border-left: 4px solid __ACCENT__ !important;
    border-radius: 12px !important; box-shadow: none !important; transform: none !important; padding: 12px 16px !important;
}
div[data-testid="stMetric"]:hover { transform: none !important; box-shadow: 0 2px 8px __SHADOW__ !important; border-color: __BORDER__ !important; border-left-color: __ACCENT__ !important; }
div[data-testid="stMetric"] [data-testid="stMetricValue"] {
    background: none !important; -webkit-background-clip: initial !important;
    color: __TEXT__ !important; -webkit-text-fill-color: __TEXT__ !important; font-size: 26px !important; font-weight: 800 !important;
}
div[data-testid="stMetric"] [data-testid="stMetricLabel"] { color: __MUTED__ !important; }

/* ---------- Buttons ---------- */
.main div.stButton > button[kind="primary"] {
    background: linear-gradient(90deg, #4f46e5, #7c3aed) !important; color: #ffffff !important; -webkit-text-fill-color: #ffffff !important;
    border: none !important; border-radius: 10px !important; font-weight: 650 !important; box-shadow: none !important;
}
.main div.stButton > button[kind="primary"]:hover { filter: brightness(1.07); transform: none !important; box-shadow: 0 4px 12px rgba(79,70,229,.30) !important; }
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
[data-testid="stDataFrame"] { border: 1px solid __BORDER__ !important; border-radius: 12px !important; box-shadow: none !important; }
[data-testid="stProgress"] [role="progressbar"] > div { background-color: __ACCENT__ !important; }
.empty-state { border: 1px dashed __BORDER__ !important; border-radius: 14px !important; background: __CARD__ !important; }
</style>
"""

_THEMES = {
    "Light": {
        "BG": "#f8fafc", "SIDEBAR": "#ffffff", "CARD": "#ffffff", "BORDER": "#e5e7eb", "TEXT": "#0f172a",
        "MUTED": "#64748b", "ACCENT": "#4f46e5", "ACCENT_SOFT": "#eef2ff", "HOVER": "#f1f5f9", "SHADOW": "rgba(15,23,42,.06)",
    },
    "Dark": {
        "BG": "#0b1220", "SIDEBAR": "#0f172a", "CARD": "#111a2e", "BORDER": "#25324a", "TEXT": "#e2e8f0",
        "MUTED": "#94a3b8", "ACCENT": "#818cf8", "ACCENT_SOFT": "rgba(99,102,241,.18)", "HOVER": "rgba(148,163,184,.12)", "SHADOW": "rgba(0,0,0,.35)",
    },
}


def apply_modern_theme(mode: str = "Light") -> None:
    """Screenshot-style look: clean sidebar, top bar, cards, buttons. Purani theme ke baad call karein."""
    css = _MODERN_CSS
    for key, value in _THEMES.get(mode, _THEMES["Light"]).items():
        css = css.replace(f"__{key}__", value)
    st.markdown(css, unsafe_allow_html=True)
