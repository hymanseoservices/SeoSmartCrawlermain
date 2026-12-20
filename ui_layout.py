"""
ui_layout.py — Dual-Theme SaaS UI layer for SEO Smart Crawler (Streamlit).

Supports BOTH designs cleanly via the top-bar Sun/Moon theme toggle:
  • Light Mode — Clean SaaS Light (matches the 6 inner-page designs: Email Filters,
                 Crawl Queue, Crawl Database, Backlink Finder, Email Extraction,
                 Unique Domain Finder)
  • Dark Mode  — Cosmic Midnight Neon (matches the Dashboard hero design)

Sirf display helpers aur CSS hai. Koi crawl / database / extraction logic is file me nahi hai,
is liye purane working functions par iska koi asar nahi parta.
"""
from html import escape

import requests
import streamlit as st

_THEMES = {
    "Light": {
        "BG": "#f5f7fb",
        "SIDEBAR": "#ffffff",
        "CARD": "#ffffff",
        "CARD_ELEV": "#f8fafc",
        "BORDER": "#e2e8f0",
        "BORDER_GLOW": "rgba(79, 70, 229, 0.28)",
        "TEXT": "#0f172a",
        "MUTED": "#64748b",
        "ACCENT": "#4f46e5",
        "ACCENT_2": "#7c3aed",
        "ACCENT_SOFT": "#eef2ff",
        "HOVER": "#f1f5f9",
        "SHADOW": "rgba(15, 23, 42, 0.06)",
    },
    "Dark": {
        "BG": "#050b18",
        "SIDEBAR": "#070f21",
        "CARD": "#0c1830",
        "CARD_ELEV": "#101f3d",
        "BORDER": "#1e355f",
        "BORDER_GLOW": "rgba(56, 189, 248, 0.34)",
        "TEXT": "#f1f6ff",
        "MUTED": "#90a7cc",
        "ACCENT": "#2997ff",
        "ACCENT_2": "#7c3aed",
        "ACCENT_SOFT": "rgba(37, 99, 235, 0.22)",
        "HOVER": "#13264a",
        "SHADOW": "rgba(0, 0, 0, 0.42)",
    },
}

_CARD_COLORS_LIGHT = {
    "indigo": ("#4f46e5", "#eef2ff", "#6366f1"),
    "teal":   ("#0891b2", "#ecfeff", "#06b6d4"),
    "amber":  ("#d97706", "#fffbeb", "#f59e0b"),
    "green":  ("#059669", "#ecfdf5", "#10b981"),
    "red":    ("#e11d48", "#fff1f2", "#f43f5e"),
    "purple": ("#7c3aed", "#f5f3ff", "#8b5cf6"),
}

_CARD_COLORS_DARK = {
    "indigo": ("#818cf8", "linear-gradient(135deg, rgba(37,99,235,.26), rgba(11,24,52,.94))", "#38bdf8"),
    "teal":   ("#22d3ee", "linear-gradient(135deg, rgba(6,182,212,.26), rgba(7,26,42,.94))", "#22d3ee"),
    "amber":  ("#fbbf24", "linear-gradient(135deg, rgba(245,158,11,.24), rgba(34,20,8,.94))", "#fbbf24"),
    "green":  ("#34d399", "linear-gradient(135deg, rgba(16,185,129,.24), rgba(6,34,26,.94))", "#34d399"),
    "red":    ("#fb7185", "linear-gradient(135deg, rgba(239,68,68,.24), rgba(36,12,20,.94))", "#fb7185"),
    "purple": ("#c084fc", "linear-gradient(135deg, rgba(168,85,247,.26), rgba(28,14,52,.94))", "#e879f9"),
}

_SPARK_PATHS = {
    "indigo": "M0,22 C14,20 22,12 36,15 C50,18 62,8 80,4",
    "teal":   "M0,20 C16,24 28,10 44,13 C58,16 68,6 80,3",
    "amber":  "M0,18 C14,23 26,11 40,15 C54,19 66,9 80,6",
    "green":  "M0,24 C16,18 30,20 44,12 C58,5 68,8 80,3",
    "red":    "M0,6 C16,12 28,10 44,18 C58,22 68,18 80,20",
    "purple": "M0,21 C18,16 32,20 48,10 C60,6 70,9 80,4",
}

_SHARED_WIDGET_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

html, body, .stApp, .stAppViewContainer, [data-testid="stAppViewContainer"],
[data-testid="stMain"], [data-testid="stMainBlockContainer"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
}
[data-testid="stHeader"] {
    background: transparent !important;
    border-bottom: none !important;
    height: 2.2rem !important;
}
.block-container {
    max-width: 1560px !important;
    padding: 0.65rem 1.45rem 2.2rem 1.45rem !important;
}

/* Stat cards grid */
.ui-stat-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(205px, 1fr));
    gap: 14px;
    margin: 6px 0 18px 0;
}
.ui-stat-card {
    position: relative;
    overflow: hidden;
    border-radius: 15px;
    padding: 15px 18px 16px 18px;
    transition: transform .16s ease, box-shadow .16s ease;
}
.ui-stat-card:hover { transform: translateY(-2px); }
.ui-stat-label { font-size: 12px; font-weight: 600; margin-bottom: 4px; }
.ui-stat-value { font-size: 26px; font-weight: 800; line-height: 1.18; letter-spacing: -0.5px; }
.ui-stat-note {
    display: inline-block;
    margin-top: 9px;
    font-size: 11px;
    font-weight: 700;
    padding: 3px 10px;
    border-radius: 999px;
}
.ui-stat-spark {
    position: absolute;
    right: 14px;
    bottom: 14px;
    width: 78px;
    height: 28px;
    pointer-events: none;
    opacity: 0.9;
}

/* Status chips */
.ui-chip-row { display: flex; flex-wrap: wrap; gap: 8px; margin: 4px 0 14px 0; }
.ui-chip {
    font-size: 12px; font-weight: 700; padding: 5px 12px; border-radius: 999px;
    display: inline-flex; align-items: center; gap: 5px;
}

/* Brand & sidebar layout */
.brand-box {
    display: flex !important; align-items: center !important; gap: 11px !important;
    padding: 8px 7px 14px 7px !important; margin: 0 0 10px 0 !important;
    border-bottom: 1px solid var(--sidebar-divider, rgba(148,163,184,.2)) !important;
}
.brand-rocket-emblem {
    flex: 0 0 40px; width: 40px; height: 40px; border-radius: 12px;
    display: inline-flex; align-items: center; justify-content: center;
    font-size: 20px; box-shadow: 0 5px 14px rgba(37,99,235,.16);
}
.brand-meta { display: flex; flex-direction: column; line-height: 1.15; min-width: 0; }
.brand-title-line { display: flex; align-items: center; gap: 6px; font-size: 14px; font-weight: 800; letter-spacing: -0.35px; white-space: nowrap; }
.brand-sub-line { display: inline-flex; align-items: center; gap: 6px; font-size: 10.5px; font-weight: 600; letter-spacing: .2px; margin-top: 4px; opacity: .78; }
.ver-badge {
    display: inline-flex !important; align-items: center !important;
    padding: 2px 6px !important; border-radius: 999px !important;
    font-size: 9px !important; font-weight: 800 !important; line-height: 1.25 !important;
}
.sidebar-section-label {
    font-size: 9.5px; font-weight: 800; text-transform: uppercase; letter-spacing: 1px;
    padding: 11px 9px 5px 9px; margin-top: 7px;
    display: flex; align-items: center; gap: 6px;
}
section[data-testid="stSidebar"] { min-width: 276px !important; max-width: 276px !important; }
section[data-testid="stSidebar"] > div { padding: 0.78rem 0.72rem 1rem 0.72rem !important; }
section[data-testid="stSidebar"] div.stButton { margin: 1px 0 !important; }
section[data-testid="stSidebar"] div.stButton > button {
    width: 100% !important; min-height: 35px !important; padding: 5px 10px !important;
    border-radius: 9px !important; justify-content: flex-start !important; text-align: left !important;
    font-size: 12.5px !important; font-weight: 600 !important; box-shadow: none !important;
    transition: background-color .15s ease, border-color .15s ease, color .15s ease !important;
}
section[data-testid="stSidebar"] [data-testid="stExpander"] {
    margin: 5px 0 2px !important; overflow: hidden !important;
}
section[data-testid="stSidebar"] [data-testid="stExpander"] summary {
    min-height: 36px !important; padding: 0 10px !important; font-size: 12.5px !important;
}
section[data-testid="stSidebar"] [data-testid="stExpander"] details > div {
    padding: 2px 8px 8px !important;
}
section[data-testid="stSidebar"] [data-testid="stExpander"] details > div [data-testid="stVerticalBlock"] {
    gap: .25rem !important;
}

/* Top bar */
.cosmic-topbar {
    display: flex; align-items: center; justify-content: space-between;
    gap: 14px; padding: 10px 16px; margin: 0 0 14px 0;
    border-radius: 14px;
}
.cosmic-topbar-left { display: flex; align-items: center; gap: 11px; min-width: 0; }
.cosmic-wave { font-size: 24px; line-height: 1; }
.cosmic-greeting { font-size: 18px; font-weight: 800; letter-spacing: -0.3px; line-height: 1.2; }
.cosmic-sub { font-size: 12px; margin-top: 2px; }
.cosmic-topbar-right { display: flex; align-items: center; gap: 9px; flex-wrap: wrap; justify-content: flex-end; }
.online-badge {
    display: inline-flex; align-items: center; gap: 6px;
    padding: 5px 11px; border-radius: 999px; font-size: 11.5px; font-weight: 700; white-space: nowrap;
}
.online-dot { width: 7px; height: 7px; border-radius: 50%; display: inline-block; }
.status-pill {
    font-size: 11.5px !important; font-weight: 700 !important; padding: 5px 11px !important;
    border-radius: 999px !important; display: inline-flex !important; align-items: center !important;
    gap: 6px !important; white-space: nowrap !important;
}
.avatar-badge {
    width: 32px; height: 32px; border-radius: 50%;
    display: inline-flex; align-items: center; justify-content: center;
    font-size: 12px; font-weight: 800;
}

/* Dashboard KPI Grid */
.kpi-grid {
    display: grid; grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 15px; margin: 0 0 18px 0;
}
.kpi-card {
    position: relative; overflow: hidden; border-radius: 17px;
    padding: 17px 18px 20px 18px; display: flex; align-items: center; gap: 14px;
    min-height: 108px; transition: transform 0.16s ease, box-shadow 0.16s ease;
}
.kpi-card:hover { transform: translateY(-2px); }
.kpi-icon-box {
    position: relative; z-index: 2; flex: 0 0 50px; width: 50px; height: 50px;
    border-radius: 14px; display: flex; align-items: center; justify-content: center; font-size: 23px;
}
.kpi-body { position: relative; z-index: 2; flex: 1; min-width: 0; }
.kpi-top-row { display: flex; align-items: flex-start; justify-content: space-between; gap: 8px; }
.kpi-val { font-size: 26px; font-weight: 800; letter-spacing: -0.55px; line-height: 1.1; }
.kpi-delta { font-size: 11.5px; font-weight: 700; white-space: nowrap; }
.kpi-label { font-size: 12.5px; font-weight: 600; margin-top: 4px; }
.kpi-wave-svg { position: absolute; left: 0; right: 0; bottom: 0; width: 100%; height: 42px; z-index: 1; pointer-events: none; }

/* Inner Hero Banner */
.inner-hero {
    position: relative; overflow: hidden; display: flex; align-items: center;
    justify-content: space-between; gap: 16px;
    padding: 16px 20px 18px 20px; margin: 0 0 16px 0; border-radius: 16px;
}
.inner-hero-left { position: relative; z-index: 2; display: flex; align-items: center; gap: 14px; min-width: 0; }
.inner-hero-icon {
    flex: 0 0 48px; width: 48px; height: 48px; border-radius: 13px;
    display: flex; align-items: center; justify-content: center; font-size: 23px;
}
.inner-hero-body { min-width: 0; }
.inner-hero-eyebrow {
    display: inline-block; font-size: 10px; font-weight: 800; letter-spacing: 0.9px;
    text-transform: uppercase; padding: 2px 8px; border-radius: 999px; margin-bottom: 4px;
}
.inner-hero-title { margin: 0; font-size: 20px; font-weight: 800; letter-spacing: -0.3px; line-height: 1.22; }
.inner-hero-sub { margin: 3px 0 0 0; font-size: 12.8px; line-height: 1.46; max-width: 920px; }
.inner-hero-badge {
    position: relative; z-index: 2; flex-shrink: 0; display: inline-flex; align-items: center; gap: 6px;
    padding: 5px 12px; border-radius: 999px; font-size: 11.5px; font-weight: 700; white-space: nowrap;
}
.inner-hero-wave { position: absolute; left: 0; right: 0; bottom: 0; width: 100%; height: 38px; z-index: 1; pointer-events: none; }

/* Activity rows & Bottom strip */
.section-card-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-bottom: 12px; }
.section-card-title-row { display: flex; align-items: center; gap: 10px; }
.section-card-icon { width: 34px; height: 34px; border-radius: 10px; display: inline-flex; align-items: center; justify-content: center; font-size: 17px; }
.section-card-title { font-size: 17px; font-weight: 800; line-height: 1.2; }
.section-card-sub { font-size: 12px; margin-top: 1px; }
.rocket-stage { border-radius: 16px; padding: 10px; min-height: 210px; display: flex; align-items: center; justify-content: center; }
.activity-list { display: flex; flex-direction: column; gap: 8px; margin-top: 6px; }
.activity-row { display: flex; align-items: center; gap: 10px; padding: 9px 11px; border-radius: 11px; }
.act-ico { flex: 0 0 30px; width: 30px; height: 30px; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 13px; color: #fff; }
.act-ico.green { background: linear-gradient(135deg, #10b981, #059669); }
.act-ico.blue { background: linear-gradient(135deg, #0ea5e9, #2563eb); }
.act-ico.purple { background: linear-gradient(135deg, #a855f7, #7c3aed); }
.act-ico.amber { background: linear-gradient(135deg, #f59e0b, #ea580c); }
.act-text { flex: 1; min-width: 0; font-size: 12.5px; font-weight: 500; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.act-time { font-size: 11px; white-space: nowrap; }

.bottom-strip { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)) 1.5fr; gap: 12px; margin-top: 16px; }
.mini-status-card { display: flex; align-items: center; gap: 10px; padding: 12px 14px; border-radius: 14px; }
.mini-status-ico { font-size: 22px; flex-shrink: 0; }
.mini-status-label { font-size: 11px; font-weight: 600; }
.mini-status-val { font-size: 14.5px; font-weight: 800; display: flex; align-items: center; gap: 7px; margin-top: 2px; }
.badge-latest { display: inline-block; padding: 2px 7px; border-radius: 6px; background: #10b981; color: #022c22; font-size: 10px; font-weight: 800; }
.promo-strip-card { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 12px 16px; border-radius: 14px; }
.promo-strip-title { font-size: 13.5px; font-weight: 800; color: #ffffff; }
.promo-strip-sub { font-size: 11px; color: rgba(241,246,255,0.86); }
.promo-pill { padding: 5px 12px; border-radius: 9px; background: rgba(255,255,255,0.22); border: 1px solid rgba(255,255,255,0.35); color: #fff; font-size: 11.5px; font-weight: 700; white-space: nowrap; }
.sidebar-pro-card { margin: 10px 2px 6px 2px; padding: 12px; border-radius: 14px; text-align: center; }
.sidebar-pro-title { font-size: 13px; font-weight: 800; }
.sidebar-pro-sub { font-size: 11px; margin: 2px 0 8px 0; }
.sidebar-pro-pill { display: inline-flex; align-items: center; justify-content: center; width: 100%; padding: 6px 10px; border-radius: 9px; font-size: 11.5px; font-weight: 700; }

/* Streamlit-safe Quick Tools sibling marker */
.qt-marker { display: none; height: 0; margin: 0; padding: 0; }
[data-testid="stElementContainer"]:has(.qt-marker),
.element-container:has(.qt-marker) { margin: 0 !important; padding: 0 !important; height: 0 !important; min-height: 0 !important; }

@media (max-width: 1150px) {
    .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .bottom-strip { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 680px) {
    .kpi-grid { grid-template-columns: 1fr; }
    .bottom-strip { grid-template-columns: 1fr; }
    .cosmic-topbar, .inner-hero { flex-direction: column; align-items: flex-start; }
}
</style>
"""

_LIGHT_CSS = """
<style>
/* ====== CLEAN SAAS LIGHT THEME (Matches 6 Inner-Page Designs) ====== */
html, body, .stApp, .stAppViewContainer, [data-testid="stAppViewContainer"],
[data-testid="stMain"], [data-testid="stMainBlockContainer"] {
    background: #f5f7fb !important;
    color: #0f172a !important;
}
.main, .main p, .main li, .main label, .main h1, .main h2, .main h3, .main h4,
.main [data-testid="stMarkdownContainer"], .main [data-testid="stWidgetLabel"] { color: #0f172a !important; }
.main [data-testid="stCaptionContainer"], .main [data-testid="stCaptionContainer"] p { color: #64748b !important; }

/* Crisp white sidebar */
section[data-testid="stSidebar"] {
    background: #ffffff !important;
    border-right: 1px solid #e2e8f0 !important;
    box-shadow: 2px 0 18px rgba(15, 23, 42, 0.04) !important;
}
section[data-testid="stSidebar"] > div { background: #ffffff !important; }
.brand-box { --sidebar-divider: #e2e8f0; }
.brand-rocket-emblem { background: #eef2ff; border: 1px solid #c7d2fe; color: #4f46e5; }
.brand-title-line, .brand-sub-line { color: #0f172a !important; }
.ver-badge { background: #eef2ff !important; color: #4f46e5 !important; border: 1px solid #c7d2fe !important; }
.sidebar-section-label { color: #64748b !important; border-top: 1px solid #e2e8f0; }
section[data-testid="stSidebar"] div.stButton > button[kind="secondary"] {
    background: transparent !important; color: #334155 !important; -webkit-text-fill-color: #334155 !important;
    border: 1px solid transparent !important;
}
section[data-testid="stSidebar"] div.stButton > button[kind="secondary"]:hover {
    background: #f1f5f9 !important; color: #312e81 !important; -webkit-text-fill-color: #312e81 !important;
    border-color: #e0e7ff !important; transform: translateX(1px);
}
section[data-testid="stSidebar"] div.stButton > button[kind="primary"] {
    background: linear-gradient(90deg, #eef2ff, #f5f3ff) !important;
    color: #4338ca !important; -webkit-text-fill-color: #4338ca !important;
    border: 1px solid #c7d2fe !important; box-shadow: inset 3px 0 #4f46e5 !important;
    font-weight: 700 !important;
}
section[data-testid="stSidebar"] [data-testid="stExpander"] {
    background: #f8fafc !important; border: 1px solid #e2e8f0 !important; border-radius: 12px !important;
}
section[data-testid="stSidebar"] [data-testid="stExpander"] summary { color: #0f172a !important; font-weight: 700 !important; }
.sidebar-pro-card { background: linear-gradient(135deg, #eef2ff, #f5f3ff); border: 1px solid #c7d2fe; }
.sidebar-pro-title { color: #1e1b4b; }
.sidebar-pro-sub { color: #475569; }
.sidebar-pro-pill { background: #4f46e5; color: #ffffff; }

/* Top Bar */
.cosmic-topbar {
    background: #ffffff; border: 1px solid #e2e8f0;
    box-shadow: 0 2px 12px rgba(15, 23, 42, 0.04);
}
.cosmic-greeting { color: #0f172a; }
.cosmic-sub { color: #64748b; }
.online-badge { background: #ecfdf5; border: 1px solid #a7f3d0; color: #047857; }
.online-dot { background: #10b981; }
.status-active { background: #ecfdf5 !important; color: #047857 !important; border: 1px solid #a7f3d0 !important; }
.status-ready { background: #eef2ff !important; color: #4338ca !important; border: 1px solid #c7d2fe !important; }
.status-idle { background: #f1f5f9 !important; color: #475569 !important; border: 1px solid #cbd5e1 !important; }
.avatar-badge { background: #e2e8f0; color: #334155; border: 1px solid #cbd5e1; }

/* Pastel SaaS Stat Cards */
.ui-stat-card { border: 1px solid #e2e8f0; box-shadow: 0 4px 16px rgba(15, 23, 42, 0.05); }
.ui-stat-label { color: #64748b; }
.ui-stat-value { color: #0f172a; }
.ui-stat-note { background: rgba(255,255,255,0.82); color: #334155; border: 1px solid rgba(15,23,42,0.08); }

/* Dashboard KPI cards (Light pastel variant) */
.kpi-card { background: #ffffff; border: 1px solid #e2e8f0; box-shadow: 0 6px 20px rgba(15, 23, 42, 0.05); }
.kpi-blue { border-top: 3px solid #2563eb; background: linear-gradient(155deg, #ffffff 50%, #eff6ff 100%); }
.kpi-green { border-top: 3px solid #059669; background: linear-gradient(155deg, #ffffff 50%, #ecfdf5 100%); }
.kpi-purple { border-top: 3px solid #7c3aed; background: linear-gradient(155deg, #ffffff 50%, #f5f3ff 100%); }
.kpi-amber { border-top: 3px solid #d97706; background: linear-gradient(155deg, #ffffff 50%, #fffbeb 100%); }
.kpi-blue .kpi-icon-box { background: #dbeafe; color: #1d4ed8; }
.kpi-green .kpi-icon-box { background: #d1fae5; color: #047857; }
.kpi-purple .kpi-icon-box { background: #ede9fe; color: #6d28d9; }
.kpi-amber .kpi-icon-box { background: #fef3c7; color: #b45309; }
.kpi-val { color: #0f172a; }
.kpi-label { color: #64748b; }
.kpi-delta { color: #059669; background: #ecfdf5; padding: 2px 8px; border-radius: 999px; border: 1px solid #a7f3d0; }
.kpi-wave-svg { opacity: 0.45; }

/* Inner Hero Banner (Clean White + Colored Border Accent) */
.inner-hero { background: #ffffff; border: 1px solid #e2e8f0; box-shadow: 0 4px 16px rgba(15, 23, 42, 0.045); }
.inner-hero.tone-blue   { border-left: 4px solid #2563eb; background: linear-gradient(110deg, #eff6ff 0%, #ffffff 48%); }
.inner-hero.tone-green  { border-left: 4px solid #059669; background: linear-gradient(110deg, #ecfdf5 0%, #ffffff 48%); }
.inner-hero.tone-purple { border-left: 4px solid #7c3aed; background: linear-gradient(110deg, #f5f3ff 0%, #ffffff 48%); }
.inner-hero.tone-amber  { border-left: 4px solid #d97706; background: linear-gradient(110deg, #fffbeb 0%, #ffffff 48%); }
.inner-hero.tone-teal   { border-left: 4px solid #0891b2; background: linear-gradient(110deg, #ecfeff 0%, #ffffff 48%); }
.inner-hero.tone-indigo { border-left: 4px solid #4f46e5; background: linear-gradient(110deg, #eef2ff 0%, #ffffff 48%); }
.inner-hero.tone-red    { border-left: 4px solid #e11d48; background: linear-gradient(110deg, #fff1f2 0%, #ffffff 48%); }
.tone-blue .inner-hero-icon   { background: #dbeafe; color: #1d4ed8; }
.tone-green .inner-hero-icon  { background: #d1fae5; color: #047857; }
.tone-purple .inner-hero-icon { background: #ede9fe; color: #6d28d9; }
.tone-amber .inner-hero-icon  { background: #fef3c7; color: #b45309; }
.tone-teal .inner-hero-icon   { background: #cffafe; color: #0e7490; }
.tone-indigo .inner-hero-icon { background: #e0e7ff; color: #4338ca; }
.tone-red .inner-hero-icon    { background: #ffe4e6; color: #be123c; }
.inner-hero-eyebrow { background: #eef2ff; color: #4338ca; border: 1px solid #c7d2fe; }
.inner-hero-title { color: #0f172a; }
.inner-hero-sub { color: #475569; }
.inner-hero-badge { background: #f8fafc; border: 1px solid #cbd5e1; color: #334155; }
.inner-hero-wave { opacity: 0.25; }

/* White Cards, Inputs, Tabs, Tables, Buttons */
.main [data-testid="stVerticalBlockBorderWrapper"] {
    background: #ffffff !important; border: 1px solid #e2e8f0 !important;
    border-radius: 15px !important; padding: 17px 19px !important;
    box-shadow: 0 4px 18px rgba(15, 23, 42, 0.045) !important;
}
.main [data-testid="stVerticalBlockBorderWrapper"] h3 {
    color: #0f172a !important; font-weight: 800 !important;
    padding-bottom: 8px !important; border-bottom: 1px solid #e2e8f0 !important;
}
.section-card-icon { background: #eef2ff; border: 1px solid #c7d2fe; }
.section-card-title { color: #0f172a; }
.section-card-sub { color: #64748b; }
.rocket-stage { background: linear-gradient(145deg, #eef2ff, #e0f2fe); border: 1px solid #c7d2fe; }
.activity-row { background: #f8fafc; border: 1px solid #e2e8f0; }
.act-text { color: #0f172a; }
.act-time { color: #64748b; }
.mini-status-card { background: #ffffff; border: 1px solid #e2e8f0; box-shadow: 0 3px 12px rgba(15,23,42,0.04); }
.mini-status-label { color: #64748b; }
.mini-status-val { color: #0f172a; }
.promo-strip-card { background: linear-gradient(95deg, #4f46e5, #7c3aed); }

/* Primary Indigo/Violet CTA + Emerald Download + Crisp Secondary */
.main div.stButton > button[kind="primary"],
.main [data-testid="stFormSubmitButton"] button {
    background: linear-gradient(95deg, #4f46e5 0%, #7c3aed 100%) !important;
    color: #ffffff !important; -webkit-text-fill-color: #ffffff !important;
    border: none !important; border-radius: 10px !important; min-height: 41px !important;
    font-weight: 700 !important; box-shadow: 0 4px 14px rgba(79, 70, 229, 0.28) !important;
}
.main div.stButton > button[kind="secondary"] {
    background: #ffffff !important; border: 1px solid #cbd5e1 !important;
    color: #1e293b !important; -webkit-text-fill-color: #1e293b !important;
    border-radius: 10px !important; font-weight: 650 !important; min-height: 39px !important;
}
.main div.stButton > button[kind="secondary"]:hover {
    background: #f8fafc !important; border-color: #4f46e5 !important; color: #4f46e5 !important;
}
.main div.stDownloadButton > button {
    background: linear-gradient(95deg, #059669, #10b981) !important;
    color: #ffffff !important; -webkit-text-fill-color: #ffffff !important;
    border: none !important; border-radius: 10px !important; font-weight: 700 !important;
    box-shadow: 0 4px 12px rgba(16, 185, 129, 0.25) !important;
}

/* Pastel Quick Tool Tiles (Light mode) */
[data-testid="stElementContainer"]:has(.qt-blue) + [data-testid="stElementContainer"] button,
.element-container:has(.qt-blue) + .element-container button {
    background: linear-gradient(145deg, #eff6ff, #dbeafe) !important; border: 1px solid #93c5fd !important;
    color: #1e40af !important; -webkit-text-fill-color: #1e40af !important; min-height: 74px !important; font-weight: 700 !important;
}
[data-testid="stElementContainer"]:has(.qt-green) + [data-testid="stElementContainer"] button,
.element-container:has(.qt-green) + .element-container button {
    background: linear-gradient(145deg, #ecfdf5, #d1fae5) !important; border: 1px solid #6ee7b7 !important;
    color: #065f46 !important; -webkit-text-fill-color: #065f46 !important; min-height: 74px !important; font-weight: 700 !important;
}
[data-testid="stElementContainer"]:has(.qt-purple) + [data-testid="stElementContainer"] button,
.element-container:has(.qt-purple) + .element-container button {
    background: linear-gradient(145deg, #f5f3ff, #ede9fe) !important; border: 1px solid #c4b5fd !important;
    color: #5b21b6 !important; -webkit-text-fill-color: #5b21b6 !important; min-height: 74px !important; font-weight: 700 !important;
}
[data-testid="stElementContainer"]:has(.qt-amber) + [data-testid="stElementContainer"] button,
.element-container:has(.qt-amber) + .element-container button {
    background: linear-gradient(145deg, #fffbeb, #fef3c7) !important; border: 1px solid #fcd34d !important;
    color: #92400e !important; -webkit-text-fill-color: #92400e !important; min-height: 74px !important; font-weight: 700 !important;
}
[data-testid="stElementContainer"]:has(.qt-teal) + [data-testid="stElementContainer"] button,
.element-container:has(.qt-teal) + .element-container button {
    background: linear-gradient(145deg, #ecfeff, #cffafe) !important; border: 1px solid #67e8f9 !important;
    color: #155e75 !important; -webkit-text-fill-color: #155e75 !important; min-height: 74px !important; font-weight: 700 !important;
}
[data-testid="stElementContainer"]:has(.qt-indigo) + [data-testid="stElementContainer"] button,
.element-container:has(.qt-indigo) + .element-container button {
    background: linear-gradient(145deg, #eef2ff, #e0e7ff) !important; border: 1px solid #a5b4fc !important;
    color: #3730a3 !important; -webkit-text-fill-color: #3730a3 !important; min-height: 74px !important; font-weight: 700 !important;
}

/* Inputs, Tabs, Metrics, Tables, File Uploader */
div[data-baseweb="input"] > div, div[data-baseweb="textarea"] > div,
div[data-baseweb="select"] > div, [data-testid="stNumberInput"] button {
    background: #ffffff !important; border: 1px solid #cbd5e1 !important;
    color: #0f172a !important; border-radius: 10px !important; min-height: 40px !important;
}
div[data-baseweb="input"] > div:focus-within, div[data-baseweb="textarea"] > div:focus-within,
div[data-baseweb="select"] > div:focus-within {
    border-color: #4f46e5 !important; box-shadow: 0 0 0 3px rgba(79, 70, 229, 0.14) !important;
}
div[data-baseweb="input"] input, div[data-baseweb="textarea"] textarea,
.main input, .main textarea { color: #0f172a !important; -webkit-text-fill-color: #0f172a !important; }
.main [data-testid="stForm"] { background: transparent !important; border: none !important; padding: 0 !important; box-shadow: none !important; }
.main [data-testid="stMetric"] {
    background: #ffffff !important; border: 1px solid #e2e8f0 !important;
    border-top: 3px solid #4f46e5 !important; border-radius: 14px !important;
    padding: 13px 16px !important; box-shadow: 0 4px 14px rgba(15,23,42,0.04) !important;
}
.main [data-testid="stMetric"]:nth-of-type(4n+2) { border-top-color: #0891b2 !important; }
.main [data-testid="stMetric"]:nth-of-type(4n+3) { border-top-color: #d97706 !important; }
.main [data-testid="stMetric"]:nth-of-type(4n+4) { border-top-color: #059669 !important; }
.main [data-testid="stTabs"] [role="tablist"] {
    background: #f1f5f9 !important; border: 1px solid #e2e8f0 !important;
    border-radius: 11px !important; padding: 4px !important; gap: 4px !important;
}
.main [data-testid="stTabs"] button[role="tab"] { color: #475569 !important; border-radius: 8px !important; font-weight: 650 !important; }
.main [data-testid="stTabs"] button[role="tab"][aria-selected="true"] {
    background: #ffffff !important; color: #4f46e5 !important; box-shadow: 0 2px 6px rgba(15,23,42,0.08) !important;
}
.main [data-testid="stTabs"] [data-baseweb="tab-highlight"] { background: #4f46e5 !important; }
.main [data-testid="stDataFrame"], .main [data-testid="stDataEditor"] {
    background: #ffffff !important; border: 1px solid #e2e8f0 !important;
    border-radius: 13px !important; overflow: hidden !important; box-shadow: 0 4px 16px rgba(15,23,42,0.04) !important;
}
.main [data-testid="stFileUploader"] section {
    background: #f8fafc !important; border: 1.5px dashed #cbd5e1 !important; border-radius: 13px !important; padding: 16px !important;
}
.main [data-testid="stExpander"] { background: #ffffff !important; border: 1px solid #e2e8f0 !important; border-radius: 12px !important; }
.main [data-testid="stProgress"] [role="progressbar"] > div { background: linear-gradient(90deg, #4f46e5, #7c3aed) !important; }
.main [data-testid="stMultiSelect"] [data-baseweb="tag"] { background: #eef2ff !important; border: 1px solid #c7d2fe !important; }
.main [data-testid="stMultiSelect"] [data-baseweb="tag"] span { color: #4338ca !important; }
.main [data-testid="stAlert"] { background: #f8fafc !important; border: 1px solid #e2e8f0 !important; border-radius: 12px !important; }
.main hr, .main [data-testid="stDivider"] { border-color: #e2e8f0 !important; }

.ui-chip.green { background: #ecfdf5; color: #047857; border: 1px solid #a7f3d0; }
.ui-chip.amber { background: #fffbeb; color: #b45309; border: 1px solid #fde68a; }
.ui-chip.red { background: #fff1f2; color: #be123c; border: 1px solid #fecdd3; }
.ui-chip.blue { background: #eff6ff; color: #1d4ed8; border: 1px solid #bfdbfe; }
</style>
"""

_DARK_CSS = """
<style>
/* ====== COSMIC MIDNIGHT NEON DARK THEME (Matches Dashboard Screenshot) ====== */
html, body, .stApp, .stAppViewContainer, [data-testid="stAppViewContainer"],
[data-testid="stMain"], [data-testid="stMainBlockContainer"] {
    background:
        radial-gradient(circle at 18% 6%, rgba(37, 99, 235, 0.16) 0%, transparent 42%),
        radial-gradient(circle at 86% 14%, rgba(124, 58, 237, 0.14) 0%, transparent 40%),
        linear-gradient(160deg, #040915 0%, #060e20 48%, #040a16 100%) !important;
    color: #f1f6ff !important;
}
.main, .main p, .main li, .main label, .main h1, .main h2, .main h3, .main h4,
.main [data-testid="stMarkdownContainer"], .main [data-testid="stWidgetLabel"] { color: #f1f6ff !important; }
.main [data-testid="stCaptionContainer"], .main [data-testid="stCaptionContainer"] p { color: #90a7cc !important; }

section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #060d1f 0%, #071024 60%, #050b1a 100%) !important;
    border-right: 1px solid #16294a !important;
    box-shadow: 4px 0 28px rgba(0, 0, 0, 0.45) !important;
}
section[data-testid="stSidebar"] > div { background: transparent !important; }
.brand-box { --sidebar-divider: rgba(91,116,158,.28); }
.brand-rocket-emblem { background: linear-gradient(135deg, rgba(14,165,233,0.22), rgba(124,58,237,0.32)); border: 1px solid rgba(56,189,248,0.42); box-shadow: 0 0 22px rgba(37,99,235,0.40); }
.brand-title-line, .brand-sub-line { color: #ffffff !important; }
.ver-badge { background: linear-gradient(90deg, #0ea5e9, #2563eb) !important; color: #ffffff !important; }
.sidebar-section-label { color: #6b84ad !important; border-top: 1px solid rgba(30, 53, 95, 0.65); }
section[data-testid="stSidebar"] div.stButton > button[kind="secondary"] {
    background: rgba(148,163,184,.025) !important; color: #b7c8e6 !important;
    -webkit-text-fill-color: #b7c8e6 !important; border: 1px solid transparent !important;
}
section[data-testid="stSidebar"] div.stButton > button[kind="secondary"]:hover {
    background: rgba(99,102,241,.14) !important; color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important; border-color: rgba(129,140,248,.24) !important;
    transform: translateX(1px);
}
section[data-testid="stSidebar"] div.stButton > button[kind="primary"] {
    background: linear-gradient(90deg, rgba(79,70,229,.35), rgba(99,102,241,.18)) !important;
    border: 1px solid rgba(129,140,248,.38) !important; color: #f8faff !important;
    -webkit-text-fill-color: #f8faff !important;
    box-shadow: inset 3px 0 #818cf8, 0 3px 12px rgba(49,46,129,.2) !important;
}
section[data-testid="stSidebar"] [data-testid="stExpander"] { background: rgba(12, 24, 48, 0.92) !important; border: 1px solid #1e355f !important; border-radius: 13px !important; }
section[data-testid="stSidebar"] [data-testid="stExpander"] summary { color: #e2eeff !important; font-weight: 700 !important; }
.sidebar-pro-card { background: linear-gradient(155deg, rgba(37,99,235,0.24), rgba(124,58,237,0.24)); border: 1px solid rgba(99,102,241,0.45); }
.sidebar-pro-title { color: #ffffff; }
.sidebar-pro-sub { color: #b8c9e8; }
.sidebar-pro-pill { background: linear-gradient(90deg, #6366f1, #a855f7); color: #ffffff; }

.cosmic-topbar { background: rgba(9,19,39,0.82); border: 1px solid rgba(40,74,130,0.52); box-shadow: 0 8px 26px rgba(0,0,0,0.32); }
.cosmic-greeting { color: #ffffff; }
.cosmic-sub { color: #90a7cc; }
.online-badge { background: rgba(16,185,129,0.14); border: 1px solid rgba(16,185,129,0.45); color: #6ee7b7; }
.online-dot { background: #10b981; box-shadow: 0 0 10px #10b981; }
.status-active { background: rgba(16,185,129,.15) !important; color: #6ee7b7 !important; border: 1px solid rgba(16,185,129,.45) !important; }
.status-ready { background: rgba(56,189,248,.15) !important; color: #7dd3fc !important; border: 1px solid rgba(56,189,248,.45) !important; }
.status-idle { background: rgba(148,163,184,.14) !important; color: #cbd5e1 !important; border: 1px solid rgba(148,163,184,.30) !important; }
.avatar-badge { background: linear-gradient(135deg, #6366f1, #a855f7); color: #fff; border: 1.5px solid rgba(196,181,253,0.55); }

.ui-stat-card { border: 1px solid rgba(56,189,248,0.28); box-shadow: 0 10px 26px rgba(0,0,0,0.32); color: #f1f6ff; }
.ui-stat-label { color: #b6c8e4; }
.ui-stat-value { color: #ffffff; }
.ui-stat-note { background: rgba(255,255,255,0.12); color: #e2e8f0; border: 1px solid rgba(255,255,255,0.16); }

.kpi-card { border: 1px solid rgba(255,255,255,0.18); }
.kpi-blue { background: linear-gradient(135deg, #0b2b6b, #0d45b5 48%, #071e4b); border-color: rgba(56,189,248,0.55); box-shadow: 0 12px 30px rgba(14,116,255,0.28); }
.kpi-green { background: linear-gradient(135deg, #063d34, #047857 48%, #052620); border-color: rgba(52,211,153,0.55); box-shadow: 0 12px 30px rgba(16,185,129,0.24); }
.kpi-purple { background: linear-gradient(135deg, #2d1463, #6d28d9 48%, #1e0f42); border-color: rgba(192,132,252,0.55); box-shadow: 0 12px 30px rgba(139,92,246,0.28); }
.kpi-amber { background: linear-gradient(135deg, #4b2b08, #b45309 50%, #2e1905); border-color: rgba(251,191,36,0.55); box-shadow: 0 12px 30px rgba(245,158,11,0.25); }
.kpi-blue .kpi-icon-box { background: linear-gradient(135deg, #0ea5e9, #2563eb); color: #fff; }
.kpi-green .kpi-icon-box { background: linear-gradient(135deg, #10b981, #059669); color: #fff; }
.kpi-purple .kpi-icon-box { background: linear-gradient(135deg, #a855f7, #7c3aed); color: #fff; }
.kpi-amber .kpi-icon-box { background: linear-gradient(135deg, #f59e0b, #ea580c); color: #fff; }
.kpi-val { color: #ffffff; }
.kpi-label { color: rgba(241,246,255,0.88); }
.kpi-delta { color: #6ee7b7; }
.kpi-amber .kpi-delta { color: #fde68a; }
.kpi-wave-svg { opacity: 0.72; }

.inner-hero { border: 1px solid rgba(56,189,248,0.42); box-shadow: 0 14px 34px rgba(0,0,0,0.36); }
.inner-hero.tone-blue   { background: linear-gradient(125deg, #0b2b6b, #0d3c99 45%, #07193d); border-color: rgba(56,189,248,0.56); }
.inner-hero.tone-green  { background: linear-gradient(125deg, #063d34, #046c4e 45%, #05221c); border-color: rgba(52,211,153,0.56); }
.inner-hero.tone-purple { background: linear-gradient(125deg, #2d1463, #6025c4 45%, #190c38); border-color: rgba(192,132,252,0.56); }
.inner-hero.tone-amber  { background: linear-gradient(125deg, #4b2b08, #9f4809 46%, #291604); border-color: rgba(251,191,36,0.56); }
.inner-hero.tone-teal   { background: linear-gradient(125deg, #083344, #0e7490 46%, #05202b); border-color: rgba(34,211,238,0.56); }
.inner-hero.tone-indigo { background: linear-gradient(125deg, #1e1b4b, #4338ca 46%, #131135); border-color: rgba(129,140,248,0.56); }
.inner-hero.tone-red    { background: linear-gradient(125deg, #450a0a, #991b1b 46%, #260707); border-color: rgba(248,113,113,0.56); }
.tone-blue .inner-hero-icon   { background: linear-gradient(135deg, #0ea5e9, #2563eb); color: #fff; }
.tone-green .inner-hero-icon  { background: linear-gradient(135deg, #10b981, #059669); color: #fff; }
.tone-purple .inner-hero-icon { background: linear-gradient(135deg, #a855f7, #7c3aed); color: #fff; }
.tone-amber .inner-hero-icon  { background: linear-gradient(135deg, #f59e0b, #ea580c); color: #fff; }
.tone-teal .inner-hero-icon   { background: linear-gradient(135deg, #06b6d4, #0284c7); color: #fff; }
.tone-indigo .inner-hero-icon { background: linear-gradient(135deg, #6366f1, #4f46e5); color: #fff; }
.tone-red .inner-hero-icon    { background: linear-gradient(135deg, #ef4444, #dc2626); color: #fff; }
.inner-hero-eyebrow { background: rgba(255,255,255,0.14); border: 1px solid rgba(255,255,255,0.22); color: #f8fafc; }
.inner-hero-title { color: #ffffff; }
.inner-hero-sub { color: rgba(241,246,255,0.85); }
.inner-hero-badge { background: rgba(4,11,24,0.45); border: 1px solid rgba(255,255,255,0.26); color: #ffffff; }
.inner-hero-wave { opacity: 0.65; }

.main [data-testid="stVerticalBlockBorderWrapper"] {
    background: linear-gradient(155deg, rgba(11,23,48,0.94), rgba(7,16,35,0.96)) !important;
    border: 1px solid rgba(46,86,152,0.55) !important; border-radius: 17px !important;
    padding: 18px 20px !important; box-shadow: 0 12px 32px rgba(0,0,0,0.36) !important;
}
.main [data-testid="stVerticalBlockBorderWrapper"] h3 { color: #fff !important; border-bottom: 1px solid rgba(46,86,152,0.45) !important; padding-bottom: 8px !important; }
.section-card-icon { background: rgba(37,99,235,0.22); border: 1px solid rgba(56,189,248,0.38); }
.section-card-title { color: #ffffff; }
.section-card-sub { color: #8ea6cb; }
.rocket-stage { background: radial-gradient(circle at 50% 42%, rgba(56,189,248,0.38), rgba(37,99,235,0.22) 48%, rgba(7,16,36,0.90)); border: 1px solid rgba(56,189,248,0.35); }
.activity-row { background: rgba(15,31,61,0.72); border: 1px solid rgba(40,74,130,0.42); }
.act-text { color: #e8f1ff; }
.act-time { color: #8ea6cb; }
.mini-status-card { background: rgba(11,22,46,0.90); border: 1px solid rgba(46,86,152,0.48); }
.mini-status-label { color: #8ea6cb; }
.mini-status-val { color: #ffffff; }
.promo-strip-card { background: linear-gradient(95deg, #6d28d9, #7c3aed 48%, #2563eb); border: 1px solid rgba(196,181,253,0.48); }

.main div.stButton > button[kind="primary"],
.main [data-testid="stFormSubmitButton"] button {
    background: linear-gradient(90deg, #9333ea 0%, #3b82f6 52%, #06b6d4 100%) !important;
    color: #fff !important; -webkit-text-fill-color: #fff !important; border: 1px solid rgba(125,211,252,0.42) !important;
    border-radius: 11px !important; min-height: 42px !important; font-weight: 750 !important;
    box-shadow: 0 8px 24px rgba(59,130,246,0.34) !important;
}
.main div.stButton > button[kind="secondary"] {
    background: rgba(16,31,61,0.92) !important; border: 1px solid #254173 !important;
    color: #e6f0ff !important; -webkit-text-fill-color: #e6f0ff !important; border-radius: 11px !important;
}
.main div.stDownloadButton > button {
    background: rgba(16,185,129,0.18) !important; color: #6ee7b7 !important; -webkit-text-fill-color: #6ee7b7 !important;
    border: 1px solid rgba(52,211,153,0.45) !important; border-radius: 10px !important;
}

[data-testid="stElementContainer"]:has(.qt-blue) + [data-testid="stElementContainer"] button,
.element-container:has(.qt-blue) + .element-container button { background: linear-gradient(145deg, rgba(14,116,255,0.44), rgba(11,36,84,0.92)) !important; border: 1px solid rgba(56,189,248,0.56) !important; color: #fff !important; -webkit-text-fill-color: #fff !important; min-height: 76px !important; }
[data-testid="stElementContainer"]:has(.qt-green) + [data-testid="stElementContainer"] button,
.element-container:has(.qt-green) + .element-container button { background: linear-gradient(145deg, rgba(16,185,129,0.42), rgba(6,48,38,0.92)) !important; border: 1px solid rgba(52,211,153,0.56) !important; color: #fff !important; -webkit-text-fill-color: #fff !important; min-height: 76px !important; }
[data-testid="stElementContainer"]:has(.qt-purple) + [data-testid="stElementContainer"] button,
.element-container:has(.qt-purple) + .element-container button { background: linear-gradient(145deg, rgba(147,51,234,0.46), rgba(38,17,74,0.92)) !important; border: 1px solid rgba(192,132,252,0.56) !important; color: #fff !important; -webkit-text-fill-color: #fff !important; min-height: 76px !important; }
[data-testid="stElementContainer"]:has(.qt-amber) + [data-testid="stElementContainer"] button,
.element-container:has(.qt-amber) + .element-container button { background: linear-gradient(145deg, rgba(234,88,12,0.44), rgba(60,29,9,0.92)) !important; border: 1px solid rgba(251,191,36,0.56) !important; color: #fff !important; -webkit-text-fill-color: #fff !important; min-height: 76px !important; }
[data-testid="stElementContainer"]:has(.qt-teal) + [data-testid="stElementContainer"] button,
.element-container:has(.qt-teal) + .element-container button { background: linear-gradient(145deg, rgba(6,182,212,0.42), rgba(8,47,68,0.92)) !important; border: 1px solid rgba(34,211,238,0.56) !important; color: #fff !important; -webkit-text-fill-color: #fff !important; min-height: 76px !important; }
[data-testid="stElementContainer"]:has(.qt-indigo) + [data-testid="stElementContainer"] button,
.element-container:has(.qt-indigo) + .element-container button { background: linear-gradient(145deg, rgba(79,70,229,0.46), rgba(24,26,68,0.92)) !important; border: 1px solid rgba(129,140,248,0.56) !important; color: #fff !important; -webkit-text-fill-color: #fff !important; min-height: 76px !important; }

div[data-baseweb="input"] > div, div[data-baseweb="textarea"] > div, div[data-baseweb="select"] > div { background: #08142b !important; border: 1px solid #233f70 !important; color: #f1f6ff !important; border-radius: 10px !important; }
div[data-baseweb="input"] input, div[data-baseweb="textarea"] textarea, .main input, .main textarea { color: #f1f6ff !important; -webkit-text-fill-color: #f1f6ff !important; }
.main [data-testid="stForm"] { background: transparent !important; border: none !important; padding: 0 !important; box-shadow: none !important; }
.main [data-testid="stMetric"] { background: linear-gradient(145deg, rgba(16,38,78,0.92), rgba(9,20,42,0.96)) !important; border: 1px solid rgba(56,189,248,0.30) !important; border-top: 3px solid #2997ff !important; border-radius: 14px !important; padding: 13px 16px !important; }
.main [data-testid="stMetric"]:nth-of-type(4n+2) { border-top-color: #10b981 !important; }
.main [data-testid="stMetric"]:nth-of-type(4n+3) { border-top-color: #a855f7 !important; }
.main [data-testid="stMetric"]:nth-of-type(4n+4) { border-top-color: #f59e0b !important; }
.main [data-testid="stTabs"] [role="tablist"] { background: rgba(8,18,38,0.92) !important; border: 1px solid #1e355f !important; border-radius: 11px !important; padding: 4px !important; }
.main [data-testid="stTabs"] button[role="tab"] { color: #90a7cc !important; border-radius: 8px !important; }
.main [data-testid="stTabs"] button[role="tab"][aria-selected="true"] { background: linear-gradient(90deg, rgba(14,165,233,0.28), rgba(37,99,235,0.34)) !important; color: #ffffff !important; }
.main [data-testid="stTabs"] [data-baseweb="tab-highlight"] { background: #38bdf8 !important; }
.main [data-testid="stDataFrame"], .main [data-testid="stDataEditor"] { background: #0b1830 !important; border: 1px solid #1e355f !important; border-radius: 13px !important; overflow: hidden !important; }
.main [data-testid="stFileUploader"] section { background: rgba(8,20,44,0.82) !important; border: 1px dashed rgba(56,189,248,0.45) !important; border-radius: 13px !important; }
.main [data-testid="stExpander"] { background: rgba(11,23,47,0.92) !important; border: 1px solid #1e355f !important; border-radius: 12px !important; }
.main [data-testid="stProgress"] [role="progressbar"] > div { background: linear-gradient(90deg, #9333ea, #2563eb, #06b6d4) !important; }
.main [data-testid="stMultiSelect"] [data-baseweb="tag"] { background: rgba(37,99,235,0.25) !important; border: 1px solid rgba(56,189,248,0.42) !important; }
.main [data-testid="stAlert"] { background: rgba(14,31,64,0.92) !important; border: 1px solid rgba(56,189,248,0.36) !important; border-radius: 12px !important; }
.main hr, .main [data-testid="stDivider"] { border-color: rgba(30,53,95,0.80) !important; }

.ui-chip.green { background: rgba(16,185,129,.16); color: #6ee7b7; border: 1px solid rgba(16,185,129,.42); }
.ui-chip.amber { background: rgba(245,158,11,.16); color: #fcd34d; border: 1px solid rgba(245,158,11,.42); }
.ui-chip.red { background: rgba(239,68,68,.16); color: #fca5a5; border: 1px solid rgba(239,68,68,.42); }
.ui-chip.blue { background: rgba(59,130,246,.16); color: #93c5fd; border: 1px solid rgba(59,130,246,.42); }
</style>
"""


def inject_css() -> None:
    st.markdown(_SHARED_WIDGET_CSS, unsafe_allow_html=True)


def stat_cards(items) -> None:
    """items: list of (label, value, color, note). Renders pastel sparkline cards in Light and neon cards in Dark."""
    is_dark = st.session_state.get("theme_mode", "Light") == "Dark"
    palette = _CARD_COLORS_DARK if is_dark else _CARD_COLORS_LIGHT
    cards = []
    for label, value, color, *rest in items:
        note = rest[0] if rest else ""
        border, bg, spark = palette.get(color, palette["indigo"])
        spark_d = _SPARK_PATHS.get(color, _SPARK_PATHS["indigo"])
        note_html = f'<div class="ui-stat-note">{escape(str(note))}</div>' if note else ""
        border_style = f"border-top:3px solid {border};border-left:1px solid {border}44;background:{bg};" if not is_dark else f"border-left:4px solid {border};background:{bg};"
        cards.append(
            f'<div class="ui-stat-card" style="{border_style}">'
            f'<div class="ui-stat-label">{escape(str(label))}</div>'
            f'<div class="ui-stat-value">{escape(str(value))}</div>'
            f'{note_html}'
            f'<svg class="ui-stat-spark" viewBox="0 0 80 28" fill="none">'
            f'<path d="{spark_d}" stroke="{spark}" stroke-width="2.2" stroke-linecap="round"/></svg>'
            f'</div>'
        )
    st.markdown(f'<div class="ui-stat-grid">{"".join(cards)}</div>', unsafe_allow_html=True)


def status_chips(items) -> None:
    """items: list of (text, color) where color in green/amber/red/blue."""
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


def apply_modern_theme(mode: str = "Light") -> None:
    """Apply Clean SaaS Light (inner pages) or Cosmic Midnight Neon Dark (dashboard) CSS."""
    mode = "Dark" if mode == "Dark" else "Light"
    st.markdown(_SHARED_WIDGET_CSS + (_DARK_CSS if mode == "Dark" else _LIGHT_CSS), unsafe_allow_html=True)


def render_kpi_cards(cards) -> None:
    """Render 4 KPI cards matching the active theme."""
    wave_fills = {
        "blue": ("#38bdf8", "#0ea5e9"),
        "green": ("#34d399", "#10b981"),
        "purple": ("#a855f7", "#7c3aed"),
        "amber": ("#f59e0b", "#ea580c"),
    }
    html_parts = ['<div class="kpi-grid">']
    for idx, c in enumerate(cards):
        tone = c.get("tone", "blue")
        c1, c2 = wave_fills.get(tone, wave_fills["blue"])
        gid = f"kpiw_{tone}_{idx}"
        html_parts.append(
            f'<div class="kpi-card kpi-{escape(tone)}">'
            f'  <div class="kpi-icon-box">{escape(str(c.get("icon", "📊")))}</div>'
            f'  <div class="kpi-body">'
            f'    <div class="kpi-top-row">'
            f'      <div class="kpi-val">{escape(str(c.get("value", "0")))}</div>'
            f'      <div class="kpi-delta">{escape(str(c.get("delta", "")))}</div>'
            f'    </div>'
            f'    <div class="kpi-label">{escape(str(c.get("label", "")))}</div>'
            f'  </div>'
            f'  <svg class="kpi-wave-svg" viewBox="0 0 300 46" preserveAspectRatio="none">'
            f'    <defs><linearGradient id="{gid}" x1="0" y1="0" x2="0" y2="1">'
            f'      <stop offset="0%" stop-color="{c1}" stop-opacity="0.45"/>'
            f'      <stop offset="100%" stop-color="{c2}" stop-opacity="0.04"/>'
            f'    </linearGradient></defs>'
            f'    <path d="M0,34 C45,14 75,38 125,24 C170,10 215,36 260,16 C280,8 292,14 300,10 L300,46 L0,46 Z" fill="url(#{gid})"/>'
            f'    <path d="M0,34 C45,14 75,38 125,24 C170,10 215,36 260,16 C280,8 292,14 300,10" fill="none" stroke="{c1}" stroke-width="1.8" stroke-opacity="0.75"/>'
            f'  </svg>'
            f'</div>'
        )
    html_parts.append("</div>")
    st.markdown("".join(html_parts), unsafe_allow_html=True)


def render_hero_rocket_svg() -> None:
    """Render the glowing rocket illustration stage inside Start Crawling."""
    st.markdown(
        """
        <div class="rocket-stage">
          <svg viewBox="0 0 210 210" width="100%" style="max-width:195px;" xmlns="http://www.w3.org/2000/svg">
            <defs>
              <radialGradient id="rktGlow" cx="50%" cy="48%" r="48%">
                <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.52"/>
                <stop offset="65%" stop-color="#4f46e5" stop-opacity="0.16"/>
                <stop offset="100%" stop-color="#050b18" stop-opacity="0"/>
              </radialGradient>
              <linearGradient id="rktBody" x1="0" y1="0" x2="1" y2="1">
                <stop offset="0%" stop-color="#ffffff"/>
                <stop offset="100%" stop-color="#cbd5e1"/>
              </linearGradient>
              <linearGradient id="rktFlame" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stop-color="#fef08a"/>
                <stop offset="50%" stop-color="#f97316"/>
                <stop offset="100%" stop-color="#ef4444" stop-opacity="0"/>
              </linearGradient>
            </defs>
            <circle cx="105" cy="105" r="92" fill="url(#rktGlow)"/>
            <g transform="translate(105,104) rotate(36)">
              <path d="M-12,34 Q0,88 12,34 Z" fill="url(#rktFlame)"/>
              <path d="M-21,24 L-38,44 L-16,42 Z" fill="#2563eb"/>
              <path d="M21,24 L38,44 L16,42 Z" fill="#ef4444"/>
              <path d="M0,-64 C28,-38 30,10 20,38 L-20,38 C-30,10 -28,-38 0,-64 Z" fill="url(#rktBody)"/>
              <path d="M0,-64 C14,-50 20,-34 22,-20 L-22,-20 C-20,-34 -14,-50 0,-64 Z" fill="#ef4444"/>
              <circle cx="0" cy="-2" r="13" fill="#1e293b" stroke="#38bdf8" stroke-width="3.5"/>
              <circle cx="-3" cy="-5" r="4" fill="#7dd3fc" opacity="0.8"/>
              <rect x="-15" y="36" width="30" height="7" rx="3" fill="#475569"/>
            </g>
          </svg>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_analytics_svg(labels, s_primary, s_secondary, s_tertiary=None, legend=("Backlinks", "Domains", "Emails")) -> None:
    """Render a smooth multi-line SVG curve chart using real history/database values."""
    is_dark = st.session_state.get("theme_mode", "Light") == "Dark"
    axis_color = "#8ea6cb" if is_dark else "#64748b"
    dot_fill = "#071124" if is_dark else "#ffffff"
    legend_color = "#cbd5e1" if is_dark else "#334155"

    width, height, pad_l, pad_r, pad_t, pad_b = 640, 215, 42, 18, 18, 30
    plot_w, plot_h = width - pad_l - pad_r, height - pad_t - pad_b
    series_list = [(s_primary, "#2563eb", "#0284c7", legend[0]), (s_secondary, "#10b981", "#059669", legend[1])]
    if s_tertiary is not None:
        series_list.append((s_tertiary, "#8b5cf6", "#7c3aed", legend[2]))
    all_vals = [float(v) for s, _, _, _ in series_list for v in s] or [0.0]
    nice_max = max(max(all_vals), 1.0) * 1.18

    def _xy(series):
        n = max(len(series), 1)
        return [
            (
                round(pad_l + (plot_w * i / max(n - 1, 1)) if n > 1 else pad_l + plot_w / 2, 1),
                round(pad_t + plot_h - (max(float(val), 0.0) / nice_max) * plot_h, 1),
            )
            for i, val in enumerate(series)
        ]

    def _smooth(pts):
        if not pts:
            return ""
        if len(pts) == 1:
            return f"M{pts[0][0]},{pts[0][1]}"
        d = f"M{pts[0][0]},{pts[0][1]}"
        for i in range(1, len(pts)):
            x0, y0 = pts[i - 1]
            x1, y1 = pts[i]
            cx = round((x0 + x1) / 2, 1)
            d += f" C{cx},{y0} {cx},{y1} {x1},{y1}"
        return d

    def _fmt(v):
        return f"{v/1000:.1f}K" if v >= 1000 else f"{int(round(v))}"

    grid_svg = "".join(
        f'<line x1="{pad_l}" y1="{round(pad_t + plot_h - (s/4)*plot_h,1)}" x2="{width-pad_r}" y2="{round(pad_t + plot_h - (s/4)*plot_h,1)}" stroke="rgba(148,163,184,0.22)" stroke-dasharray="3,4"/>'
        f'<text x="{pad_l-8}" y="{round(pad_t + plot_h - (s/4)*plot_h + 4,1)}" text-anchor="end" fill="{axis_color}" font-size="10.5">{escape(_fmt(nice_max*(s/4)))}</text>'
        for s in range(5)
    )
    n_lbl = max(len(labels), 1)
    x_svg = "".join(
        f'<text x="{round(pad_l + (plot_w * i / max(n_lbl - 1, 1)) if n_lbl > 1 else pad_l + plot_w / 2,1)}" y="{height-8}" text-anchor="middle" fill="{axis_color}" font-size="10.5">{escape(str(lbl))}</text>'
        for i, lbl in enumerate(labels)
    )
    legend_html = "".join(
        f'<span style="display:inline-flex;align-items:center;gap:6px;font-size:12px;color:{legend_color};font-weight:600;">'
        f'<span style="width:9px;height:9px;border-radius:50%;background:{c};display:inline-block;"></span>{escape(name)}</span>'
        for _, c, _, name in series_list
    )
    defs_svg, paths_svg, dots_svg = [], [], []
    for idx, (s, stroke, fill_end, _) in enumerate(series_list):
        pts = _xy(s)
        d = _smooth(pts)
        gid = f"cg_{idx}"
        defs_svg.append(
            f'<linearGradient id="{gid}" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0%" stop-color="{stroke}" stop-opacity="0.24"/>'
            f'<stop offset="100%" stop-color="{fill_end}" stop-opacity="0.01"/></linearGradient>'
        )
        if len(pts) >= 2:
            paths_svg.append(f'<path d="{d} L{pts[-1][0]},{pad_t+plot_h} L{pts[0][0]},{pad_t+plot_h} Z" fill="url(#{gid})"/>')
        paths_svg.append(f'<path d="{d}" fill="none" stroke="{stroke}" stroke-width="2.5" stroke-linecap="round"/>')
        for px, py in pts:
            dots_svg.append(f'<circle cx="{px}" cy="{py}" r="4" fill="{dot_fill}" stroke="{stroke}" stroke-width="2.2"/>')
    st.markdown(
        f'<div style="display:flex;justify-content:center;gap:20px;margin:2px 0 8px 0;">{legend_html}</div>'
        f'<svg viewBox="0 0 {width} {height}" width="100%" style="display:block;">'
        f'<defs>{"".join(defs_svg)}</defs>{grid_svg}{"".join(paths_svg)}{"".join(dots_svg)}{x_svg}</svg>',
        unsafe_allow_html=True,
    )


def render_activity_rows(rows) -> None:
    items = "".join(
        f'<div class="activity-row"><span class="act-ico {escape(str(r.get("tone","blue")))}">{escape(str(r.get("icon","✓")))}</span>'
        f'<span class="act-text">{escape(str(r.get("text","")))}</span>'
        f'<span class="act-time">{escape(str(r.get("time","")))}</span></div>'
        for r in rows
    )
    st.markdown(f'<div class="activity-list">{items}</div>', unsafe_allow_html=True)


def render_bottom_status_strip(version: str, total_scans: int, pending_jobs: int, plan_name: str = "Active") -> None:
    st.markdown(
        f"""
        <div class="bottom-strip">
          <div class="mini-status-card"><span class="mini-status-ico">🛡️</span><div><div class="mini-status-label">Tool Status</div><div class="mini-status-val" style="color:#10b981;font-size:13px;"><span class="online-dot" style="background:#10b981;"></span> All Systems Online</div></div></div>
          <div class="mini-status-card"><span class="mini-status-ico">⚡</span><div><div class="mini-status-label">Version</div><div class="mini-status-val">V{escape(str(version))} <span class="badge-latest">Latest</span></div></div></div>
          <div class="mini-status-card"><span class="mini-status-ico">🗄️</span><div><div class="mini-status-label">Total Scans</div><div class="mini-status-val">{int(total_scans):,}</div></div></div>
          <div class="mini-status-card"><span class="mini-status-ico">📋</span><div><div class="mini-status-label">Crawl Queue</div><div class="mini-status-val" style="color:#d97706;">{int(pending_jobs):,} pending</div></div></div>
          <div class="promo-strip-card"><div><div class="promo-strip-title">☁️ Backup &amp; GitHub Sync</div><div class="promo-strip-sub">Plan: {escape(str(plan_name))} • Synced with SeoSmartCrawlermain</div></div><span class="promo-pill">Connected →</span></div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_inner_hero(
    icon: str,
    title: str,
    subtitle: str,
    eyebrow: str = "SEO SMART CRAWLER TOOL",
    tone: str = "blue",
    badge: str = "● Live Tool",
) -> None:
    """Render an inner tool page header matching Clean SaaS Light or Cosmic Midnight Neon Dark."""
    valid_tones = {
        "blue": ("#38bdf8", "#0ea5e9"),
        "green": ("#34d399", "#10b981"),
        "purple": ("#a855f7", "#7c3aed"),
        "amber": ("#f59e0b", "#ea580c"),
        "teal": ("#22d3ee", "#0284c7"),
        "indigo": ("#6366f1", "#4f46e5"),
        "red": ("#fb7185", "#e11d48"),
    }
    if tone not in valid_tones:
        tone = "blue"
    c1, c2 = valid_tones[tone]
    gid = f"ihw_{tone}_{abs(hash(title)) % 99999}"
    st.markdown(
        f"""
        <div class="inner-hero tone-{tone}">
          <div class="inner-hero-left">
            <div class="inner-hero-icon">{escape(str(icon))}</div>
            <div class="inner-hero-body">
              <div class="inner-hero-eyebrow">{escape(str(eyebrow))}</div>
              <h2 class="inner-hero-title">{escape(str(title))}</h2>
              <p class="inner-hero-sub">{subtitle}</p>
            </div>
          </div>
          <span class="inner-hero-badge">{escape(str(badge))}</span>
          <svg class="inner-hero-wave" viewBox="0 0 600 42" preserveAspectRatio="none">
            <defs><linearGradient id="{gid}" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="{c1}" stop-opacity="0.45"/>
              <stop offset="100%" stop-color="{c2}" stop-opacity="0.03"/>
            </linearGradient></defs>
            <path d="M0,30 C95,12 165,36 270,22 C370,9 465,34 550,15 C575,9 590,13 600,10 L600,42 L0,42 Z" fill="url(#{gid})"/>
            <path d="M0,30 C95,12 165,36 270,22 C370,9 465,34 550,15 C575,9 590,13 600,10" fill="none" stroke="{c1}" stroke-width="1.6" stroke-opacity="0.7"/>
          </svg>
        </div>
        """,
        unsafe_allow_html=True,
    )
