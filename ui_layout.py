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
