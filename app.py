"""
app.py — SEO Smart Crawler dashboard (Streamlit).

Ye file sirf database se data dikhati / filter karti hai aur manual controls deti hai.
Bhaari scraping crawler_core.py (GitHub Actions: .github/workflows/auto_crawler.yml) karta hai.
"""
import io
import json
import re
import ipaddress
import socket
import threading
import smtplib
import sqlite3
import os
import time
import uuid
import unicodedata
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from email.message import EmailMessage
from html import unescape
from urllib.parse import (
    parse_qs,
    urlencode,
    urljoin,
    urldefrag,
    urlparse,
    urlunparse,
    unquote,
    quote,
)
import pandas as pd
import requests
from bs4 import BeautifulSoup, Comment
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import streamlit as st
import ui_layout  # additive UI helpers (stat cards / chips / stop workflow)
import ui_extras  # additive display-only helpers (metric chips / extra CSS)

# =========================================================
# 1. PAGE CONFIGURATION  (heavy scraping ab crawler_core.py / GitHub Actions mein hoti hai)
# =========================================================
st.set_page_config(
    page_title="SEO Smart Crawler V23.1",
    page_icon="🚀",
    layout="wide",
    initial_sidebar_state="expanded",
)

from crawler_core import (
    BACKLINK_COLUMNS,
    BASE_DIR,
    COMMON_TLD_CHOICES,
    CRAWL_TABLES,
    DEFAULT_DELAY,
    DEFAULT_EMAIL_MAX_PAGES,
    EMAIL_FORMAT_REGEX,
    HISTORY_DB,
    JUNK_DOMAIN_GROUPS,
    STATUS_NEW,
    STATUS_OLD,
    TIER_LIMITS,
    VERIFY_WORKERS_DEFAULT,
    VERSION,
    WA_DOCS_GROUP,
    analyze_competitor_backlink_gap,
    analyze_toxic_backlinks_v18,
    apply_domain_filter_df,
    audit_single_site_seo,
    build_disavow_file_v17,
    classify_keyword_intent,
    clean_text,
    collect_articles,
    dataframe_to_excel,
    dataframe_to_txt,
    db_counts,
    detect_total_pages,
    domain_filter_check,
    ensure_url,
    extract_backlinks,
    extract_onpage_keywords,
    fetch_autocomplete_keywords,
    filter_urls_by_domain,
    format_filter_reasons,
    get_host,
    get_root_domain,
    group_urls_by_root_domain,
    init_crawler_db,
    init_history_db,
    load_articles_df,
    load_backlinks_df,
    load_domain_blacklist,
    load_domains_df,
    load_emails_df,
    load_persistent_history,
    load_runs_df,
    load_site_records_df,
    load_queue_df,
    assign_pending_queue_batch,
    delete_crawl_queue_items,
    enqueue_urls,
    load_smtp_config,
    parse_domain_list,
    parse_raw_url_list,
    parse_tld_list,
    parse_uploaded_urls,
    record_scan_history_db,
    run_content_gap_v17,
    save_domain_blacklist,
    save_smtp_config,
    score_keyword_difficulty_v17,
    send_report_email,
    storage_report,
    track_serp_position_v17,
    v21_build_record,
    v21_classify,
    v21_scan_site,
    verify_backlink_dataframe,
)

# =========================================================
# 3. THEME & PROFESSIONAL SAAS STYLING (HIGH CONTRAST)
# =========================================================
def _download_btn_css(idx, c1, c2, h1, h2, border_rgb, glow_rgb):
    return f"""
        div[data-testid="stHorizontalBlock"] > div:nth-child({idx}) div.stDownloadButton > button {{
            background: linear-gradient(135deg, {c1} 0%, {c2} 100%) !important;
            border: 1px solid rgba({border_rgb}, 0.55) !important;
            border-radius: 9px !important;
            color: #ffffff !important;
            -webkit-text-fill-color: #ffffff !important;
            font-weight: 600 !important;
            box-shadow: 0 4px 15px rgba({glow_rgb}, 0.32) !important;
            transition: all 0.16s ease !important;
        }}
        div[data-testid="stHorizontalBlock"] > div:nth-child({idx}) div.stDownloadButton > button:hover {{
            background: linear-gradient(135deg, {h1} 0%, {h2} 100%) !important;
            box-shadow: 0 6px 20px rgba({glow_rgb}, 0.5) !important;
            transform: translateY(-1px) !important;
        }}
    """

def apply_theme(theme_mode: str):
    is_light = theme_mode == "Light"
    if is_light:
        bg_main = "#eef3f9"
        bg_sidebar = "#f8fafc"
        bg_card = "rgba(255, 255, 255, 0.94)"
        border_col = "#cbd5e1"
        border_glow = "rgba(37, 99, 235, 0.28)"
        text_primary = "#0f172a"
        text_secondary = "#475569"
        pill_bg = "rgba(37, 99, 235, 0.12)"
        pill_text = "#1d4ed8"
        input_bg = "#ffffff"
        sec_btn_bg = "linear-gradient(135deg, #ffffff 0%, #f1f5f9 100%)"
        sec_btn_text = "#1e293b"
        sec_btn_border = "#cbd5e1"
        placeholder_col = "#64748b"
        nav_idle_bg = "rgba(248, 250, 252, 0.92)"
        nav_idle_border = "#e2e8f0"
        main_btn_bg = "linear-gradient(135deg, #ffffff 0%, #f8fafc 100%)"
        main_btn_text = "#1e293b"
        main_btn_border = "#cbd5e1"
    else:
        # Professional SEMrush-inspired charcoal surfaces with warm orange accents.
        bg_main = "radial-gradient(ellipse at 50% 0%, #292522 0%, #1b1a19 42%, #151515 100%)"
        bg_sidebar = "linear-gradient(180deg, #20201f 0%, #191918 100%)"
        bg_card = "linear-gradient(180deg, rgba(42, 40, 38, 0.98) 0%, rgba(34, 33, 31, 0.98) 100%)"
        border_col = "#49433e"
        border_glow = "rgba(255, 115, 65, 0.24)"
        text_primary = "#f7f5f2"
        text_secondary = "#d0c8c1"
        pill_bg = "rgba(255, 100, 45, 0.16)"
        pill_text = "#ff9a70"
        input_bg = "#211f1d"
        sec_btn_bg = "linear-gradient(135deg, #302d2a 0%, #262421 100%)"
        sec_btn_text = "#f7f5f2"
        sec_btn_border = "rgba(255, 130, 85, 0.30)"
        placeholder_col = "#aaa19a"
        nav_idle_bg = "rgba(255, 100, 45, 0.055)"
        nav_idle_border = "rgba(255, 130, 85, 0.14)"
        main_btn_bg = "linear-gradient(135deg, #f05a28 0%, #ff7a36 100%)"
        main_btn_text = "#ffffff"
        main_btn_border = "#ff986b"

    download_css = (
        _download_btn_css(1, "#059669", "#10b981", "#047857", "#059669", "110, 231, 183", "16, 185, 129")
        + _download_btn_css(2, "#4f46e5", "#7c3aed", "#4338ca", "#6d28d9", "196, 181, 253", "124, 58, 237")
        + _download_btn_css(3, "#0284c7", "#06b6d4", "#0369a1", "#0891b2", "103, 232, 249", "6, 182, 212")
    )

    st.markdown(
        f"""
        <style>
        .stApp, .stAppViewContainer, [data-testid="stAppViewContainer"],
        [data-testid="stMain"], [data-testid="stHeader"] {{
            background: {bg_main} !important;
            color: {text_primary} !important;
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
        }}
        [data-testid="stHeader"] {{ border-bottom: 1px solid {border_col} !important; }}
        [data-testid="stSidebar"], [data-testid="stSidebar"] > div {{
            background: {bg_sidebar} !important;
            border-right: 1px solid {border_col} !important;
            color: {text_primary} !important;
        }}
        [data-testid="stSidebar"] > div:first-child {{ padding-top: 1.15rem !important; }}
        .block-container {{ max-width: 1480px; padding-top: 1.4rem; padding-bottom: 2.5rem; }}
        label, .stWidgetLabel, [data-testid="stWidgetLabel"] p, [data-testid="stWidgetLabel"] span,
        [data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p,
        .stRadio label span, .stCheckbox label span, .stToggle label span,
        .stMarkdown p, .stMarkdown li, .stMarkdown h1, .stMarkdown h2, .stMarkdown h3, .stMarkdown h4 {{
            color: {text_primary} !important;
        }}
        [data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p, .page-sub-desc {{
            color: {text_secondary} !important;
        }}
        .brand-box {{ display: flex; align-items: center; gap: 10px; margin-bottom: 8px; }}
        .brand-title {{ font-size: 18px; font-weight: 700; color: {text_primary} !important; letter-spacing: -0.2px; line-height: 1.25; }}
        .ver-badge {{
            background: linear-gradient(90deg, #2563eb, #06b6d4); color: #ffffff !important;
            font-size: 11px; font-weight: 700; padding: 2px 7px; border-radius: 6px;
            margin-left: 4px; vertical-align: middle;
        }}
        .plan-pill {{
            display: inline-block; background: {pill_bg}; color: {pill_text} !important;
            border: 1px solid rgba(59, 130, 246, 0.42); font-size: 11.5px; font-weight: 600;
            padding: 3px 10px; border-radius: 999px; margin-bottom: 14px;
        }}
        .page-header-wrap {{ margin-bottom: 18px; }}
        .page-main-title {{ font-size: 27px; font-weight: 700; color: {text_primary} !important; letter-spacing: -0.3px; margin: 0 0 4px 0; }}
        [data-testid="stVerticalBlockBorderWrapper"] {{
            background: {bg_card} !important; border: 1px solid {border_col} !important;
            border-radius: 14px !important; padding: 18px 20px !important;
            box-shadow: 0 10px 28px rgba(0, 0, 0, 0.24), inset 0 1px 0 rgba(255, 255, 255, 0.04) !important;
        }}
        div[data-testid="stMetric"] {{
            background: {bg_card} !important; border: 1px solid {border_col} !important;
            box-shadow: 0 0 18px {border_glow}, inset 0 1px 0 rgba(255, 255, 255, 0.05) !important;
            padding: 16px 18px !important; border-radius: 12px !important;
            transition: transform 0.16s ease, border-color 0.16s ease, box-shadow 0.16s ease;
        }}
        div[data-testid="stMetric"]:hover {{
            transform: translateY(-2px); border-color: #3b82f6 !important;
            box-shadow: 0 0 24px rgba(59, 130, 246, 0.42) !important;
        }}
        div[data-testid="stMetric"] [data-testid="stMetricLabel"] {{ color: {text_secondary} !important; font-size: 12.5px; font-weight: 500; }}
        div[data-testid="stMetric"] [data-testid="stMetricValue"] {{ color: {text_primary} !important; font-size: 28px; font-weight: 700; }}
        div[data-baseweb="input"] > div, div[data-baseweb="select"] > div,
        [data-testid="stNumberInput"] > div, [data-testid="stNumberInput"] input,
        [data-testid="stTextInput"] input, textarea {{
            background-color: {input_bg} !important; border-color: {border_col} !important;
            border-radius: 9px !important; color: {text_primary} !important;
            -webkit-text-fill-color: {text_primary} !important; align-items: center !important;
        }}
        [data-testid="stNumberInput"] {{ width: 100% !important; }}
        [data-testid="stNumberInput"] input {{ min-height: 38px !important; padding-top: 6px !important; padding-bottom: 6px !important; }}
        [data-testid="stNumberInput"] button {{
            background-color: {input_bg} !important; color: {text_primary} !important;
            border-color: {border_col} !important; min-height: 38px !important;
        }}
        [data-baseweb="select"] span, [data-baseweb="select"] div {{ color: {text_primary} !important; }}
        [data-baseweb="popover"] ul, [data-baseweb="popover"] li {{ background-color: {input_bg} !important; color: {text_primary} !important; }}
        input::placeholder, textarea::placeholder {{
            color: {placeholder_col} !important; -webkit-text-fill-color: {placeholder_col} !important; opacity: 1 !important;
        }}
        div[data-baseweb="input"] > div:focus-within, textarea:focus {{
            border-color: #3b82f6 !important; box-shadow: 0 0 0 2px rgba(59, 130, 246, 0.25) !important;
        }}
        [data-testid="stProgressBar"] > div > div > div {{ background: linear-gradient(90deg, #2563eb 0%, #06b6d4 100%) !important; }}
        [data-testid="stSlider"] [data-testid="stTickBarMin"], [data-testid="stSlider"] [data-testid="stTickBarMax"],
        [data-testid="stSlider"] div[data-testid="stThumbValue"] {{ color: {text_primary} !important; }}
        div.stButton > button[kind="primary"] {{
            background: linear-gradient(95deg, #2563eb 0%, #0ea5e9 52%, #4f46e5 100%) !important;
            border: 1px solid rgba(125, 211, 252, 0.55) !important; border-radius: 10px !important;
            color: #ffffff !important; -webkit-text-fill-color: #ffffff !important;
            font-weight: 600 !important; letter-spacing: 0.01em; padding: 0.64rem 1.25rem !important;
            box-shadow: 0 5px 20px rgba(14, 165, 233, 0.36) !important; transition: all 0.18s ease;
        }}
        div.stButton > button[kind="primary"]:hover {{
            background: linear-gradient(95deg, #1d4ed8 0%, #0284c7 52%, #4338ca 100%) !important;
            box-shadow: 0 7px 26px rgba(56, 189, 248, 0.58) !important; transform: translateY(-1px);
        }}
        [data-testid="stMain"] div.stButton > button, .main div.stButton > button {{
            background: {main_btn_bg} !important;
            border: 1px solid {main_btn_border} !important; border-radius: 9px !important;
            color: {main_btn_text} !important; -webkit-text-fill-color: {main_btn_text} !important;
            font-weight: 600 !important; box-shadow: 0 3px 12px rgba(37, 99, 235, 0.20) !important;
            transition: all 0.16s ease;
        }}
        [data-testid="stMain"] div.stButton > button:hover, .main div.stButton > button:hover {{
            background: linear-gradient(95deg, #2563eb 0%, #0891b2 100%) !important;
            border-color: #7dd3fc !important; color: #ffffff !important;
            -webkit-text-fill-color: #ffffff !important; transform: translateY(-1px);
            box-shadow: 0 5px 16px rgba(56, 189, 248, 0.35) !important;
        }}
        .main div.stButton > button[kind="secondary"] {{
            background: {sec_btn_bg} !important; border: 1px solid {sec_btn_border} !important;
            border-radius: 9px !important; color: {sec_btn_text} !important;
            -webkit-text-fill-color: {sec_btn_text} !important; font-weight: 600 !important;
            box-shadow: 0 3px 12px rgba(2, 132, 199, 0.14) !important; transition: all 0.16s ease;
        }}
        .main div.stButton > button[kind="secondary"]:hover {{
            background: linear-gradient(95deg, rgba(14, 165, 233, 0.22), rgba(99, 102, 241, 0.24)) !important;
            border-color: #38bdf8 !important; transform: translateY(-1px);
            box-shadow: 0 5px 16px rgba(56, 189, 248, 0.28) !important;
        }}
        {download_css}
        .export-box-extracted {{
            border-left: 4px solid #10b981;
            background: rgba(16, 185, 129, 0.07);
            padding: 12px 16px;
            border-radius: 10px;
            margin-top: 10px;
            margin-bottom: 14px;
        }}
        .export-box-verified {{
            border-left: 4px solid #8b5cf6;
            background: rgba(139, 92, 246, 0.08);
            padding: 12px 16px;
            border-radius: 10px;
            margin-top: 10px;
            margin-bottom: 14px;
        }}
        .export-box-outreach {{
            border-left: 4px solid #f59e0b;
            background: rgba(245, 158, 11, 0.08);
            padding: 12px 16px;
            border-radius: 10px;
            margin-top: 10px;
            margin-bottom: 14px;
        }}
        [data-testid="stSidebar"] div.stButton > button {{
            text-align: left !important; justify-content: flex-start !important;
            border-radius: 9px !important; padding: 0.54rem 0.82rem !important;
            font-size: 13.5px !important; font-weight: 500 !important;
            border: 1px solid transparent !important; transition: all 0.15s ease;
        }}
        [data-testid="stSidebar"] div.stButton > button[kind="secondary"] {{
            background: {nav_idle_bg} !important; color: {text_secondary} !important;
            -webkit-text-fill-color: {text_secondary} !important; border-color: {nav_idle_border} !important;
        }}
        [data-testid="stSidebar"] div.stButton > button[kind="secondary"]:hover {{
            background: linear-gradient(90deg, rgba(37, 99, 235, 0.25), rgba(6, 182, 212, 0.18)) !important;
            color: {text_primary} !important; -webkit-text-fill-color: {text_primary} !important;
            border-color: rgba(56, 189, 248, 0.42) !important; transform: translateX(2px);
        }}
        [data-testid="stSidebar"] div.stButton > button[kind="primary"] {{
            background: linear-gradient(90deg, #2563eb 0%, #0891b2 100%) !important;
            color: #ffffff !important; -webkit-text-fill-color: #ffffff !important;
            border: 1px solid rgba(125, 211, 252, 0.65) !important;
            box-shadow: 0 4px 16px rgba(37, 99, 235, 0.38) !important;
        }}
        .sidebar-section-label {{
            font-size: 11px; font-weight: 700; letter-spacing: 0.07em; text-transform: uppercase;
            color: {text_secondary} !important; margin-bottom: 8px;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )

def apply_pro_theme_extras(is_light: bool):
    accent = "#2563eb" if is_light else "#38bdf8"
    st.markdown(
        f"""
        <link rel="preconnect" href="https://fonts.googleapis.com">
        <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;600&display=swap" rel="stylesheet">
        <style>
        html, body, .stApp, .stMarkdown, button, input, textarea, select {{
            font-family: 'Plus Jakarta Sans', 'Segoe UI', sans-serif !important;
        }}
        code, pre, .stCode {{ font-family: 'JetBrains Mono', monospace !important; }}
        .hero-card {{
            position: relative; overflow: hidden; border-radius: 18px; padding: 22px 26px; margin-bottom: 22px;
            background: linear-gradient(120deg, rgba(37,99,235,0.18) 0%, rgba(6,182,212,0.12) 45%, rgba(16,185,129,0.10) 100%);
            border: 1px solid rgba(56,189,248,0.30);
            box-shadow: 0 20px 50px -20px rgba(14,165,233,0.45);
        }}
        .hero-card::after {{
            content: ""; position: absolute; right: -80px; top: -80px; width: 260px; height: 260px; border-radius: 50%;
            background: radial-gradient(circle, rgba(56,189,248,0.35), transparent 70%); filter: blur(10px);
        }}
        .hero-title {{ font-size: 24px; font-weight: 800; letter-spacing: -0.5px; margin: 4px 0; }}
        .hero-sub {{ opacity: .8; font-size: 13.5px; }}
        .hero-chips {{ display:flex; gap:8px; flex-wrap:wrap; margin-top:12px; }}
        .hero-chip {{ font-size: 11.5px; font-weight: 600; padding: 4px 10px; border-radius: 999px;
            border: 1px solid rgba(56,189,248,0.35); background: rgba(56,189,248,0.10); color: {accent} !important; }}
        .eyebrow {{ font-size: 11px; font-weight: 700; letter-spacing: .16em; color: {accent} !important; margin-bottom: 2px; }}
        .empty-state {{ text-align:center; padding: 48px 20px; border: 1px dashed rgba(56,189,248,0.35); border-radius: 16px; }}
        [data-testid="stTabs"] button[role="tab"] {{ font-weight: 600 !important; }}
        [data-testid="stTabs"] button[aria-selected="true"] {{ color: {accent} !important; }}
        [data-testid="stDataFrame"] {{ border-radius: 12px; overflow: hidden; border: 1px solid rgba(56,189,248,0.22); }}
        div[data-testid="stMetric"] [data-testid="stMetricValue"] {{
            background: linear-gradient(90deg, {accent}, #10b981); -webkit-background-clip: text; -webkit-text-fill-color: transparent !important;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )

def render_hero(version: str, plan_name: str):
    apply_pro_theme_extras(st.session_state.get("theme_mode") == "Light")
    current_theme = st.session_state.get("theme_mode", "Light")
    github_ready = bool(_secret("GITHUB_TOKEN"))
    try:
        import importlib.util
        playwright_installed = importlib.util.find_spec("playwright") is not None
    except (ImportError, ValueError):
        playwright_installed = False
    if st.session_state.get("crawler_use_browser") and playwright_installed:
        playwright_label, playwright_class = "Playwright Engine: ON", "status-active"
    elif playwright_installed:
        playwright_label, playwright_class = "Playwright Engine: Ready", "status-ready"
    else:
        playwright_label, playwright_class = "Playwright Engine: OFF", "status-idle"

    active_page = str(st.session_state.get("active_page", ""))
    page_label = active_page.split(" ", 1)[-1] if active_page else "Dashboard"
    greeting = "Welcome Back!" if page_label == "Dashboard" else page_label
    sub_text = (
        "Powerful SEO & Email Discovery Tool"
        if page_label == "Dashboard"
        else f"SEO Smart Crawler V{version} • {plan_name} Workspace"
    )
    _tb_left, _tb_tog, _tb_status = st.columns([1.85, 0.72, 1.9], gap="small")
    with _tb_left:
        st.markdown(
            f"""
            <div class="cosmic-topbar" style="margin:0;padding:8px 14px;">
              <div class="cosmic-topbar-left">
                <span class="cosmic-wave">{'👋' if page_label == 'Dashboard' else '⚡'}</span>
                <div>
                  <div class="cosmic-greeting">{greeting}</div>
                  <div class="cosmic-sub">{sub_text}</div>
                </div>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with _tb_tog:
        dark_mode = st.toggle(
            "🌙 Dark",
            value=current_theme == "Dark",
            key="header_dark_mode",
            help="Switch between Clean SaaS Light (6 inner-page designs) and Cosmic Midnight Neon Dark.",
        )
        st.session_state.theme_mode = "Dark" if dark_mode else "Light"
    with _tb_status:
        st.markdown(
            f"""
            <div class="cosmic-topbar-right" style="min-height:48px;">
              <span class="online-badge"><span class="online-dot"></span> Online</span>
              <span class="status-pill {'status-active' if github_ready else 'status-idle'}">
                GitHub: {'Active' if github_ready else 'Not configured'}
              </span>
              <span class="status-pill {playwright_class}">{playwright_label}</span>
              <span class="avatar-badge">SC</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

def render_export_buttons(
    df: pd.DataFrame,
    filename: str,
    title: str,
    key_prefix: str = "exp",
    section_label: str = "Export / Copy Results",
    box_class: str = "",
    btn_labels: tuple = ("⬇️ Download Excel (.xlsx)", "⬇️ Download Notepad (.txt)", "⬇️ Download CSV (.csv)"),
    show_copy_box: bool = True,
):
    if df is None:
        return
    if box_class:
        st.markdown(f'<div class="{box_class}"><strong>{section_label}</strong></div>', unsafe_allow_html=True)
    else:
        st.markdown(f"#### {section_label}")
    excel_data = dataframe_to_excel(df, title)
    txt_data = dataframe_to_txt(df, title)
    csv_data = df.to_csv(index=False).encode("utf-8-sig")
    col1, col2, col3 = st.columns(3)
    col1.download_button(
        btn_labels[0], excel_data, f"{filename}.xlsx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True, key=f"{key_prefix}_xlsx_{filename}",
    )
    col2.download_button(
        btn_labels[1], txt_data, f"{filename}.txt", "text/plain",
        use_container_width=True, key=f"{key_prefix}_txt_{filename}",
    )
    col3.download_button(
        btn_labels[2], csv_data, f"{filename}.csv", "text/csv",
        use_container_width=True, key=f"{key_prefix}_csv_{filename}",
    )
    if show_copy_box:
        with st.expander("📋 Quick Copy Results (CSV Preview)", expanded=False):
            st.code(df.head(200).to_csv(index=False), language=None)
            if len(df) > 200:
                st.caption(f"Preview: first 200 of {len(df)} rows. Download the file for the full data.")

def email_report_panel(df: pd.DataFrame, key_prefix: str, default_filename="seo_crawler_report.xlsx"):
    cfg = st.session_state.get("smtp_cfg") or load_smtp_config()
    with st.expander("✉️ Email this report to Customer", expanded=False):
        recipient = st.text_input(
            "Customer / Recipient Email",
            placeholder="client@example.com",
            key=f"{key_prefix}_recipient",
        )
        subject = st.text_input(
            "Email Subject",
            value=f"SEO Smart Crawler Report — {datetime.now().strftime('%Y-%m-%d')}",
            key=f"{key_prefix}_subject",
        )
        has_saved_smtp = bool(cfg.get("smtp_user") and cfg.get("smtp_password"))
        if has_saved_smtp:
            st.caption(f"✅ Sender configured: **{cfg.get('smtp_user')}** (Change anytime in ⚙️ Settings)")
            override = st.checkbox("Override sender SMTP settings for this email", value=False, key=f"{key_prefix}_override")
        else:
            st.warning("⚠️ Sender email not saved yet. Enter once below (or save permanently in ⚙️ Settings):")
            override = True

        if override:
            c1, c2 = st.columns([3, 1])
            smtp_host = c1.text_input("SMTP Host", value=cfg.get("smtp_host", "smtp.gmail.com"), key=f"{key_prefix}_host")
            smtp_port = c2.number_input("Port", min_value=1, max_value=65535, value=int(cfg.get("smtp_port", 587)), key=f"{key_prefix}_port")
            smtp_user = st.text_input("Sender Email", value=cfg.get("smtp_user", ""), key=f"{key_prefix}_user")
            smtp_password = st.text_input("SMTP App Password", value=cfg.get("smtp_password", ""), type="password", key=f"{key_prefix}_password")
        else:
            smtp_host = cfg.get("smtp_host", "smtp.gmail.com")
            smtp_port = int(cfg.get("smtp_port", 587))
            smtp_user = cfg.get("smtp_user", "")
            smtp_password = cfg.get("smtp_password", "")

        if st.button("📨 Send Report Now", key=f"{key_prefix}_send", type="primary"):
            if not recipient.strip():
                st.error("Please enter the customer's email address.")
            elif not EMAIL_FORMAT_REGEX.fullmatch(recipient.strip()):
                st.error("Please enter a valid customer email address.")
            elif not all([smtp_user, smtp_password]):
                st.error("Please configure your Sender Email & App Password in Settings (or check Override above).")
            else:
                try:
                    send_report_email(
                        recipient.strip(),
                        subject,
                        "Hello,\n\nPlease find your attached SEO Smart Crawler report.\n\nBest regards,",
                        dataframe_to_excel(df, "Report"),
                        default_filename,
                        smtp_host.strip(),
                        int(smtp_port),
                        smtp_user.strip(),
                        smtp_password,
                    )
                    st.success(f"✅ Report successfully sent to {recipient.strip()}!")
                except Exception as exc:
                    st.error(f"Email sending failed: {str(exc)[:300]}")

# =========================================================
# 16. SESSION STATE & SCAN HISTORY
# =========================================================
STATE_DEFAULTS = {
    "active_page": "🏠 Dashboard",
    "theme_mode": "Light",
    "plan_tier": "Unlimited",
    "smtp_cfg": load_smtp_config(),
    "backlink_df": None,
    "backlink_verification_df": None,
    "article_df": None,
    "email_df": None,
    "unique_domain_df": None,
    "duplicate_domain_df": None,
    "all_grouped_domain_df": None,
    "domain_summary": None,
    "keyword_df": None,
    "keyword_meta": None,
    "comp_audit_df": None,
    "comp_gap_df": None,
    "comp_anchor_df": None,
    "comp_gap_summary": None,
    "toxic_df": None,
    "disavow_text": "",
    "content_gap_df": None,
    "content_gap_headings_df": None,
    "serp_history_list": [],
    "kd_result": None,
    "backlink_errors": [],
    "scan_history": [],
    "bf_info": None,
    "bf_articles_df": None,
    "bf_fetch_errors": [],
    "bf_editor_ver": 0,
    "email_worker_status": {},
    "email_scan_running": False,
    "email_filter_selected": [],
    "domain_filter_df": None,
    "domain_blacklist": load_domain_blacklist(),
    "domain_filter_label": "",
}
for key, default_val in STATE_DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = default_val

# ---------------------------------------------------------
# Database bridge: scraping ab crawler_core.py (GitHub Actions) karta hai.
# App sirf same SQLite database se data load / filter / export karta hai.
# ---------------------------------------------------------
init_history_db()
init_crawler_db()
if not st.session_state.scan_history:
    st.session_state.scan_history = load_persistent_history()

def record_scan_history(tool_name: str, target_summary: str, primary_count: int, secondary_count: int, status="Completed", details=None):
    # Same behaviour as before: session list update + database insert (DB part ab crawler_core mein hai).
    stamp = record_scan_history_db(tool_name, target_summary, primary_count, secondary_count, status, details)
    st.session_state.scan_history.insert(
        0,
        {
            "Timestamp": stamp,
            "Tool": tool_name,
            "Target / Input": target_summary[:100],
            "Primary Metric": primary_count,
            "Secondary Metric": secondary_count,
            "Status": status,
        },
    )
    st.session_state.scan_history = st.session_state.scan_history[:1000]


def render_filtered_list_block(df, key_prefix, filename, title):
    """Visible copy box + plain-list download + full table export for a URL result table."""
    if df is None or df.empty:
        st.info("Is list mein abhi koi entry nahi hai.")
        return
    fmt = st.radio("📋 Copy format", ["URLs", "Root domains (unique)"], horizontal=True, key=f"{key_prefix}_copy_fmt")
    if fmt == "URLs":
        values = df["URL"].astype(str).tolist()
    else:
        values = list(dict.fromkeys(df["Root Domain"].astype(str)))
    values = [v for v in values if v.strip()]
    text = "\n".join(values)
    st.markdown(f"**📋 Copy list ({len(values)})** — box ke top-right corner mein copy icon dabayein")
    try:
        st.code(text, language=None, height=220)
    except TypeError:
        st.code(text, language=None)
    st.download_button(
        f"⬇️ Download {fmt} list (.txt)", text.encode("utf-8"), f"{filename}_list.txt", "text/plain",
        use_container_width=True, key=f"{key_prefix}_plain_txt",
    )
    render_export_buttons(df, filename, title, key_prefix=key_prefix, show_copy_box=False)

def add_to_blacklist(domains) -> int:
    cur = set(st.session_state.domain_blacklist)
    new = {d for d in domains if d} - cur
    if new:
        merged = sorted(cur | new)
        st.session_state.domain_blacklist = merged
        save_domain_blacklist(merged)
    return len(new)

def remove_from_blacklist(domains) -> int:
    cur = set(st.session_state.domain_blacklist)
    gone = cur & set(domains)
    if gone:
        merged = sorted(cur - gone)
        st.session_state.domain_blacklist = merged
        save_domain_blacklist(merged)
    return len(gone)

def bl_cb_add_text(text_key):
    new = parse_domain_list(st.session_state.get(text_key, ""))
    n = add_to_blacklist(new)
    st.session_state["bl_msg"] = (
        f"✅ {n} naye domain(s) blacklist mein add hue." if new else "Koi valid domain nahi mila."
    )
    st.session_state[text_key] = ""

def bl_cb_add_picked(pick_key):
    n = add_to_blacklist(set(st.session_state.get(pick_key, [])))
    st.session_state["bl_msg"] = f"✅ {n} domain(s) blacklist mein add hue. Naye result ke liye filter dobara Apply karein."
    st.session_state[pick_key] = []

def bl_cb_remove_picked(pick_key):
    n = remove_from_blacklist(set(st.session_state.get(pick_key, [])))
    st.session_state["bl_msg"] = f"✅ {n} domain(s) blacklist se hata diye."
    st.session_state[pick_key] = []

def bl_cb_clear():
    n = remove_from_blacklist(set(st.session_state.domain_blacklist))
    st.session_state["bl_msg"] = f"✅ Poori blacklist clear ho gayi ({n} domains)."

def render_domain_filter_panel(key_prefix, title="🌐 Domain Filter (Include / Exclude • TLD • Junk)", expanded=False, help_text=""):
    """Renders the filter UI inside an expander and returns the cfg dict."""
    with st.expander(title, expanded=expanded):
        st.caption(help_text or "Priority: My blacklist → Exclude list → Junk domains → TLD rule → Include list. Subdomains automatically cover hote hain (example.com = blog.example.com).")
        c1, c2 = st.columns(2)
        with c1:
            inc_raw = st.text_area(
                "✅ Include list (sirf yehi domains rakho)", height=110, key=f"{key_prefix}_dom_inc",
                placeholder="example.com\nanother.com\n(khali = sab allowed)",
            )
        with c2:
            exc_raw = st.text_area(
                "⛔ Exclude list (ye domains hata do)", height=110, key=f"{key_prefix}_dom_exc",
                placeholder="spam-site.com\nbadblog.net",
            )
        t1, t2 = st.columns([1, 2])
        with t1:
            tld_label = st.radio(
                "TLD rule", ["Off", "Sirf ye TLDs rakho", "Ye TLDs hata do"],
                key=f"{key_prefix}_tld_mode",
            )
        with t2:
            tld_pick = st.multiselect("Common TLDs", COMMON_TLD_CHOICES, key=f"{key_prefix}_tld_pick")
            tld_custom = st.text_input(
                "Custom TLDs (comma separated)", placeholder=".org.pk, .ac.uk", key=f"{key_prefix}_tld_custom",
            )
        junk_pick = st.multiselect(
            "🗑️ Junk domains hatao", list(JUNK_DOMAIN_GROUPS), default=[WA_DOCS_GROUP], key=f"{key_prefix}_junk_pick",
            help="Social, free-mail, share/short links ya big platforms wali entries remove ho jayengi.",
        )
        b1, b2 = st.columns(2)
        with b1:
            use_bl = st.checkbox(
                f"🚫 Meri saved blacklist use karo ({len(st.session_state.domain_blacklist)} domains)",
                value=True, key=f"{key_prefix}_use_bl",
                help="Blacklist '🧹 Domain Filter' tab mein manage hoti hai (add / remove / import).",
            )
        with b2:
            protect_on = st.checkbox(
                "🛡️ .com aur .pk ko TLD rule se kabhi mat hatao", value=True, key=f"{key_prefix}_protect_tld",
                help="'Ye TLDs hata do' mode mein bhi .com aur .pk sites safe rahengi. Sirf aapki blacklist / exclude list se hi hatengi.",
            )
    include, exclude = parse_domain_list(inc_raw), parse_domain_list(exc_raw)
    blacklist = set(st.session_state.domain_blacklist) if use_bl else set()
    protect_tlds = {"com", "pk"} if protect_on else set()
    tlds = parse_tld_list(list(tld_pick) + [tld_custom])
    tld_mode = {"Off": "off", "Sirf ye TLDs rakho": "only", "Ye TLDs hata do": "exclude"}[tld_label]
    return {
        "include": include, "exclude": exclude, "tlds": tlds, "tld_mode": tld_mode,
        "junk": list(junk_pick), "blacklist": blacklist, "protect_tlds": protect_tlds,
        "active": bool(blacklist or include or exclude or junk_pick or (tlds and tld_mode != "off")),
    }


# =========================================================
# 16C. MANUAL CONTROL HELPERS (DB sync • GitHub workflow • Google Drive backup)
# =========================================================
# Ye sab sirf button dabane par chalta hai — kuch bhi automatic upload nahi hota.
import tempfile
from contextlib import closing

REPO_CONFIG_FILE = os.path.join(BASE_DIR, "repo_config.json")
DEFAULT_REPO_CONFIG = {
    "data_repo": "",                          # "owner/repo" jahan crawler ka database rakha hai
    "data_branch": "crawler-data",
    "db_path_in_repo": "data/crawler.sqlite3",
    "code_repo": "",                          # jis repo mein auto_crawler.yml hai (khali = data_repo)
    "code_ref": "main",
    "workflow_file": "auto_crawler.yml",
    "storage_threshold_mb": 80,
}

def load_repo_config() -> dict:
    cfg = dict(DEFAULT_REPO_CONFIG)
    try:
        if os.path.exists(REPO_CONFIG_FILE):
            with open(REPO_CONFIG_FILE, "r", encoding="utf-8") as f:
                cfg.update({k: v for k, v in json.load(f).items() if k in DEFAULT_REPO_CONFIG})
    except Exception:
        pass
    return cfg

def save_repo_config(cfg: dict) -> None:
    with open(REPO_CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump({k: cfg.get(k, v) for k, v in DEFAULT_REPO_CONFIG.items()}, f, indent=2)

def _secret(name: str, default: str = "") -> str:
    try:
        value = st.secrets.get(name)
    except Exception:
        value = None
    return str(value or os.environ.get(name, default) or "")

def _gh_headers(token: str, raw: bool = False) -> dict:
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github.raw+json" if raw else "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }

def github_download_db(repo: str, branch: str, path: str, token: str) -> bytes:
    resp = requests.get(
        f"https://api.github.com/repos/{repo}/contents/{path.lstrip('/')}",
        params={"ref": branch}, headers=_gh_headers(token, raw=True), timeout=180,
    )
    if resp.status_code == 404:
        raise FileNotFoundError("Database file nahi mili (repo / branch / path check karein, ya crawler abhi tak chala hi nahi).")
    resp.raise_for_status()
    return resp.content

def github_upload_db(repo: str, branch: str, path: str, token: str, file_path: str) -> dict:
    """SQLite snapshot ko GitHub branch par Git Data API ke zariye create/update karta hai."""
    import base64
    with open(file_path, "rb") as handle:
        encoded = base64.b64encode(handle.read()).decode("ascii")
    base_url = f"https://api.github.com/repos/{repo}/git"
    headers = _gh_headers(token)
    blob = requests.post(
        f"{base_url}/blobs", headers=headers,
        json={"content": encoded, "encoding": "base64"}, timeout=240,
    )
    blob.raise_for_status()
    blob_sha = blob.json()["sha"]

    ref_url = f"{base_url}/ref/heads/{quote(branch, safe='')}"
    ref = requests.get(ref_url, headers=headers, timeout=60)
    parent_sha = None
    tree_payload = {"tree": [{
        "path": path.lstrip("/"), "mode": "100644", "type": "blob", "sha": blob_sha,
    }]}
    if ref.status_code == 200:
        parent_sha = ref.json()["object"]["sha"]
        parent = requests.get(f"{base_url}/commits/{parent_sha}", headers=headers, timeout=60)
        parent.raise_for_status()
        tree_payload["base_tree"] = parent.json()["tree"]["sha"]
    elif ref.status_code != 404:
        ref.raise_for_status()

    tree = requests.post(f"{base_url}/trees", headers=headers, json=tree_payload, timeout=60)
    tree.raise_for_status()
    commit_payload = {
        "message": "Queue update: sync crawler SQLite database",
        "tree": tree.json()["sha"],
        "parents": [parent_sha] if parent_sha else [],
    }
    commit = requests.post(f"{base_url}/commits", headers=headers, json=commit_payload, timeout=60)
    commit.raise_for_status()
    commit_sha = commit.json()["sha"]
    if parent_sha:
        response = requests.patch(
            f"{base_url}/refs/heads/{quote(branch, safe='')}",
            headers=headers, json={"sha": commit_sha}, timeout=60,
        )
    else:
        response = requests.post(
            f"{base_url}/refs", headers=headers,
            json={"ref": f"refs/heads/{branch}", "sha": commit_sha}, timeout=60,
        )
    response.raise_for_status()
    return commit.json()


def github_sync_db(repo: str, branch: str, path: str, token: str) -> bool:
    """Replace the local crawler database with the latest valid GitHub snapshot."""
    blob = github_download_db(repo, branch, path, token)
    if not blob.startswith(b"SQLite format 3"):
        raise RuntimeError("Download hui file valid SQLite database nahi hai.")
    db_dir = os.path.dirname(os.path.abspath(HISTORY_DB))
    os.makedirs(db_dir, exist_ok=True)
    temp_path = HISTORY_DB + ".sync"
    try:
        with open(temp_path, "wb") as handle:
            handle.write(blob)
        with sqlite3.connect(temp_path) as conn:
            check = conn.execute("PRAGMA quick_check").fetchone()[0]
            if check != "ok":
                raise RuntimeError(f"Downloaded SQLite database check failed: {check}")
        if os.path.exists(HISTORY_DB):
            os.replace(HISTORY_DB, HISTORY_DB + ".bak")
        os.replace(temp_path, HISTORY_DB)
        init_crawler_db()
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)
    return True


def github_dispatch_workflow(repo: str, workflow_file: str, ref: str, inputs: dict, token: str) -> None:
    resp = requests.post(
        f"https://api.github.com/repos/{repo}/actions/workflows/{workflow_file}/dispatches",
        headers=_gh_headers(token), json={"ref": ref, "inputs": inputs}, timeout=60,
    )
    if resp.status_code != 204:
        raise RuntimeError(f"GitHub ne request reject ki ({resp.status_code}): {resp.text[:300]}")

def github_latest_runs(repo: str, workflow_file: str, token: str, limit: int = 8) -> pd.DataFrame:
    resp = requests.get(
        f"https://api.github.com/repos/{repo}/actions/workflows/{workflow_file}/runs",
        params={"per_page": limit}, headers=_gh_headers(token), timeout=60,
    )
    resp.raise_for_status()
    rows = [{
        "Run": r.get("run_number"), "Event": r.get("event"), "Status": r.get("status"),
        "Conclusion": r.get("conclusion"), "Started": r.get("run_started_at"), "URL": r.get("html_url"),
    } for r in resp.json().get("workflow_runs", [])]
    return pd.DataFrame(rows)

def make_db_snapshot(dest_path: str) -> str:
    """Consistent copy of the live SQLite DB (safe even while it is being read)."""
    with closing(sqlite3.connect(HISTORY_DB)) as src, closing(sqlite3.connect(dest_path)) as dst:
        src.backup(dst)
    return dest_path

def upload_snapshot_to_drive(file_path: str, service_account_info: dict, folder_id: str, file_name: str) -> dict:
    """Manual Google Drive backup. Service-account ko target folder (ya Shared Drive) mein Editor access chahiye."""
    from google.oauth2 import service_account
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    creds = service_account.Credentials.from_service_account_info(
        service_account_info, scopes=["https://www.googleapis.com/auth/drive.file"]
    )
    service = build("drive", "v3", credentials=creds, cache_discovery=False)
    meta = {"name": file_name}
    if folder_id:
        meta["parents"] = [folder_id]
    media = MediaFileUpload(file_path, mimetype="application/x-sqlite3", resumable=True)
    return service.files().create(
        body=meta, media_body=media, fields="id,name,webViewLink", supportsAllDrives=True
    ).execute()

def _live_scrape_allowed() -> bool:
    """Heavy scraping buttons ko gate karta hai (default OFF) taake app hang / timeout na ho."""
    if st.session_state.get("allow_live_scrape"):
        return True
    st.warning(
        "🛑 Heavy live scraping is app mein band hai. Scraping GitHub Actions (`crawler_core.py`) par hoti hai — "
        "'🗄️ Crawl Database' page se data load karein. Zaroorat ho to sidebar mein "
        "'Allow heavy live scraping inside this app' on karein."
    )
    return False


# =========================================================
# 17. SIDEBAR NAVIGATION & SETTINGS
# =========================================================
with st.sidebar:
    st.markdown(
        f"""
        <div class="brand-box">
            <span class="brand-rocket-emblem">🚀</span>
            <span class="brand-meta">
                <span class="brand-title-line">SEO Smart Crawler <span class="ver-badge">V{VERSION}</span></span>
                <span class="brand-sub-line">SEO WORKSPACE</span>
            </span>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div class="sidebar-section-label">SEO Tools</div>',
        unsafe_allow_html=True,
    )
    nav_items = [
        ("🏠 Dashboard", "🏠  Dashboard"),
        ("🔗 Backlink Finder", "🔗  Backlink Finder"),
        ("🌐 Unique Domain Finder", "🌐  Unique Domain Finder"),
        ("🧹 Domain Filter", "🧹  Domain Filter"),
        ("📧 Email Extraction", "📧  Email Extraction"),
        ("🧰 Email Filters", "🧰  Email Filters"),
    ]
    workspace_nav_items = [
        ("📋 Crawl Queue", "📋  Crawl Queue"),
        ("🗄️ Crawl Database", "🗄️  Crawl Database"),
        ("☁️ Backup & Repo", "☁️  Backup & Repo"),
        ("⚙️ Settings", "⚙️  Settings"),
    ]
    advanced_nav_items = [
        ("🔑 Keyword Research", "🔑  Keyword Research"),
        ("⚔️ Competitor Analysis", "⚔️  Competitor Analysis"),
        ("🛡️ Toxic Backlink Audit", "🛡️  Toxic Backlink Audit"),
        ("🧠 Content Gap Analysis", "🧠  Content Gap Analysis"),
        ("📈 SERP History Tracker", "📈  SERP History Tracker"),
        ("🎯 Keyword Difficulty", "🎯  Keyword Difficulty"),
    ]
    utility_nav_items = [
        ("📊 Reports Center", "📊  Reports Center"),
        ("🕒 Scan History", "🕒  Scan History"),
    ]
    valid_pages = {
        page_key
        for page_key, _button_label in nav_items + advanced_nav_items + workspace_nav_items + utility_nav_items
    }
    if st.session_state.active_page not in valid_pages:
        st.session_state.active_page = "🏠 Dashboard"
    for page_key, btn_label in nav_items:
        is_active = st.session_state.active_page == page_key
        if st.button(
            btn_label, key=f"nav_btn_{page_key}",
            type="primary" if is_active else "secondary", use_container_width=True,
        ):
            st.session_state.active_page = page_key
            st.rerun()

    advanced_active = st.session_state.active_page in {
        page_key for page_key, _button_label in advanced_nav_items
    }
    with st.expander(
        "🧩  Advanced Tools",
        expanded=advanced_active,
    ):
        for page_key, btn_label in advanced_nav_items:
            is_active = st.session_state.active_page == page_key
            if st.button(
                btn_label, key=f"nav_btn_{page_key}",
                type="primary" if is_active else "secondary", use_container_width=True,
            ):
                st.session_state.active_page = page_key
                st.rerun()

    st.markdown(
        '<div class="sidebar-section-label">Workspace</div>',
        unsafe_allow_html=True,
    )
    for page_key, btn_label in workspace_nav_items:
        is_active = st.session_state.active_page == page_key
        if st.button(
            btn_label, key=f"nav_btn_{page_key}",
            type="primary" if is_active else "secondary", use_container_width=True,
        ):
            st.session_state.active_page = page_key
            st.rerun()

    st.markdown(
        '<div class="sidebar-section-label">Utilities</div>',
        unsafe_allow_html=True,
    )
    for page_key, btn_label in utility_nav_items:
        is_active = st.session_state.active_page == page_key
        if st.button(
            btn_label, key=f"nav_btn_{page_key}",
            type="primary" if is_active else "secondary", use_container_width=True,
        ):
            st.session_state.active_page = page_key
            st.rerun()
    st.session_state.plan_tier = "Unlimited"
    with st.expander("⚙️ Crawler Settings", expanded=False):
        delay = st.slider(
            "Request delay (seconds)", min_value=0.05, max_value=5.0,
            value=DEFAULT_DELAY, step=0.05, key="crawler_request_delay",
        )
        use_browser = st.toggle(
            "JavaScript fallback (Playwright)", value=False, key="crawler_use_browser",
        )
        st.toggle(
            "Allow heavy live scraping inside this app", value=False, key="allow_live_scrape",
            help="OFF (recommended): bhaari scraping GitHub Actions karta hai, app sirf database dikhata hai.",
        )
    st.markdown(
        """
        <div class="sidebar-pro-card">
            <div class="sidebar-pro-title">👑 Pro Suite Active</div>
            <div class="sidebar-pro-sub">∞ Unlimited crawler power</div>
            <div class="sidebar-pro-pill">GitHub Cloud Connected</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.caption("© SEO Smart Crawler • Respect robots rules & limits")

if "header_dark_mode" in st.session_state:
    st.session_state.theme_mode = "Dark" if st.session_state.header_dark_mode else "Light"
apply_theme(st.session_state.theme_mode)
render_hero(VERSION, st.session_state.plan_tier)
ui_layout.apply_modern_theme(st.session_state.theme_mode)  # screenshot-style look (CSS only)
ui_extras.apply(st.session_state.theme_mode)  # extra CSS: chips, breadcrumb header, dark-mode fixes

def apply_v23_new_layouts(theme_mode: str):
    """Unified Cosmic Midnight Neon CSS is applied via ui_layout.apply_modern_theme()."""
    return None

apply_v23_new_layouts(st.session_state.theme_mode)
plan_limits = TIER_LIMITS[st.session_state.plan_tier]
page = st.session_state.active_page

# =========================================================
# 18. DASHBOARD HOME (real database + session data; no placeholder metrics)
# =========================================================
if page == "🏠 Dashboard":
    try:
        _dash_counts = db_counts()
    except Exception:
        _dash_counts = {}
    _dash_backlinks = int(_dash_counts.get("backlinks", {}).get("total", 0))
    _dash_domains = int(_dash_counts.get("domains", {}).get("total", 0))
    _dash_emails = int(_dash_counts.get("emails", {}).get("total", 0))
    try:
        _dash_queue = load_queue_df()
        _dash_pending = int(_dash_queue["status"].astype(str).str.lower().eq("pending").sum()) if not _dash_queue.empty and "status" in _dash_queue else 0
    except Exception:
        _dash_queue = pd.DataFrame()
        _dash_pending = 0
    _dash_history = pd.DataFrame(st.session_state.get("scan_history", []))
    _dash_scans = len(_dash_history)
    if not _dash_history.empty and "Status" in _dash_history.columns:
        _ok_scans = int(_dash_history["Status"].astype(str).str.lower().str.contains("complete|success|done").sum())
        _success_rate = round((_ok_scans / max(_dash_scans, 1)) * 100, 1)
        _success_str = f"{_success_rate:.1f}%"
        _success_delta = f"↑ {_ok_scans}/{_dash_scans}"
    else:
        _success_str = "Ready"
        _success_delta = "● Live"

    # Row 1: 4 Glowing Gradient KPI Cards (real DB + session counts)
    ui_layout.render_kpi_cards([
        {"tone": "blue", "icon": "🔗", "value": f"{_dash_backlinks:,}", "label": "Total Backlinks", "delta": "↑ DB Synced"},
        {"tone": "green", "icon": "🌐", "value": f"{_dash_domains:,}", "label": "Domains Found", "delta": "↑ Unique"},
        {"tone": "purple", "icon": "✉️", "value": f"{_dash_emails:,}", "label": "Emails Extracted", "delta": "↑ Verified"},
        {"tone": "amber", "icon": "✔️", "value": _success_str, "label": "Success Rate", "delta": _success_delta},
    ])

    # Row 2: Start Crawling Hero Card + Quick Tools 3x2 Colorful Tiles
    _launch_col, _quick_col = st.columns([1.68, 1.0], gap="medium")
    with _launch_col:
        with st.container(border=True):
            _rocket_col, _form_col = st.columns([0.42, 1.0], gap="medium")
            with _rocket_col:
                ui_layout.render_hero_rocket_svg()
            with _form_col:
                st.markdown(
                    """
                    <div class="section-card-head">
                      <div class="section-card-title-row">
                        <span class="section-card-icon">⚡</span>
                        <div>
                          <div class="section-card-title">Start Crawling</div>
                          <div class="section-card-sub">Enter a website URL and choose your workflow to queue real SEO analysis.</div>
                        </div>
                      </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                with st.form("dashboard_quick_crawl_form", clear_on_submit=True):
                    _u_col, _t_col = st.columns([1.0, 0.36], gap="small")
                    with _u_col:
                        _dash_url = st.text_input(
                            "Website / Category URL",
                            placeholder="https://www.example.com/category/technology/",
                            label_visibility="collapsed",
                        )
                    with _t_col:
                        _dash_test = st.form_submit_button("🔍 Test URL", use_container_width=True)
                    st.markdown('<div style="font-size:12px;font-weight:700;color:#cbd5e1;margin:4px 0 4px 0;">Select Function:</div>', unsafe_allow_html=True)
                    _dash_job = st.radio(
                        "Workflow",
                        ["combined", "backlinks_only", "emails_only", "unique_domains"],
                        format_func=lambda v: {
                            "combined": "Backlinks + Emails",
                            "backlinks_only": "Backlink Extractor",
                            "emails_only": "Email Extractor",
                            "unique_domains": "Unique Domains",
                        }[v],
                        horizontal=True,
                        label_visibility="collapsed",
                    )
                    _dash_submit = st.form_submit_button("🚀 Start Crawling Now →", type="primary", use_container_width=True)
                if _dash_test:
                    _u = _dash_url.strip()
                    if _u and urlparse(_u).scheme in ("http", "https") and urlparse(_u).netloc:
                        st.success(f"Valid URL ready to queue: {_u}")
                    else:
                        st.warning("Please enter a valid http:// or https:// URL.")
                if _dash_submit:
                    if not _dash_url.strip():
                        st.error("Please enter a website URL.")
                    else:
                        try:
                            _added = enqueue_urls(
                                _dash_url.strip(), job_type=_dash_job, extract_emails="Manual",
                                page_from=1, page_to=3, max_pages=DEFAULT_EMAIL_MAX_PAGES,
                                priority_pages=["Home", "About", "Contact", "FAQ"],
                                request_delay=float(delay), use_browser=use_browser,
                            )
                            if _added:
                                st.session_state["crawl_queue_unsynced"] = True
                                _added_rows = load_queue_df()
                                _added_rows = _added_rows[_added_rows["id"].isin(_added)]
                                st.session_state.setdefault("crawl_queue_unsynced_items", []).extend(_added_rows.to_dict("records"))
                                st.success("URL successfully added to the real crawl queue.")
                                st.session_state.active_page = "📋 Crawl Queue"
                                st.rerun()
                            else:
                                st.warning("No valid HTTP/HTTPS URL was found. Please check the URL.")
                        except Exception as _dash_exc:
                            st.error(f"Could not add URL to queue: {str(_dash_exc)[:250]}")

    with _quick_col:
        with st.container(border=True):
            st.markdown(
                """
                <div class="section-card-head">
                  <div class="section-card-title-row">
                    <span class="section-card-icon">🔧</span>
                    <div>
                      <div class="section-card-title">Quick Tools</div>
                      <div class="section-card-sub">Access popular tools instantly</div>
                    </div>
                  </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            _quick_rows = [
                [
                    ("🔗 Backlink Finder", "🔗\nBacklink Extractor", "qt-blue"),
                    ("📧 Email Extraction", "✉️\nEmail Extractor", "qt-green"),
                    ("🧰 Email Filters", "🧰\nEmail Filter", "qt-purple"),
                ],
                [
                    ("🌐 Unique Domain Finder", "🌐\nUnique Domains", "qt-amber"),
                    ("🔑 Keyword Research", "🔑\nKeyword Research", "qt-teal"),
                    ("⚙️ Settings", "⚙️\nSettings", "qt-indigo"),
                ],
            ]
            for _row in _quick_rows:
                _qcols = st.columns(3, gap="small")
                for _qc, (_target, _label, _cls) in zip(_qcols, _row):
                    with _qc:
                        st.markdown(f'<span class="qt-marker {_cls}"></span>', unsafe_allow_html=True)
                        if st.button(_label, key=f"dash_quick_{_target}", use_container_width=True):
                            st.session_state.active_page = _target
                            st.rerun()

    # Row 3: Glowing SEO Analytics Chart + Recent Activity Feed
    _analytics_col, _activity_col = st.columns([1.68, 1.0], gap="medium")
    with _analytics_col:
        with st.container(border=True):
            st.markdown(
                """
                <div class="section-card-head">
                  <div class="section-card-title-row">
                    <span class="section-card-icon">📊</span>
                    <div>
                      <div class="section-card-title">SEO Analytics</div>
                      <div class="section-card-sub">Live database totals &amp; recent scan performance</div>
                    </div>
                  </div>
                  <span class="status-pill status-ready">Last 14 Scans</span>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if not _dash_history.empty and "Timestamp" in _dash_history.columns:
                _chart = _dash_history.copy()
                _chart["Timestamp"] = pd.to_datetime(_chart["Timestamp"], errors="coerce")
                _chart = _chart.dropna(subset=["Timestamp"])
                if not _chart.empty:
                    for _metric_col in ("Primary Metric", "Secondary Metric"):
                        if _metric_col not in _chart.columns:
                            _chart[_metric_col] = 0
                        _chart[_metric_col] = pd.to_numeric(_chart[_metric_col], errors="coerce").fillna(0)
                    _chart["Date"] = _chart["Timestamp"].dt.strftime("%Y-%m-%d")
                    _agg = _chart.groupby("Date", as_index=False)[["Primary Metric", "Secondary Metric"]].sum().tail(14)
                    ui_layout.render_analytics_svg(
                        _agg["Date"].tolist(),
                        _agg["Primary Metric"].tolist(),
                        _agg["Secondary Metric"].tolist(),
                        legend=("Primary Results", "Secondary Results", ""),
                    )
                else:
                    ui_layout.render_analytics_svg(["Backlinks", "Domains", "Emails"], [_dash_backlinks, _dash_domains, _dash_emails], [0, _dash_domains, _dash_emails], legend=("Database Totals", "Unique/Verified", ""))
            else:
                ui_layout.render_analytics_svg(
                    ["Backlinks", "Domains", "Emails", "Scans", "Pending"],
                    [_dash_backlinks, _dash_domains, _dash_emails, _dash_scans, _dash_pending],
                    [0, _dash_domains, _dash_emails, _dash_scans, _dash_pending],
                    legend=("Live DB Totals", "Tracked / Queue", ""),
                )

    with _activity_col:
        with st.container(border=True):
            st.markdown(
                """
                <div class="section-card-head">
                  <div class="section-card-title-row">
                    <span class="section-card-icon">🕒</span>
                    <div>
                      <div class="section-card-title">Recent Activity</div>
                    </div>
                  </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if not _dash_history.empty:
                _act_rows = []
                for _, _r in _dash_history.head(5).iterrows():
                    _tool = str(_r.get("Tool", "Scan"))
                    _target = str(_r.get("Target / Input", ""))[:42]
                    _ts = str(_r.get("Timestamp", ""))
                    if "mail" in _tool.lower():
                        _tone, _ico = "blue", "✉️"
                    elif "backlink" in _tool.lower():
                        _tone, _ico = "green", "🔗"
                    elif "domain" in _tool.lower():
                        _tone, _ico = "purple", "🌐"
                    else:
                        _tone, _ico = "amber", "✓"
                    _act_rows.append({"tone": _tone, "icon": _ico, "text": f"{_tool} — {_target}", "time": _ts[-8:] if len(_ts) >= 8 else _ts})
                ui_layout.render_activity_rows(_act_rows)
            else:
                ui_layout.render_activity_rows([
                    {"tone": "green", "icon": "✓", "text": "System ready — add a URL to start crawling", "time": "Now"},
                    {"tone": "blue", "icon": "🗄️", "text": f"Database loaded: {_dash_backlinks:,} backlinks, {_dash_emails:,} emails", "time": "Synced"},
                    {"tone": "purple", "icon": "📋", "text": f"Crawl Queue: {_dash_pending:,} pending jobs", "time": "Live"},
                ])
            if st.button("View All Activity →", key="dash_view_history", use_container_width=True):
                st.session_state.active_page = "🕒 Scan History"
                st.rerun()

    # Row 4: Bottom Status Strip + GitHub Sync Banner
    ui_layout.render_bottom_status_strip(VERSION, _dash_scans, _dash_pending, st.session_state.get("plan_tier", "Unlimited"))

# =========================================================
# 19. PAGE 1: BACKLINK FINDER
# =========================================================
elif page == "🔗 Backlink Finder":
    ui_layout.render_inner_hero(
        icon="🔗",
        title="Backlink Discovery & Extraction",
        subtitle="Category URL do → tool total pages batayega → pages select karo → sirf asal articles se external backlinks extract karo.",
        eyebrow="BACKLINK ENGINE • CORE TOOL",
        tone="blue",
        badge="● Live Extractor",
    )
    with st.container(border=True):
        st.markdown("### 1. Category URL & Total Pages")
        target_url = st.text_input(
            "Enter Category / Archive URL",
            placeholder="https://example.com/category/technology/",
            key="bf_category_url",
        )
        if st.button("🔎 Detect Total Pages", type="primary", use_container_width=True, key="bf_detect_btn") and _live_scrape_allowed():
            normalized = ensure_url(target_url)
            if not normalized:
                st.error("Please enter a valid category URL.")
            else:
                status = st.status("Detecting pagination...", expanded=True)
                info, err = detect_total_pages(
                    normalized, delay, use_browser,
                    hard_cap=1000, chain_cap=1000,
                    progress_cb=status.write,
                )
                if not info:
                    status.update(label="Detection failed", state="error", expanded=True)
                    st.error(f"Could not load this URL: {err}")
                else:
                    status.update(label=f"Detected {info['total']} page(s)", state="complete", expanded=False)
                    st.session_state.bf_info = info
                    st.session_state.bf_articles_df = None
                    st.session_state.bf_fetch_errors = []
                    st.session_state.bf_editor_ver += 1
        info = st.session_state.bf_info
        if info:
            m1, m2 = st.columns(2)
            total_label = f"{info['total']}" if info["exact"] else f"{info['total']}+"
            m1.metric("Total Pages Detected", total_label)
            m2.metric("Scan Limit", "Unlimited")
            if info["mode"] == "single":
                st.info("Is category me sirf 1 page mila (koi pagination nahi).")
            if not info["exact"]:
                st.warning("Pages 'Next' button follow kar ke gine gaye aur limit tak pohonch gaye.")
            if info.get("load_more") and info["mode"] == "single":
                st.warning("Ye site 'Load More' / infinite scroll use karti hai. Sidebar me 'JavaScript fallback' on karein.")

    info = st.session_state.bf_info
    if info:
        max_scan = max(1, min(info["total"], plan_limits["max_pages"]))
        sig = abs(hash((info["first_url"], info["total"])))
        with st.container(border=True):
            st.markdown("### 2. Kitne Pages Scan Karne Hain?")
            c1, c2 = st.columns(2)
            with c1:
                p_from = st.number_input("From Page #", min_value=1, max_value=max_scan, value=1, key=f"bf_from_{sig}")
            with c2:
                p_to = st.number_input("To Page #", min_value=1, max_value=max_scan, value=min(3, max_scan), key=f"bf_to_{sig}")
            st.write(f"**Selected: Page {int(p_from)} to {int(p_to)} ({max(0, int(p_to) - int(p_from) + 1)} pages)**")
            if st.button("📥 Fetch Articles from These Pages", type="primary", use_container_width=True, key="bf_fetch_btn") and _live_scrape_allowed():
                if p_to < p_from:
                    st.error("'To Page' 'From Page' se chota nahi ho sakta.")
                else:
                    prog = st.progress(1, text="Starting...")
                    status = st.status("Reading category pages and collecting article links...", expanded=True)
                    def _cb(pct, msg):
                        prog.progress(max(1, min(100, pct)), text=msg)
                        status.write(msg)
                    rows, fetch_errors, scanned = collect_articles(
                        info, int(p_from), int(p_to), plan_limits["max_articles"], delay, use_browser, _cb
                    )
                    prog.empty()
                    status.update(label=f"Done: {len(rows)} articles from {scanned} page(s)", state="complete", expanded=False)
                    df = pd.DataFrame(rows, columns=["Page", "Title", "Article URL"])
                    df.insert(0, "Select", True)
                    st.session_state.bf_articles_df = df
                    st.session_state.bf_fetch_errors = fetch_errors
                    st.session_state.bf_editor_ver += 1
                    if df.empty:
                        st.warning("Koi article nahi mila. Check karein ke ye category page public hai, ya 'JavaScript fallback' on karein.")
            for msg in st.session_state.bf_fetch_errors:
                st.caption(f"⚠️ {msg}")

    articles_df = st.session_state.bf_articles_df
    if articles_df is not None and not articles_df.empty:
        with st.container(border=True):
            st.markdown("### 3. Articles Select Karein")
            st.info(f"**{len(articles_df)} articles** mile (sirf asal article cards).")
            b1, b2, _ = st.columns([1, 1, 2])
            if b1.button("✅ Select All", key="bf_select_all", use_container_width=True):
                st.session_state.bf_articles_df["Select"] = True
                st.session_state.bf_editor_ver += 1
                st.rerun()
            if b2.button("⬜ Deselect All", key="bf_deselect_all", use_container_width=True):
                st.session_state.bf_articles_df["Select"] = False
                st.session_state.bf_editor_ver += 1
                st.rerun()
            edited = st.data_editor(
                articles_df,
                key=f"bf_editor_{st.session_state.bf_editor_ver}",
                hide_index=True,
                use_container_width=True,
                disabled=["Page", "Title", "Article URL"],
                height=min(560, 40 + 35 * len(articles_df)),
                column_config={
                    "Select": st.column_config.CheckboxColumn("Select", width="small"),
                    "Page": st.column_config.NumberColumn("Page", width="small"),
                    "Title": st.column_config.TextColumn("Title", width="large"),
                    "Article URL": st.column_config.LinkColumn("Article URL", width="large"),
                },
            )
            selected_urls = edited.loc[edited["Select"].fillna(False).astype(bool), "Article URL"].tolist()
            st.write(f"**Selected Articles: {len(selected_urls)} / {len(articles_df)}**")
            st.markdown("### 4. Backlinks Extract Karein")
            workers = st.slider(
                "Parallel workers",
                1, 12, 1 if use_browser else 6, disabled=use_browser, key="bf_workers",
            )
            if st.button("🔥 Extract Backlinks from Selected Articles", type="primary", use_container_width=True, key="bf_extract_btn") and _live_scrape_allowed():
                if not selected_urls:
                    st.error("Please select at least one article.")
                else:
                    chosen = selected_urls
                    status_box = st.status("Extracting backlinks from article bodies...", expanded=True)
                    progress = st.progress(1, text="Starting crawl...")
                    backlink_rows, error_rows = [], []
                    n_workers = 1 if use_browser else int(workers)
                    with ThreadPoolExecutor(max_workers=n_workers) as pool:
                        futures = {pool.submit(extract_backlinks, a, delay, use_browser): a for a in chosen}
                        for index, fut in enumerate(as_completed(futures), start=1):
                            article = futures[fut]
                            try:
                                links, error = fut.result()
                            except Exception as exc:
                                links, error = [], str(exc)[:200]
                            backlink_rows.extend(links)
                            if error:
                                error_rows.append({"URL": article, "Error": error})
                            msg = f"Scanned {index}/{len(chosen)} articles; {len(backlink_rows)} backlinks found."
                            progress.progress(max(1, int(100 * index / len(chosen))), text=msg)
                            status_box.write(msg)
                    st.session_state.article_df = pd.DataFrame({"Article URL": chosen})
                    st.session_state.backlink_df = pd.DataFrame(backlink_rows, columns=BACKLINK_COLUMNS)
                    st.session_state.backlink_verification_df = None
                    st.session_state.backlink_errors = error_rows
                    status_box.update(label=f"Extraction Complete: {len(backlink_rows)} backlinks found.", state="complete", expanded=False)
                    progress.empty()
                    record_scan_history("Backlink Finder", f"{len(chosen)} articles", len(chosen), len(backlink_rows))
                    st.success(f"Successfully extracted {len(backlink_rows)} backlinks from {len(chosen)} articles.")

    if st.session_state.article_df is not None and st.session_state.backlink_df is not None:
        article_df = st.session_state.article_df
        backlink_df = st.session_state.backlink_df
        st.markdown("### Latest Crawl Results")
        ui_layout.stat_cards([
            ("Articles Scanned", len(article_df), "indigo"),
            ("Total Backlinks Extracted", len(backlink_df), "teal"),
            ("Unique Root Domains", backlink_df["Root Domain"].nunique() if not backlink_df.empty else 0, "amber"),
        ])

        if backlink_df.empty:
            st.info("No external backlinks were found in the article bodies.")
        else:
            with st.container(border=True):
                st.markdown("### 📦 Extracted Backlink URLs")
                f1, f2, f3 = st.columns([1.2, 1.2, 1.6])
                with f1:
                    filter_type = st.multiselect("Filter backlink type", ["DoFollow", "NoFollow"],
                                                 default=["DoFollow", "NoFollow"], key="v13_filter_type")
                with f2:
                    dedup_mode = st.selectbox("Duplicate handling",
                                              ["All Backlink Records", "Unique Backlink URLs Only", "One per Root Domain"],
                                              key="v13_dedup_mode")
                with f3:
                    domain_query = st.text_input("Filter by domain or anchor text",
                                                 placeholder="e.g. example.com or seo guide",
                                                 key="v13_domain_filter").strip().lower()
                base_cols = [c for c in BACKLINK_COLUMNS if c in backlink_df.columns]
                filtered_df = backlink_df[base_cols].copy()
                filtered_df = filtered_df[filtered_df["Type"].isin(filter_type)]
                if domain_query:
                    filtered_df = filtered_df[
                        filtered_df["Backlink URL"].str.lower().str.contains(domain_query, na=False)
                        | filtered_df["Anchor Text"].str.lower().str.contains(domain_query, na=False)
                        | filtered_df["Root Domain"].str.lower().str.contains(domain_query, na=False)
                    ]
                if dedup_mode == "Unique Backlink URLs Only":
                    filtered_df = filtered_df.drop_duplicates(subset=["Backlink URL"])
                elif dedup_mode == "One per Root Domain":
                    filtered_df = filtered_df.drop_duplicates(subset=["Root Domain"])

                st.dataframe(filtered_df, use_container_width=True, hide_index=True)

                render_export_buttons(
                    filtered_df,
                    "extracted_backlink_urls",
                    "Extracted Backlinks",
                    key_prefix="bl_extracted_only",
                    section_label="📦 Export Extracted Backlink URLs (Raw Crawl Data)",
                    box_class="export-box-extracted",
                    btn_labels=(
                        "📊 Export Extracted Excel (.xlsx)",
                        "📝 Export Extracted Notepad (.txt)",
                        "📄 Export Extracted CSV (.csv)",
                    ),
                )
                email_report_panel(filtered_df, "backlink_report", default_filename="extracted_backlinks.xlsx")

                nav_c1, nav_c2 = st.columns(2)
                if nav_c1.button("➡️ Send to Unique Domain Finder", use_container_width=True):
                    st.session_state.active_page = "🌐 Unique Domain Finder"
                    st.rerun()
                if nav_c2.button("📋 Copy All Backlink URLs", use_container_width=True):
                    import streamlit.components.v1 as components
                    copy_text = "\n".join(filtered_df["Backlink URL"].dropna().astype(str))
                    components.html(
                        f"<script>navigator.clipboard.writeText({json.dumps(copy_text)});</script>",
                        height=1,
                    )
                    st.success(f"Copied {len(filtered_df)} backlink URLs.")

            with st.container(border=True):
                st.markdown("### 🛡️ Live Backlink Verification (Live / Broken / Redirect)")
                st.caption("Unique backlink URLs ki HTTP availability verify karein.")
                verify_workers = st.slider("Verification workers", 1, 16, VERIFY_WORKERS_DEFAULT, key="v9_verify_workers")
                if st.button("🛡️ Live Verify Backlinks (Broken / Redirect Check)", type="primary", use_container_width=True, key="v9_verify_btn"):
                    verify_source = backlink_df[base_cols].copy()
                    if verify_source.empty:
                        st.warning("Verify karne ke liye backlinks available nahi hain.")
                    else:
                        verify_status = st.status("Verifying unique backlink URLs...", expanded=True)
                        verify_progress = st.progress(1, text="Starting verification...")
                        verified_df = verify_backlink_dataframe(verify_source, verify_workers)
                        st.session_state.backlink_verification_df = verified_df
                        verify_progress.progress(100, text="Verification completed")
                        verify_status.update(label=f"Verified {verified_df['Backlink URL'].nunique()} unique backlink URLs", state="complete", expanded=False)
                        verify_progress.empty()
                        st.rerun()

                if st.session_state.backlink_verification_df is not None:
                    verified_view = st.session_state.backlink_verification_df.copy()
                    counts = verified_view["Backlink Status"].value_counts()
                    verified_view["Status Pill"] = verified_view.apply(
                        lambda row: (
                            f"🟢 {row['HTTP Status Code']} OK"
                            if row["Backlink Status"] == "Live"
                            else f"🟠 {row['HTTP Status Code']} Redirect"
                            if row["Backlink Status"] == "Redirect"
                            else f"🔴 {row['HTTP Status Code']} Broken"
                            if row["Backlink Status"] == "Broken"
                            else f"⚪ {row['Backlink Status']}"
                        ),
                        axis=1,
                    )
                    ui_layout.status_chips([
                        (f"200 OK: {int(counts.get('Live', 0))}", "green"),
                        (f"301 Redirect: {int(counts.get('Redirect', 0))}", "amber"),
                        (f"404 Broken: {int(counts.get('Broken', 0))}", "red"),
                    ])
                    v1, v2, v3, v4 = st.columns(4)
                    v1.metric("Live", int(counts.get("Live", 0)))
                    v2.metric("Broken", int(counts.get("Broken", 0)))
                    v3.metric("Redirect", int(counts.get("Redirect", 0)))
                    v4.metric("Uncertain", int(sum(v for k, v in counts.items() if k not in {"Live", "Broken", "Redirect"})))
                    st.dataframe(verified_view, use_container_width=True, hide_index=True)

                    render_export_buttons(
                        verified_view,
                        "live_verification_results",
                        "Live Verification Report",
                        key_prefix="v9_verified_only",
                        section_label="🛡️ Export Live Verification Status Report (Live / Broken / Redirect)",
                        box_class="export-box-verified",
                        btn_labels=(
                            "🛡️ Verification Excel (.xlsx)",
                            "📋 Verification Notepad (.txt)",
                            "✅ Verification CSV (.csv)",
                        ),
                    )
                    email_report_panel(verified_view, "verified_backlink_report", default_filename="live_verification_report.xlsx")

        if st.session_state.backlink_errors:
            with st.expander(f"Article Scan Warnings ({len(st.session_state.backlink_errors)})"):
                st.dataframe(pd.DataFrame(st.session_state.backlink_errors), use_container_width=True)

# =========================================================
# 19. PAGE 2: UNIQUE BACKLINK DOMAIN FINDER
# =========================================================
elif page == "🌐 Unique Domain Finder":
    ui_layout.render_inner_hero(
        icon="🌐",
        title="Unique Backlink Domain Finder",
        subtitle="Multiple URLs ko root domain ke hisab se group karein aur unique domains ya duplicate URLs export karein.",
        eyebrow="DOMAIN INTELLIGENCE",
        tone="amber",
        badge="● Root Grouping",
    )
    with st.container(border=True):
        in_tab1, in_tab2, in_tab3 = st.tabs(["✍️ Paste URLs", "📂 Upload CSV / TXT", "🔗 Import from Backlink Finder"])
        candidate_url_items = []
        input_source_label = "Manual Input"
        with in_tab1:
            pasted_urls = st.text_area(
                "Enter backlink URLs (one per line)", height=180,
                placeholder="https://example.com/article-1\nhttps://example.com/category/seo\nhttps://another.com/post",
            )
            if pasted_urls.strip():
                parsed_lines = parse_raw_url_list(pasted_urls.splitlines())
                candidate_url_items = parsed_lines
                input_source_label = f"Pasted ({len(parsed_lines)} URLs)"
        with in_tab2:
            uploaded_domain_file = st.file_uploader(
                "Upload CSV or TXT file containing backlink URLs", type=["csv", "txt"], key="domain_finder_upload",
            )
            if uploaded_domain_file:
                parsed_file_urls = parse_uploaded_urls(uploaded_domain_file)
                candidate_url_items = parsed_file_urls
                input_source_label = f"File: {uploaded_domain_file.name}"
        with in_tab3:
            if st.session_state.backlink_df is not None and not st.session_state.backlink_df.empty:
                bl_df = st.session_state.backlink_df
                st.info(f"{len(bl_df)} extracted backlinks available from the current Backlink Finder session.")
                if st.checkbox("Use backlinks from current Backlink Finder session", value=True):
                    candidate_url_items = bl_df.to_dict(orient="records")
                    input_source_label = f"Session Backlinks ({len(bl_df)})"
            else:
                st.caption("No backlinks extracted yet in Backlink Finder.")
        run_domain_grouping = st.button("🧭 Analyze & Group Unique Domains", type="primary", use_container_width=True)

    if run_domain_grouping:
        if not candidate_url_items:
            st.error("Please provide URLs via paste, file upload, or Backlink Finder session.")
        else:
            unique_df, dup_df, all_df, summary = group_urls_by_root_domain(candidate_url_items)
            st.session_state.unique_domain_df = unique_df
            st.session_state.duplicate_domain_df = dup_df
            st.session_state.all_grouped_domain_df = all_df
            st.session_state.domain_summary = summary
            record_scan_history("Unique Domain Finder", input_source_label, summary["unique_domains"], summary["total_urls"])
            st.success(f"Processed {summary['total_urls']} URLs into {summary['unique_domains']} unique root domains.")

    if st.session_state.unique_domain_df is not None:
        unique_df = st.session_state.unique_domain_df
        dup_df = st.session_state.duplicate_domain_df
        all_df = st.session_state.all_grouped_domain_df
        summary = st.session_state.domain_summary
        ui_layout.stat_cards([
            ("Total URLs Processed", summary["total_urls"], "indigo"),
            ("Unique Root Domains", summary["unique_domains"], "teal"),
            ("Duplicate URLs Removed", summary["duplicate_domain_urls"], "amber"),
        ])
        with st.container(border=True):
            output_mode = st.radio(
                "Select which URL list to display and export:",
                ["Unique Domains Only (1 per Root Domain)", "All Original URLs (Grouped by Root Domain)"],
                horizontal=True,
            )
            search_root = st.text_input("Filter by Root Domain or URL", placeholder="e.g. example.com", key="ud_filter_input").strip().lower()
            if output_mode.startswith("Unique Domains Only"):
                active_view_df = unique_df.copy()
                if search_root and not active_view_df.empty:
                    active_view_df = active_view_df[
                        active_view_df["Root Domain"].str.lower().str.contains(search_root, na=False)
                        | active_view_df["All Matched URLs"].str.lower().str.contains(search_root, na=False)
                    ]
                st.dataframe(active_view_df, use_container_width=True, hide_index=True)
                render_export_buttons(active_view_df, "unique_backlink_domains", "Unique Backlink Domains", key_prefix="ud_unique")
                if st.button(
                    "📋 Copy All Unique Domains",
                    key="ud_copy_all",
                    disabled=active_view_df.empty,
                ):
                    import streamlit.components.v1 as components
                    domain_text = "\n".join(
                        active_view_df["Root Domain"].dropna().astype(str)
                    )
                    components.html(
                        f"<script>navigator.clipboard.writeText({json.dumps(domain_text)});</script>",
                        height=1,
                    )
                    st.success(f"Copied {len(active_view_df)} unique domains.")
                email_report_panel(active_view_df, "unique_domain_email", default_filename="unique_backlink_domains.xlsx")
            else:
                active_view_df = all_df.copy()
                if search_root and not active_view_df.empty:
                    active_view_df = active_view_df[
                        active_view_df["Root Domain"].str.lower().str.contains(search_root, na=False)
                        | active_view_df["Backlink URL"].str.lower().str.contains(search_root, na=False)
                    ]
                st.dataframe(active_view_df, use_container_width=True, hide_index=True)
                render_export_buttons(active_view_df, "all_grouped_backlink_urls", "All Grouped Backlink URLs", key_prefix="ud_all")
                email_report_panel(active_view_df, "all_grouped_domain_email", default_filename="all_grouped_backlink_urls.xlsx")

            if output_mode.startswith("Unique Domains Only") and not active_view_df.empty:
                action_domain = st.selectbox(
                    "Domain actions",
                    active_view_df["Root Domain"].tolist(),
                    key="ud_action_domain",
                )
                action_row = unique_df[unique_df["Root Domain"] == action_domain].iloc[0]
                action_col1, action_col2, action_col3 = st.columns(3)
                if action_col1.button("View URLs", key="ud_view_urls"):
                    st.code(str(action_row["All Matched URLs"]).replace(" | ", "\n"))
                if action_col2.button("Copy Domain", key="ud_copy_domain"):
                    import streamlit.components.v1 as components
                    components.html(
                        f"<script>navigator.clipboard.writeText({json.dumps(action_domain)});</script>",
                        height=1,
                    )
                    st.success(f"Copied {action_domain}.")
                if action_col3.button("Delete Domain", key="ud_delete_domain"):
                    removed_urls = int(action_row["Matched URLs Count"])
                    st.session_state.unique_domain_df = unique_df[
                        unique_df["Root Domain"] != action_domain
                    ].reset_index(drop=True)
                    st.session_state.all_grouped_domain_df = all_df[
                        all_df["Root Domain"] != action_domain
                    ].reset_index(drop=True)
                    st.session_state.duplicate_domain_df = dup_df[
                        dup_df["Root Domain"] != action_domain
                    ].reset_index(drop=True)
                    summary["unique_domains"] = len(st.session_state.unique_domain_df)
                    summary["duplicate_domain_urls"] = len(st.session_state.duplicate_domain_df)
                    summary["total_urls"] = max(0, summary["total_urls"] - removed_urls)
                    st.session_state.domain_summary = summary
                    st.rerun()

            if "Representative URL" in active_view_df.columns and st.button(
                "📨 Send to Email Extraction", type="primary", key="ud_send_email",
            ):
                st.session_state["email_preselected_urls"] = active_view_df[
                    "Representative URL"
                ].dropna().astype(str).tolist()
                st.session_state.active_page = "📧 Email Extraction"
                st.rerun()

# =========================================================
# 19A-2. PAGE: DOMAIN FILTER (Include / Exclude • TLD • Junk)
# =========================================================
elif page == "🧹 Domain Filter":
    ui_layout.render_inner_hero(
        icon="🧹",
        title="Domain Filter",
        subtitle="URLs / domains ki list par <b>Include • Exclude • TLD • Junk</b> rules lagayein. Kept aur Removed (wajah ke saath) dono lists alag export hoti hain.",
        eyebrow="DOMAIN CLEANER • WHITELIST • BLACKLIST",
        tone="amber",
        badge="● Rule Engine",
    )
    with st.container(border=True):
        dfp_tab1, dfp_tab2, dfp_tab3 = st.tabs(["✍️ Paste URLs / Domains", "📂 Upload CSV / TXT", "🔗 Import from Session"])
        dfp_items = []
        dfp_label = "Manual Input"
        with dfp_tab1:
            dfp_pasted = st.text_area(
                "Enter URLs or domains (one per line)", height=180, key="dfp_paste",
                placeholder="https://example.com/post-1\nanother.com\nhttps://blog.facebook.com/page",
            )
            if dfp_pasted.strip():
                dfp_items = parse_raw_url_list(dfp_pasted.splitlines())
                dfp_label = f"Pasted ({len(dfp_items)} URLs)"
        with dfp_tab2:
            dfp_file = st.file_uploader("Upload CSV or TXT file", type=["csv", "txt"], key="dfp_upload")
            if dfp_file:
                dfp_items = parse_uploaded_urls(dfp_file)
                dfp_label = f"File: {dfp_file.name}"
        with dfp_tab3:
            dfp_sources = {}
            _bl = st.session_state.backlink_df
            if _bl is not None and not _bl.empty and "Backlink URL" in _bl.columns:
                dfp_sources["Backlink Finder URLs"] = _bl["Backlink URL"].dropna().astype(str).tolist()
            _ud = st.session_state.unique_domain_df
            if _ud is not None and not _ud.empty and "Representative URL" in _ud.columns:
                dfp_sources["Unique Domain Finder"] = _ud["Representative URL"].dropna().astype(str).tolist()
            _em = st.session_state.email_df
            if _em is not None and not _em.empty and "Website" in _em.columns:
                dfp_sources["Email Extraction websites"] = _em["Website"].dropna().astype(str).tolist()
            if dfp_sources:
                dfp_picked = st.multiselect(
                    "Kaunsi session lists import karni hain?", list(dfp_sources), key="dfp_sources_pick",
                )
                if dfp_picked:
                    merged = []
                    for name in dfp_picked:
                        merged.extend(dfp_sources[name])
                    dfp_items = parse_raw_url_list(merged)
                    dfp_label = "Session: " + ", ".join(dfp_picked)
                    st.info(f"{len(dfp_items)} unique URLs import hongi.")
            else:
                st.caption("Abhi session mein koi list nahi hai — pehle Backlink Finder / Unique Domain Finder / Email Extraction chalayein.")

    _bl_msg = st.session_state.pop("bl_msg", "")
    if _bl_msg:
        st.success(_bl_msg)
    with st.expander(f"🚫 My Blacklist ({len(st.session_state.domain_blacklist)} domains) — apni sites khud blacklist karein", expanded=False):
        st.caption("Yahan add ki gayi sites save rehti hain aur har tool ke Domain Filter panel mein (checkbox on ho to) apply hoti hain. Subdomains bhi cover hoti hain.")
        st.text_area(
            "Blacklist mein add karein (ek line mein ek domain ya URL)", height=100, key="dfp_bl_add",
            placeholder="spam-site.com\nhttps://badblog.net/post",
        )
        st.button("➕ Add to Blacklist", use_container_width=True, key="dfp_bl_add_btn",
                  on_click=bl_cb_add_text, args=("dfp_bl_add",))
        bl_file = st.file_uploader("📥 Ya blacklist file import karein (.txt / .csv)", type=["txt", "csv"], key="dfp_bl_file")
        if bl_file is not None and st.button("📥 Import file to Blacklist", use_container_width=True, key="dfp_bl_import_btn"):
            _imp = parse_domain_list(" ".join(parse_uploaded_urls(bl_file)))
            _n = add_to_blacklist(_imp)
            st.session_state["bl_msg"] = f"✅ File se {_n} naye domain(s) add hue." if _imp else "File mein koi valid domain nahi mila."
            st.rerun()
        _cur_bl = st.session_state.domain_blacklist
        if _cur_bl:
            st.dataframe(pd.DataFrame({"Blacklisted Domain": _cur_bl}), use_container_width=True, hide_index=True, height=220)
            st.multiselect("Hatane ke liye domains select karein", _cur_bl, key="dfp_bl_remove_pick")
            r1, r2, r3 = st.columns(3)
            r1.button("➖ Remove selected", use_container_width=True, key="dfp_bl_remove_btn",
                      on_click=bl_cb_remove_picked, args=("dfp_bl_remove_pick",))
            r2.button("🗑️ Clear entire blacklist", use_container_width=True, key="dfp_bl_clear_btn", on_click=bl_cb_clear)
            r3.download_button("⬇️ Download blacklist (.txt)", "\n".join(_cur_bl).encode("utf-8"),
                               "my_domain_blacklist.txt", "text/plain", use_container_width=True, key="dfp_bl_dl")
        else:
            st.caption("Blacklist abhi khali hai.")

    dfp_cfg = render_domain_filter_panel("dfp", title="🌐 Filter Rules", expanded=True)
    dfp_unique = st.checkbox("Kept list mein ek root domain sirf ek dafa rakho", value=False, key="dfp_unique")

    if st.button("🧹 Apply Domain Filter", type="primary", use_container_width=True, key="dfp_run"):
        if not dfp_items:
            st.error("Pehle URLs paste karein, file upload karein ya session list import karein.")
        elif not dfp_cfg["active"]:
            st.warning("Koi filter rule set nahi hai — Include / Exclude / TLD / Junk mein se kam az kam ek select karein.")
        else:
            dfp_rows, dfp_seen = [], set()
            for u in dfp_items:
                ok, why = domain_filter_check(u, dfp_cfg)
                rd = get_root_domain(u)
                if ok and dfp_unique:
                    if rd in dfp_seen:
                        ok, why = False, "Duplicate root domain"
                    else:
                        dfp_seen.add(rd)
                dfp_rows.append({
                    "URL": u, "Root Domain": rd, "Host": get_host(u),
                    "TLD": rd.split(".", 1)[1] if "." in rd else "",
                    "Status": "Kept" if ok else "Removed",
                    "Reason": "Passed all rules" if ok else why,
                })
            st.session_state.domain_filter_df = pd.DataFrame(dfp_rows)
            st.session_state.domain_filter_label = dfp_label
            _n_kept = sum(1 for r in dfp_rows if r["Status"] == "Kept")
            record_scan_history("Domain Filter", dfp_label, _n_kept, len(dfp_rows) - _n_kept)
            st.success(f"{len(dfp_rows)} URLs process hue — {_n_kept} kept, {len(dfp_rows) - _n_kept} removed.")

    if st.session_state.domain_filter_df is not None:
        dfp_res = st.session_state.domain_filter_df
        dfp_kept = dfp_res[dfp_res["Status"] == "Kept"].drop(columns=["Status", "Reason"]).reset_index(drop=True)
        dfp_removed = dfp_res[dfp_res["Status"] == "Removed"].drop(columns=["Status"]).reset_index(drop=True)
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Total Processed", len(dfp_res))
        m2.metric("✅ Kept", len(dfp_kept))
        m3.metric("🗑️ Removed", len(dfp_removed))
        m4.metric("Kept %", f"{(len(dfp_kept) / len(dfp_res) * 100):.0f}%" if len(dfp_res) else "0%")
        with st.container(border=True):
            with st.expander("🚫 Result se domains seedha My Blacklist mein daalein"):
                st.multiselect(
                    "Root domains select karein (kept list se)", sorted(dfp_kept["Root Domain"].dropna().unique()),
                    key="dfp_quick_pick",
                )
                st.button("🚫 Add selected to My Blacklist", use_container_width=True, key="dfp_quick_btn",
                          on_click=bl_cb_add_picked, args=("dfp_quick_pick",))
            dfp_blk = dfp_removed[dfp_removed["Reason"] == "My blacklist"].reset_index(drop=True)
            tab_kept, tab_rem, tab_blk = st.tabs([
                f"✅ Kept ({len(dfp_kept)})", f"🗑️ Removed ({len(dfp_removed)})", f"🚫 Blacklisted ({len(dfp_blk)})",
            ])
            with tab_kept:
                st.dataframe(dfp_kept, use_container_width=True, hide_index=True)
                render_filtered_list_block(dfp_kept, "dfp_kept", "domain_filter_kept", "Domain Filter - Kept")
                email_report_panel(dfp_kept, "dfp_kept_email", default_filename="domain_filter_kept.xlsx")
            with tab_rem:
                st.caption("Saari hatai gayi sites — WhatsApp / Docs links, junk, TLD, exclude aur blacklist sab, wajah ke saath.")
                if not dfp_removed.empty:
                    with st.expander("Removal reasons summary", expanded=True):
                        _rs = dfp_removed["Reason"].value_counts().rename_axis("Reason").reset_index(name="Count")
                        st.dataframe(_rs, use_container_width=True, hide_index=True)
                st.dataframe(dfp_removed, use_container_width=True, hide_index=True)
                render_filtered_list_block(dfp_removed, "dfp_removed", "domain_filter_removed", "Domain Filter - Removed")
            with tab_blk:
                st.caption("Ye woh sites hain jo aapki saved blacklist ki wajah se nikali gayin.")
                st.dataframe(dfp_blk, use_container_width=True, hide_index=True)
                render_filtered_list_block(dfp_blk, "dfp_blk", "domain_filter_blacklisted", "Domain Filter - Blacklisted")

# =========================================================
# 19B. PAGE: KEYWORD RESEARCH
# =========================================================
elif page == "🔑 Keyword Research":
    ui_layout.render_inner_hero(
        icon="🔑",
        title="Keyword Research & On-Page Analyzer",
        subtitle="Seed keyword se long-tail ideas nikaalein ya kisi page URL se keyword density aur intent analyze karein.",
        eyebrow="KEYWORD & INTENT INTELLIGENCE",
        tone="teal",
        badge="● Live Analyzer",
    )
    with st.container(border=True):
        kw_tab1, kw_tab2 = st.tabs(["💡 Seed Keyword & Autocomplete", "📄 On-Page URL Keyword Extractor"])
        with kw_tab1:
            seed_kw = st.text_input("Enter Seed Keyword", placeholder="e.g. guest post outreach, technical seo audit", key="kw_seed_input")
            max_ideas = st.slider("Max keyword ideas", 10, 80, 35, key="kw_max_ideas")
            if st.button("🚀 Generate Keyword Ideas", type="primary", use_container_width=True, key="kw_seed_btn"):
                if not clean_text(seed_kw):
                    st.error("Please enter a seed keyword.")
                else:
                    with st.spinner("Fetching autocomplete keyword ideas..."):
                        raw_ideas = fetch_autocomplete_keywords(seed_kw, delay=min(0.4, delay))
                    base_seed = clean_text(seed_kw).lower()
                    rows = [{
                        "Keyword / Phrase": base_seed,
                        "Type": "Seed Keyword",
                        "Words": len(base_seed.split()),
                        "Intent": classify_keyword_intent(base_seed),
                        "Trigger Query": base_seed,
                        "Opportunity Score": 90.0,
                    }]
                    for idx, (idea, trig) in enumerate(raw_ideas[: int(max_ideas) - 1], start=2):
                        wc = len(idea.split())
                        rows.append({
                            "Keyword / Phrase": idea,
                            "Type": "Long-Tail (3+ words)" if wc >= 3 else "Short / Mid-Tail",
                            "Words": wc,
                            "Intent": classify_keyword_intent(idea),
                            "Trigger Query": trig,
                            "Opportunity Score": round(max(25.0, min(95.0, 82.0 - idx * 0.8 + (5.0 if wc >= 3 else 0.0))), 1),
                        })
                    kw_df = pd.DataFrame(rows)
                    st.session_state.keyword_df = kw_df
                    st.session_state.keyword_meta = {"mode": "seed", "seed": base_seed}
                    record_scan_history("Keyword Research", base_seed, len(kw_df), len(raw_ideas))
                    st.success(f"Generated {len(kw_df)} keywords for '{base_seed}'.")
        with kw_tab2:
            kw_url = st.text_input("Enter Page / Article URL", placeholder="https://example.com/blog/seo-guide/", key="kw_url_input")
            top_n_kw = st.slider("Top keywords to extract", 10, 60, 25, key="kw_top_n")
            if st.button("🔍 Analyze Page Keywords", type="primary", use_container_width=True, key="kw_url_btn"):
                if not ensure_url(kw_url):
                    st.error("Please enter a valid URL.")
                else:
                    with st.spinner("Analyzing page content..."):
                        rows, err, meta = extract_onpage_keywords(kw_url, delay=delay, use_browser=use_browser, top_n=int(top_n_kw))
                    if err:
                        st.error(f"Could not analyze URL: {err}")
                    else:
                        kw_df = pd.DataFrame(rows)
                        st.session_state.keyword_df = kw_df
                        st.session_state.keyword_meta = {"mode": "onpage", **meta}
                        record_scan_history("Keyword Research", meta.get("url", kw_url), len(kw_df), meta.get("word_count", 0))
                        st.success(f"Extracted {len(kw_df)} on-page keywords.")

    if st.session_state.keyword_df is not None:
        kw_df = st.session_state.keyword_df
        st.dataframe(kw_df, use_container_width=True, hide_index=True)
        render_export_buttons(kw_df, "keyword_research", "Keyword Research Report", key_prefix="kw_exp")
        email_report_panel(kw_df, "kw_report_email", default_filename="keyword_research_report.xlsx")

# =========================================================
# 19C. PAGE: COMPETITOR ANALYSIS
# =========================================================
elif page == "⚔️ Competitor Analysis":
    ui_layout.render_inner_hero(
        icon="⚔️",
        title="Competitor SEO & Backlink Gap Analysis",
        subtitle="Apni website ko competitors ke saath compare karein: On-Page SEO Health Score, content length aur missing backlinks.",
        eyebrow="COMPETITIVE INTELLIGENCE",
        tone="indigo",
        badge="● Comparison Suite",
    )
    with st.container(border=True):
        c_tab1, c_tab2 = st.tabs(["📊 Side-by-Side On-Page & Technical Audit", "🔗 Backlink & Anchor Gap"])
        with c_tab1:
            your_site_input = st.text_input("Your Website / Page URL", placeholder="https://yourwebsite.com", key="comp_your_url")
            comp_urls_input = st.text_area("Competitor URLs (one per line, up to 5)", height=120, placeholder="https://competitor1.com\nhttps://competitor2.com", key="comp_list_urls")
            if st.button("🚀 Run Competitor SEO Audit", type="primary", use_container_width=True, key="comp_audit_btn"):
                your_norm = ensure_url(your_site_input)
                comp_list = parse_raw_url_list(comp_urls_input.splitlines())[:5]
                if not your_norm and not comp_list:
                    st.error("Please enter at least one valid website URL.")
                else:
                    targets = ([("Your Site", your_norm)] if your_norm else []) + [("Competitor", cu) for cu in comp_list]
                    audit_rows = []
                    for role, t_url in targets:
                        res = audit_single_site_seo(t_url, delay=delay, use_browser=use_browser)
                        res["Site Role"] = role
                        cols = ["Site Role"] + [k for k in res.keys() if k != "Site Role"]
                        audit_rows.append({k: res[k] for k in cols})
                    audit_df = pd.DataFrame(audit_rows)
                    st.session_state.comp_audit_df = audit_df
                    record_scan_history("Competitor Analysis", f"{len(audit_rows)} sites audited", len(audit_rows), 0)
                    st.success(f"Completed SEO audit for {len(audit_rows)} site(s).")
        with c_tab2:
            gap_your_dom = st.text_input("Your Root Domain", placeholder="yourwebsite.com", key="gap_your_domain")
            gap_comp_doms = st.text_area("Competitor Root Domains (one per line)", height=110, placeholder="competitor1.com\ncompetitor2.com", key="gap_comp_domains")
            has_bl_data = st.session_state.backlink_df is not None and not st.session_state.backlink_df.empty
            if st.button("🧭 Find Missing Backlink Opportunities", type="primary", use_container_width=True, key="comp_gap_btn"):
                if not has_bl_data:
                    st.error("No backlink dataset found. Run Backlink Finder first.")
                elif not get_root_domain(gap_your_dom) or not gap_comp_doms.strip():
                    st.error("Please enter your domain and at least one competitor domain.")
                else:
                    comp_dom_list = [line.strip() for line in gap_comp_doms.splitlines() if line.strip()]
                    gap_df, anchor_df, gap_sum = analyze_competitor_backlink_gap(gap_your_dom, comp_dom_list, st.session_state.backlink_df)
                    st.session_state.comp_gap_df = gap_df
                    st.session_state.comp_anchor_df = anchor_df
                    st.session_state.comp_gap_summary = gap_sum
                    record_scan_history("Competitor Gap", f"{gap_your_dom} vs {len(comp_dom_list)}", gap_sum["gap_domains"], gap_sum["shared_domains"])
                    st.success(f"Found {gap_sum['gap_domains']} missing referring domain opportunities.")

    if st.session_state.comp_audit_df is not None:
        st.dataframe(st.session_state.comp_audit_df, use_container_width=True, hide_index=True)
        render_export_buttons(st.session_state.comp_audit_df, "competitor_seo_audit", "Competitor SEO Audit", key_prefix="comp_aud")
        email_report_panel(st.session_state.comp_audit_df, "comp_aud_email", default_filename="competitor_seo_audit.xlsx")
    if st.session_state.comp_gap_df is not None and not st.session_state.comp_gap_df.empty:
        st.dataframe(st.session_state.comp_gap_df, use_container_width=True, hide_index=True)
        render_export_buttons(st.session_state.comp_gap_df, "competitor_backlink_gap", "Competitor Backlink Gap", key_prefix="comp_gap")

# =========================================================
# 19D. PAGE: EMAIL EXTRACTION (V2.4 Pro Layout — slow & deep)
# =========================================================
elif page == "📧 Email Extraction":
    ui_layout.render_inner_hero(
        icon="✉️",
        title="Deep Email Extractor & Crawler",
        subtitle="Target URLs se verified email addresses extract karein — <b>Homepage • Contact • Terms • Privacy • About • Advertise</b> pages ek ek karke scan hote hain.",
        eyebrow="EMAIL EXTRACTION • CORE TOOL",
        tone="green",
        badge="● Deep Scanner",
    )

    urls, backlink_map = [], {}
    with st.container(border=True):
        st.markdown("### ⚙️ Deep Email Extraction Settings")

        # Side-by-side layout: Manual URLs (Left) | Upload CSV/TXT + Import from Backlink Finder (Right)
        top_left, top_right = st.columns([1.15, 1])
        with top_left:
            manual_urls = st.text_area(
                "Manual URLs Input (one per line)",
                height=165,
                placeholder="https://example.com\nhttps://example.org\nhttps://technewsblog.com",
                key="email_manual_urls_v24",
            )
            if manual_urls.strip():
                urls = parse_raw_url_list(manual_urls.splitlines())
                backlink_map = {}

        with top_right:
            uploaded_file = st.file_uploader(
                "Upload URL File (CSV / TXT)",
                type=["csv", "txt"],
                key="email_upload",
                help="Supports list of domains, up to 5,000 lines",
            )
            if uploaded_file:
                urls = parse_uploaded_urls(uploaded_file)
                backlink_map = {}
                st.caption(f"✅ {len(urls)} valid unique URLs loaded from file.")

            has_bl_session = st.session_state.backlink_df is not None and not st.session_state.backlink_df.empty
            has_ud_session = st.session_state.unique_domain_df is not None and not st.session_state.unique_domain_df.empty

            imp_c1, imp_c2 = st.columns([1.2, 1])
            with imp_c1:
                use_bl_imp = st.checkbox(
                    "Import from Backlink Finder",
                    value=has_bl_session and not manual_urls.strip() and not uploaded_file,
                    key="em_use_bl",
                )
            with imp_c2:
                use_ud_imp = st.checkbox(
                    "Also Unique Domains",
                    value=False,
                    key="em_use_ud",
                )

            if use_bl_imp and has_bl_session and not manual_urls.strip() and not uploaded_file:
                bl = st.session_state.backlink_df
                for rd, grp in bl.groupby("Root Domain"):
                    site = grp["Backlink URL"].iloc[0]
                    urls.append(site)
                    backlink_map[site] = {
                        "Backlink URL(s)": " | ".join(grp["Backlink URL"].unique()[:20]),
                        "Backlink Count": len(grp),
                        "Source Article URL": " | ".join(grp["Source Article URL"].unique()[:5]),
                    }
                st.caption(f"✓ {bl['Root Domain'].nunique()} Unique Domains Imported from Backlink Finder")
            if use_ud_imp and has_ud_session and not manual_urls.strip() and not uploaded_file:
                src_df = st.session_state.unique_domain_df
                for _, r in src_df.iterrows():
                    site = r["Representative URL"]
                    if site not in urls:
                        urls.append(site)
                    backlink_map[site] = {
                        "Backlink URL(s)": r.get("All Matched URLs", site),
                        "Backlink Count": r.get("Matched URLs Count", 1),
                        "Source Article URL": "",
                    }
                st.caption(f"✓ {len(src_df)} domains available from Unique Domain Finder")

        preselected_urls = st.session_state.get("email_preselected_urls")
        if preselected_urls:
            urls = parse_raw_url_list(preselected_urls)
            backlink_map = {}
            st.info(f"✓ {len(urls)} domains imported from Unique Domain Finder.")

        # Controls Row: Max Pages | Parallel Workers | Keep & Skip Patterns
        o1, o2, o3 = st.columns([0.85, 0.85, 1.6])
        with o1:
            max_pages_site = st.number_input("Max Pages per Site", 5, 80, DEFAULT_EMAIL_MAX_PAGES)
        with o2:
            workers = st.number_input("Parallel Workers", 1, 10, 3, disabled=use_browser)
        with o3:
            keep_tlds = st.multiselect(
                "Keep Email Domains",
                [".com", ".org", ".net", ".edu"],
                default=[".com", ".org", ".net", ".edu"],
                key="email_keep_tlds",
            )

        p1, p2 = st.columns([1.4, 1])
        with p1:
            skip_patterns_text = st.text_input(
                "Skip Email Patterns (comma-separated)",
                value="no-reply, abuse, privacy, spamtrap",
                key="email_skip_patterns",
            )
            skip_patterns = [
                pattern.strip().lower()
                for pattern in re.split(r"[,;\n]+", skip_patterns_text)
                if pattern.strip()
            ]
        with p2:
            priority_pages = st.multiselect(
                "Priority Pages",
                ["Home", "About", "Contact", "FAQ"],
                default=["Home", "About", "Contact", "FAQ"],
                key="email_priority_pages",
            )

        chk1, chk2, chk3 = st.columns([1.3, 1.1, 1.2])
        with chk1:
            scan_contacts = st.checkbox("Deep scan (Contact / Terms / Privacy / About / Advertise)", value=True)
        with chk2:
            dedupe_root = st.checkbox("Ek root domain ko sirf ek dafa scan karo", value=True)
        with chk3:
            proxy_input = st.text_input(
                "Optional Proxy (blank = direct)",
                value="",
                placeholder="http://user:pass@host:port",
                type="password",
                key="email_optional_proxy",
            ).strip()

        pre_domain_cfg = render_domain_filter_panel(
            "em_pre",
            title="🌐 Domain Filter — scan se pehle (junk / unwanted sites skip karo)",
            help_text="Yahan ki settings scan shuru hone se pehle URL list par lagti hain.",
        )

        email_delay = max(float(delay), 0.15)
        st.caption(
            f"⏱️ Request delay: {email_delay:.2f}s (sidebar se change karein). Ek site mein 10–40s lag sakte hain."
        )

        btn_col, prog_col = st.columns([1.15, 2.2])
        with btn_col:
            start_btn = st.button("⚡ Start Deep Email Extraction", type="primary", use_container_width=True)
        with prog_col:
            status_slot = st.empty()

        if start_btn and _live_scrape_allowed():
            if pre_domain_cfg["active"] and urls:
                urls, skipped_by_domain = filter_urls_by_domain(urls, pre_domain_cfg)
                if skipped_by_domain:
                    st.warning(f"🌐 Domain filter ne {len(skipped_by_domain)} site(s) scan se hata di.")
                    with st.expander(f"Skipped sites ({len(skipped_by_domain)})"):
                        st.dataframe(
                            pd.DataFrame(skipped_by_domain, columns=["Website", "Reason"]),
                            use_container_width=True, hide_index=True,
                        )
            if dedupe_root:
                seen, uniq = set(), []
                for u in urls:
                    rd = get_root_domain(u)
                    if rd and rd not in seen:
                        seen.add(rd)
                        uniq.append(u)
                urls = uniq
            if not urls:
                st.error("Please upload a URL file or enter valid URLs.")
            else:
                proxy_url = ""
                if proxy_input:
                    parsed_proxy = urlparse(proxy_input if "://" in proxy_input else "http://" + proxy_input)
                    if parsed_proxy.scheme.lower() not in ("http", "https") or not parsed_proxy.hostname or not parsed_proxy.port:
                        st.error("Invalid proxy. Format: http://username:password@host:port")
                        st.stop()
                    proxy_url = proxy_input if "://" in proxy_input else "http://" + proxy_input

                progress = status_slot.progress(0, text="Crawling status: starting...")
                monitor = st.empty()
                records, t0 = [], time.time()
                worker_lock = threading.Lock()
                worker_status = {site: {"status": "Queued", "current_url": "", "pages": 0, "emails": 0, "error": ""} for site in urls}
                st.session_state.email_worker_status = worker_status

                def _job(site):
                    def _progress(event, payload):
                        with worker_lock:
                            state = worker_status.setdefault(site, {})
                            state["status"] = "Running"
                            state["current_url"] = payload.get("current_url", state.get("current_url", ""))
                            state["pages"] = payload.get("completed", state.get("pages", 0))
                            state["emails"] = payload.get("emails_found", state.get("emails", 0))
                    with worker_lock:
                        worker_status[site]["status"] = "Running"
                    scan = v21_scan_site(
                        site, delay=email_delay, use_browser=use_browser,
                        max_pages=int(max_pages_site), use_contact_pages=scan_contacts,
                        proxy_url=proxy_url, progress_cb=_progress,
                        priority_pages=priority_pages, keep_tlds=keep_tlds,
                        skip_patterns=skip_patterns,
                    )
                    rec = v21_build_record(site, scan, backlink_map.get(site))
                    with worker_lock:
                        worker_status[site]["status"] = "Completed" if not scan.get("errors") else "Completed with errors"
                        worker_status[site]["emails"] = len(scan.get("emails", {}))
                        worker_status[site]["pages"] = len(scan.get("pages", []))
                        worker_status[site]["error"] = " | ".join(scan.get("errors", [])[:2])
                    return rec

                try:
                    n_workers = 1 if use_browser else int(workers)
                    with ThreadPoolExecutor(max_workers=n_workers) as ex:
                        futs = {ex.submit(_job, site): site for site in urls}
                        for i, f in enumerate(as_completed(futs), start=1):
                            site = futs[f]
                            try:
                                records.append(f.result())
                            except Exception as exc:
                                with worker_lock:
                                    worker_status[site].update({"status": "Failed", "error": str(exc)[:180]})
                                records.append(v21_build_record(
                                    site, {"emails": {}, "errors": [str(exc)[:150]], "pages": [], "page_log": [],
                                     "socials": set(), "phones": set(), "title": "", "is_live": False, "kinds": set()},
                                ))
                            pct = int((i / len(urls)) * 100)
                            progress.progress(i / len(urls), text=f"Crawling status: {pct}% ({i}/{len(urls)} Sites Scanned) • {round(time.time() - t0, 1)}s")
                            with worker_lock:
                                snapshot = [{"Website": k, **v} for k, v in worker_status.items()]
                            monitor.dataframe(pd.DataFrame(snapshot), use_container_width=True, hide_index=True)
                finally:
                    st.session_state.email_scan_running = False
                progress.empty()

                result_df = pd.DataFrame(records)
                quality_order = {
                    "A • Same Domain Priority": 0,
                    "B • Same Domain Outreach Role": 1,
                    "C • Same Domain Support": 2,
                    "D • Gmail / Free Mail": 3,
                    "E • Other Domain": 4,
                    "Vendor Site": 5,
                    "—": 6,
                }
                result_df = result_df.sort_values("Quality", key=lambda s: s.map(quality_order)).reset_index(drop=True)
                st.session_state.email_df = result_df
                st.session_state.pop("email_preselected_urls", None)
                total_emails_found = int(result_df["Email Count"].sum()) if not result_df.empty else 0
                record_scan_history("Email Extraction", f"{len(records)} websites", total_emails_found, len(records))
                st.success(f"Completed {len(records)} websites in {round(time.time() - t0, 1)}s — {total_emails_found} emails found.")

    if st.session_state.email_df is not None:
        email_df = st.session_state.email_df
        live_cnt = int((email_df["Site Status"] == "Live").sum())
        dead_cnt = int((email_df["Site Status"] == "Dead").sum())
        ui_layout.stat_cards([
            ("Sites Scanned", f"{len(email_df)}", "indigo", f"{live_cnt} Live • {dead_cnt} Dead"),
            ("Emails Extracted", f"{int(email_df['Email Count'].sum())}", "teal", "Total Discovered"),
            ("Same Domain Emails", f"{int(email_df['Same Domain Count'].sum())}", "green", "Direct / Outreach"),
            ("Free Mail / Other", f"{int(email_df['Free Mail Count'].sum())} / {int(email_df['Other Domain Count'].sum())}", "red", "Gmail & Other"),
        ])

        all_email_addresses = sorted(set(
            address.lower()
            for address in re.findall(
                r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}",
                " ".join(email_df.astype(str).to_numpy().ravel()),
                flags=re.IGNORECASE,
            )
        ))

        with st.container(border=True):
            # Action Header Bar matching mockup
            hdr_title, hdr_search, hdr_copy = st.columns([1.4, 1.4, 0.9])
            with hdr_title:
                st.markdown("### Extracted Emails Results")
            with hdr_search:
                search_q = st.text_input("Search emails, domains, or pages...", "", key="em_search_q", label_visibility="collapsed", placeholder="Search emails, domains, or pages...")
            with hdr_copy:
                if st.button(f"📋 Copy All ({len(all_email_addresses)})", key="email_extraction_copy_all", disabled=not all_email_addresses, use_container_width=True):
                    import streamlit.components.v1 as components
                    components.html(
                        f"<script>navigator.clipboard.writeText({json.dumps(chr(10).join(all_email_addresses))});</script>",
                        height=1,
                    )
                    st.success(f"Copied {len(all_email_addresses)} unique email addresses.")

            with st.expander("🔍 Filter & Sort Options", expanded=False):
                fc1, fc2, fc3 = st.columns(3)
                with fc1:
                    only_with_emails = st.checkbox("Sirf wo sites jahan email mili", value=False, key="em_only_with")
                    only_same = st.checkbox("Sirf Same Domain emails", value=False, key="em_only_same")
                    only_gmail = st.checkbox("Sirf Gmail / Free Mail", value=False, key="em_only_gmail")
                    hide_vendor_sites = st.checkbox("🚫 Vendor sites hide karo", value=False, key="em_hide_vendor")
                with fc2:
                    site_type_filter = st.multiselect("Site Type", sorted(email_df["Site Type"].unique()), key="em_site_type_f")
                    live_status_filter = st.multiselect("Live / Dead Status", sorted(email_df["Site Status"].unique()), key="em_live_f")
                with fc3:
                    sort_col = st.selectbox(
                        "Sort By",
                        ["Quality", "Same Domain Count", "Free Mail Count", "Other Domain Count", "Email Count", "Root Domain"],
                        key="em_sort_col",
                    )
                    sort_dir = st.radio("Order", ["Top to Bottom", "Bottom to Top"], horizontal=True, key="em_sort_dir")
                post_domain_cfg = render_domain_filter_panel("em_post")

            display_email_df = email_df.copy()
            if only_with_emails:
                display_email_df = display_email_df[display_email_df["Email Count"] > 0]
            if only_same:
                display_email_df = display_email_df[display_email_df["Same Domain Count"] > 0]
            if only_gmail:
                display_email_df = display_email_df[display_email_df["Free Mail Count"] > 0]
            if hide_vendor_sites:
                display_email_df = display_email_df[display_email_df["Site Type"] != "Vendor / Guest-Post Site"]
            if site_type_filter:
                display_email_df = display_email_df[display_email_df["Site Type"].isin(site_type_filter)]
            if live_status_filter:
                display_email_df = display_email_df[display_email_df["Site Status"].isin(live_status_filter)]
            display_email_df, _dom_removed = apply_domain_filter_df(display_email_df, post_domain_cfg, ["Root Domain", "Website"])
            if _dom_removed:
                st.caption(f"🌐 Domain filter ne {sum(_dom_removed.values())} site(s) hide ki — {format_filter_reasons(_dom_removed)}")
            if search_q.strip():
                ql = search_q.strip().lower()
                display_email_df = display_email_df[display_email_df.astype(str).apply(lambda r: ql in " ".join(r).lower(), axis=1)]
            if not display_email_df.empty and sort_col in display_email_df.columns:
                display_email_df = display_email_df.sort_values(by=sort_col, ascending=(sort_dir == "Top to Bottom")).reset_index(drop=True)

            st.dataframe(display_email_df, use_container_width=True, hide_index=True)

            render_export_buttons(
                display_email_df, "email_deep_report", "Deep Email Extraction Report",
                key_prefix="em_std", section_label="📊 Export Complete Report", box_class="export-box-extracted",
            )

            outreach_cols = [
                "Website", "Root Domain", "Site Status", "Site Type", "Quality",
                "Best Email", "Best Email Group", "Best Email Method", "Best Email Confidence",
                "Info Emails (Same Domain)", "Admin Emails (Same Domain)", "Sales Emails (Same Domain)",
                "Names Emails (Same Domain)", "Marketing Emails (Same Domain)",
                "Other Role Emails (Same Domain)", "Support Emails (Same Domain)",
                "Gmail / Free Mail Emails", "Other Domain Emails",
                "Email Count", "Hidden / Obfuscated Count", "Pages Covered", "Status",
            ]
            outreach_df = display_email_df[[c for c in outreach_cols if c in display_email_df.columns]].copy()

            st.markdown("### 🎯 Outreach Export (Category-wise columns)")
            st.dataframe(outreach_df, use_container_width=True, hide_index=True)
            render_export_buttons(
                outreach_df, "outreach_emails_categorized", "Outreach Emails (Categorized)",
                key_prefix="em_outreach", section_label="🎯 Export Outreach File", box_class="export-box-outreach",
                btn_labels=("🎯 Outreach Excel (.xlsx)", "📝 Outreach Notepad (.txt)", "🚀 Outreach CSV (.csv)"),
            )
            email_report_panel(outreach_df, "email_report", default_filename="outreach_emails_report.xlsx")

            with st.expander("🔎 Page-by-page scan log"):
                st.dataframe(display_email_df[["Website", "Pages Scanned", "Page Log", "Errors"]].copy(), use_container_width=True, hide_index=True)

# =========================================================
# 19D-1. PAGE: EMAIL FILTERS & MULTI-SELECT ORGANIZER
# =========================================================
elif page == "🧰 Email Filters":
    ui_layout.render_inner_hero(
        icon="🧰",
        title="Email Filters & Contact Filter Matrix",
        subtitle="Extracted emails ko website-wise filter, sort, search aur manually select karein — phir sirf selected emails export / copy karein.",
        eyebrow="SPREADSHEET MATRIX",
        tone="purple",
        badge="● Interactive Grid",
    )

    # Page-level button colours (green primary = Export), like the reference design.
    st.markdown("""<style>
    div[data-testid="stDownloadButton"] button, div[data-testid="stButton"] button[kind="primary"] {
        background: linear-gradient(90deg,#059669,#10b981) !important;
        border-color: #10b981 !important;
        color: #fff !important;
    }
    .st-key-ef_import_box div[data-testid="stExpander"] > details > summary {
        background: linear-gradient(90deg,#059669,#10b981) !important;
        color: #fff !important;
        border-radius: 8px !important;
        border: 1px solid rgba(16,185,129,.45) !important;
    }
    </style>""", unsafe_allow_html=True)

    # ---- Card 1 (LAYOUT ONLY): title + action buttons, then the controls row. ----
    # The action buttons are rendered into _ef_btn_* further below, where the selection data exists.
    with st.container(border=True):
        _ef_title_col, _ef_actions_col = st.columns([1.1, 1.9])
        with _ef_title_col:
            st.markdown('<div class="ef-card-title">Email Filters &amp; Interactive Spreadsheet</div>', unsafe_allow_html=True)
        with _ef_actions_col:
            _ef_btn_export, _ef_btn_copy, _ef_btn_clear = st.columns([1.3, 1.1, 1])
        st.divider()
        _ef_ctl_import, _ef_ctl_sort, _ef_ctl_search = st.columns([1.1, 1, 1.4])
        with _ef_ctl_import:
            st.markdown('<div class="ef-label">Import File</div>', unsafe_allow_html=True)
            with st.container(key="ef_import_box"):
                # Optional import: the same table can be brought back into Email Filters later.
                with st.expander("📥 Import Excel / CSV File", expanded=False):
                    imported_file = st.file_uploader(
                        "Previously exported Email Filter file upload karein",
                        type=["xlsx", "csv"],
                        key="email_filter_import_file",
                    )
                    if imported_file is not None:
                        try:
                            if imported_file.name.lower().endswith(".csv"):
                                imported_df = pd.read_csv(imported_file)
                            else:
                                imported_df = pd.read_excel(imported_file)
                            st.session_state["email_filter_imported_df"] = imported_df
                            st.success(f"Imported {len(imported_df)} rows from {imported_file.name}")
                        except Exception as exc:
                            st.error(f"Import failed: {exc}")
        _ef_domain_slot = st.container()

    source_email_df = st.session_state.get("email_filter_imported_df")
    if source_email_df is None or source_email_df.empty:
        source_email_df = st.session_state.get("email_df")

    if source_email_df is None or source_email_df.empty:
        st.info("Pehle 📧 Email Extraction page par scan complete karein, ya upar se previously exported Excel/CSV import karein.")
    else:
        # Keep the category order stable. Marketing is intentionally included in
        # the same selectable/high-priority flow as the other outreach roles.
        category_order = ["Info", "Admin", "Sales", "Marketing", "Names", "Support", "Other"]
        category_priority = {cat: i for i, cat in enumerate(category_order)}

        def _split_emails(value):
            if value is None or (isinstance(value, float) and pd.isna(value)):
                return []
            text = str(value).strip()
            if not text:
                return []
            # Extraction reports use comma-separated cells; tolerate semicolon/newline exports too.
            parts = re.split(r"[,;\n]+", text)
            return list(dict.fromkeys(x.strip().lower() for x in parts if "@" in x and x.strip()))

        def _email_filter_category(email_address, site_root):
            try:
                local, email_domain = str(email_address).strip().lower().split("@", 1)
            except ValueError:
                return None
            if site_root and get_root_domain(email_domain) != site_root:
                return None
            local_base = local.split("+", 1)[0]
            tokens = [x for x in re.split(r"[._-]+", local_base) if x]
            first = tokens[0] if tokens else local_base
            joined = re.sub(r"[^a-z]", "", local_base)

            excluded_aliases = {
                "billing", "billings", "invoice", "invoices", "payment", "payments",
                "privacy", "dpo", "dataprotection", "dataprotectionofficer",
            }
            if first in excluded_aliases or joined in excluded_aliases:
                return None

            role_patterns = [
                ("Info", ("info", "information")),
                ("Admin", ("admin", "administrator")),
                ("Sales", ("sales", "sale")),
                ("Marketing", ("marketing", "mktg", "ads", "advertising", "advertise", "partnerships", "partner")),
                ("Support", ("support", "help", "helpdesk", "service")),
                ("Other", ("contact", "contacts", "enquiry", "enquiries", "inquiry", "inquiries", "editorial", "editor", "editors")),
            ]
            for role, aliases in role_patterns:
                if first in aliases or joined in aliases:
                    return role
            if v21_classify(email_address, site_root)[0] == "Names":
                return "Names"
            return None

        def _social_values(row):
            value = row.get("Social Profiles", "")
            if isinstance(value, str):
                return [x.strip() for x in value.split("|") if x.strip()]
            return []

        # Build one record per website. This keeps all categories from the same URL
        # on the same row, instead of flattening every email into separate rows.
        site_records = []
        for _, source_row in source_email_df.iterrows():
            website = str(source_row.get("Website", source_row.get("Website URL", ""))).strip()
            root_domain = str(source_row.get("Root Domain", "")).strip().lower() or get_root_domain(website)
            if not website:
                continue

            categories = {cat: [] for cat in category_order}
            raw_source_map = source_row.get("Same Domain Email Sources", "")
            source_map = {}
            if isinstance(raw_source_map, str) and raw_source_map.strip():
                try:
                    parsed_map = json.loads(raw_source_map)
                    if isinstance(parsed_map, dict):
                        source_map = {str(k).lower(): str(v) for k, v in parsed_map.items()}
                except (ValueError, TypeError):
                    source_map = {}

            # Prefer the explicit category columns generated by Email Extraction.
            col_map = {
                "Info": "Info Emails (Same Domain)",
                "Admin": "Admin Emails (Same Domain)",
                "Sales": "Sales Emails (Same Domain)",
                "Marketing": "Marketing Emails (Same Domain)",
                "Names": "Names Emails (Same Domain)",
                "Other": "Other Role Emails (Same Domain)",
                "Support": "Support Emails (Same Domain)",
            }
            for cat, col in col_map.items():
                for email_address in _split_emails(source_row.get(col, "")):
                    if email_address not in categories[cat]:
                        categories[cat].append(email_address)

            # Fallback for imported/custom files that only have an all-emails column.
            if not any(categories.values()):
                for email_address in _split_emails(source_row.get("Same Domain Emails (All)", "")):
                    cat = _email_filter_category(email_address, root_domain)
                    if cat and email_address not in categories[cat]:
                        categories[cat].append(email_address)

            # Best Email may not exist in the category columns in an older export.
            best_email = str(source_row.get("Best Email", "")).strip().lower()
            if best_email and "@" in best_email and not any(best_email in vals for vals in categories.values()):
                cat = _email_filter_category(best_email, root_domain)
                if cat:
                    categories[cat].insert(0, best_email)

            if not any(categories.values()):
                continue

            # Keep only unique emails across categories.
            seen = set()
            for cat in category_order:
                clean = []
                for email_address in categories[cat]:
                    if email_address not in seen:
                        clean.append(email_address)
                        seen.add(email_address)
                categories[cat] = clean

            site_records.append({
                "Website URL": website,
                "Site Type": str(source_row.get("Site Type", "Genuine Site")),
                "Best Email": best_email,
                "Best Email Source": str(source_row.get("Best Email Found On", "")),
                "Social Media Accounts": _social_values(source_row),
                "categories": categories,
                "source_map": source_map,
            })

        if not site_records:
            st.warning("Current/imported results mein selectable same-domain emails nahi milin. Billing, Privacy aur DPO addresses intentionally excluded hain.")
        else:
            # Selection is persisted per website, so sorting/filtering never loses manual choices.
            selection_state = st.session_state.setdefault("email_filter_site_selected", {})
            if not isinstance(selection_state, dict):
                selection_state = {}
                st.session_state["email_filter_site_selected"] = selection_state

            def _site_key(rec):
                return rec["Website URL"].strip().lower()

            def _selected_for_site(rec):
                vals = selection_state.get(_site_key(rec), [])
                valid = {e for cat in category_order for e in rec["categories"].get(cat, [])}
                return [e for e in vals if e in valid]

            def _toggle_site_email(rec, email_address):
                key = _site_key(rec)
                current = _selected_for_site(rec)
                if email_address in current:
                    current = [x for x in current if x != email_address]
                else:
                    current.append(email_address)
                selection_state[key] = current
                st.session_state["email_filter_site_selected"] = selection_state

            def _toggle_site_row(rec, row_emails):
                key = _site_key(rec)
                available = [email_address for email_address, _category in row_emails]
                current = _selected_for_site(rec)
                if available and all(email_address in current for email_address in available):
                    current = [email_address for email_address in current if email_address not in available]
                else:
                    current = list(dict.fromkeys(current + available))
                selection_state[key] = current
                st.session_state["email_filter_site_selected"] = selection_state

            # Sorting: selected category rows first; all other row information moves with the row.
            sort_options = ["Default Order", "Info", "Admin", "Sales", "Marketing", "Names", "Support", "Other", "Best Email"]
            with _ef_ctl_sort:
                sort_choice = st.selectbox(
                    "Default Sort Order",
                    sort_options,
                    help="Category select karne par us category wali websites complete row ke saath top par aa jayengi.",
                    key="email_filter_sort_choice",
                )
                sort_desc = st.checkbox("Descending order", value=False, key="email_filter_sort_desc")
            with _ef_ctl_search:
                search_text = st.text_input(
                    "Search Email or Website...",
                    placeholder="e.g. @techcorp.com, info@",
                    key="email_filter_search_text",
                )
            with _ef_domain_slot:
                ef_domain_cfg = render_domain_filter_panel("ef")

            def _sort_key(rec):
                if sort_choice == "Default Order":
                    return (0,)
                if sort_choice == "Best Email":
                    return (0 if rec["Best Email"] else 1, rec["Best Email"] or "")
                count = len(rec["categories"].get(sort_choice, []))
                return (-count if not sort_desc else count, rec["Website URL"].lower())

            visible_records = site_records[:]
            if search_text.strip():
                q = search_text.strip().lower()
                visible_records = [
                    rec for rec in visible_records
                    if q in rec["Website URL"].lower()
                    or q in rec["Best Email"].lower()
                    or any(q in e for cat in category_order for e in rec["categories"].get(cat, []))
                ]
            if ef_domain_cfg["active"]:
                _kept_records, _ef_reasons = [], Counter()
                for rec in visible_records:
                    _ok, _why = domain_filter_check(rec["Website URL"], ef_domain_cfg)
                    if _ok:
                        _kept_records.append(rec)
                    else:
                        _ef_reasons[_why] += 1
                visible_records = _kept_records
                if _ef_reasons:
                    st.caption(f"🌐 Domain filter ne {sum(_ef_reasons.values())} website(s) hide ki — {format_filter_reasons(_ef_reasons)}")
            if sort_choice != "Default Order":
                visible_records.sort(key=_sort_key)

            total_selected = sum(len(_selected_for_site(rec)) for rec in site_records)
            selected_rows = sum(bool(_selected_for_site(rec)) for rec in site_records)
            # Summary chips (display only — computed from the same records).
            _ef_cat_counts = {
                cat: sum(len(rec["categories"].get(cat, [])) for rec in visible_records)
                for cat in category_order
            }
            with st.container(border=True):
                ui_extras.metric_chips(
                    [
                        ("✉️ Total Emails", sum(_ef_cat_counts.values()), "blue"),
                        ("🌐 Websites", len(visible_records), "teal"),
                    ]
                    + [(cat, _ef_cat_counts[cat], ui_extras.CATEGORY_COLORS.get(cat, "slate")) for cat in category_order]
                    + [("✅ Active Selection", f"{selected_rows} rows · {total_selected} emails", "green")]
                )

            # -------------------------------------------------------------
            # SPREADSHEET — TRUE GRID / ROW CLICK SELECTION (shown inline on the page)
            # -------------------------------------------------------------
            def _open_email_filter_spreadsheet():
                """Excel-style compact grid.

                The email itself is the selection target.  A click on an email
                cell toggles that exact email for that exact website row.
                Selected email cells are rendered green after the rerun.
                """
                import html as _html

                # Build each row from ONLY that row's emails.  Empty category
                # gaps are removed; row 2 emails can never move into row 1.
                row_email_lists = []
                max_email_slots = 0
                for rec in visible_records:
                    row_emails = []
                    seen_row = set()
                    for cat in category_order:
                        for email_address in rec["categories"].get(cat, []):
                            if email_address not in seen_row:
                                seen_row.add(email_address)
                                row_emails.append((email_address, cat))
                    row_email_lists.append(row_emails)
                    max_email_slots = max(max_email_slots, len(row_emails))

                st.caption(
                    f"{len(visible_records)} websites • {total_selected} selected emails • "
                    "Kisi bhi row par click karein. Soft green = selected • dobara click = unselect."
                )

                if not max_email_slots:
                    st.info("Is spreadsheet mein koi email available nahi hai.")
                else:
                    # Dataframe columns are deliberately semantic so Streamlit
                    # sizes them according to content instead of forcing every
                    # column to the same width.
                    sheet_rows = []
                    cell_lookup = {}
                    for row_idx, (rec, row_emails) in enumerate(zip(visible_records, row_email_lists)):
                        selected_now = _selected_for_site(rec)
                        row_data = {
                            "#": row_idx + 1,
                            "Selected": bool(selected_now),
                            "Website": rec["Website URL"],
                            "Best Email": rec["Best Email"] or "",
                            "Type": "",
                            "Group": "",
                            "Source": rec["Best Email Source"] or "",
                        }
                        if rec["Best Email"]:
                            for cat in category_order:
                                if rec["Best Email"] in rec["categories"].get(cat, []):
                                    row_data["Type"] = cat
                                    row_data["Group"] = "Same Domain"
                                    break
                            # Best Email is also a real selectable email cell.
                            cell_lookup[f"{row_idx}:Best Email"] = {
                                "email": rec["Best Email"],
                                "rec": rec,
                            }

                        for slot in range(max_email_slots):
                            col_name = f"Email {slot + 1}"
                            row_data[col_name] = row_emails[slot][0] if slot < len(row_emails) else ""
                            if slot < len(row_emails):
                                cell_lookup[f"{row_idx}:{col_name}"] = {
                                    "email": row_emails[slot][0],
                                    "rec": rec,
                                }

                        # Keep Selected Emails in ONE column, but each selected
                        # address gets its own line so selections remain distinct.
                        row_data["Selected Emails"] = "\n".join(selected_now) if selected_now else ""
                        sheet_rows.append(row_data)

                    sheet_df = pd.DataFrame(sheet_rows)

                    # Highlight selected email cells blue.  This is persistent
                    # because the selection is stored in session_state.
                    def _style_selected_cells(styler):
                        for row_idx, row_emails in enumerate(row_email_lists):
                            selected_set = set(_selected_for_site(visible_records[row_idx]))
                            if selected_set:
                                styler.set_properties(
                                    subset=pd.IndexSlice[[row_idx], :],
                                    **{
                                        "background-color": "#ecfdf5",
                                        "color": "#065f46",
                                        "border-left": "4px solid #10b981",
                                    },
                                )
                            for slot, (email_address, _cat) in enumerate(row_emails, start=1):
                                col_name = f"Email {slot}"
                                if email_address in selected_set and col_name in sheet_df.columns:
                                    try:
                                        styler.set_properties(
                                            subset=pd.IndexSlice[[row_idx], [col_name]],
                                            **{
                                                "background-color": "#a7f3d0",
                                                "color": "#064e3b",
                                                "font-weight": "700",
                                            },
                                        )
                                    except Exception:
                                        pass
                            # Give Selected Emails a very light blue visual cue.
                            if selected_set and "Selected Emails" in sheet_df.columns:
                                try:
                                    styler.set_properties(
                                        subset=pd.IndexSlice[[row_idx], ["Selected Emails"]],
                                        **{
                                            "background-color": "#e9f8ed",
                                            "font-weight": "700",
                                        },
                                    )
                                except Exception:
                                    pass
                        return styler

                    # Colour-coded "Role / Type" badges (display only).
                    def _style_type_badges(styler):
                        for _bi in range(len(sheet_df)):
                            _colors = ui_extras.CATEGORY_BADGES.get(str(sheet_df.at[_bi, "Type"]))
                            if _colors:
                                try:
                                    styler.set_properties(
                                        subset=pd.IndexSlice[[_bi], ["Type"]],
                                        **{"background-color": _colors[0], "color": _colors[1], "font-weight": "700"},
                                    )
                                except Exception:
                                    pass
                        return styler

                    styled_sheet = sheet_df.style.pipe(_style_selected_cells).pipe(_style_type_badges)

                    # Variable-width, spreadsheet-like column configuration.
                    column_config = {
                        "#": st.column_config.NumberColumn("Row #", width="small", format="%d"),
                        "Selected": st.column_config.CheckboxColumn("Selected", width="small"),
                        "Website": st.column_config.TextColumn("Website Domain", width="large"),
                        "Best Email": st.column_config.TextColumn("Primary Email", width="large"),
                        "Type": st.column_config.TextColumn("Role / Type", width="small"),
                        "Group": st.column_config.TextColumn("Group", width="small"),
                        "Source": st.column_config.TextColumn("Extraction Source", width="medium"),
                        "Selected Emails": st.column_config.TextColumn("Selected Emails", width="large"),
                    }
                    for slot in range(max_email_slots):
                        column_config[f"Email {slot + 1}"] = st.column_config.TextColumn(
                            f"Email {slot + 1}", width="medium"
                        )

                    # Native dataframe selection = direct click on the actual
                    # email cell.  IMPORTANT: give every render a fresh widget key
                    # after a click.  This prevents Streamlit from keeping the old
                    # cell selection and allows continuous clicking, including
                    # clicking the same email again to unselect it.
                    grid_nonce = int(st.session_state.get("email_filter_grid_nonce", 0))
                    grid_key = f"email_filter_native_spreadsheet_{grid_nonce}"
                    # Display order like the reference design ("Group" is a constant label, so it is hidden).
                    _ef_column_order = (
                        ["Selected", "#", "Website", "Best Email", "Type", "Source"]
                        + [f"Email {_n + 1}" for _n in range(max_email_slots)]
                        + ["Selected Emails"]
                    )
                    event = st.dataframe(
                        styled_sheet,
                        column_config=column_config,
                        column_order=_ef_column_order,
                        hide_index=True,
                        use_container_width=True,
                        height=560,
                        on_select="rerun",
                        selection_mode="single-row",
                        key=grid_key,
                    )

                    selection = getattr(event, "selection", None)
                    if selection is None and isinstance(event, dict):
                        selection = event.get("selection", event)
                    rows = getattr(selection, "rows", None) if selection is not None else None
                    if rows is None and isinstance(selection, dict):
                        rows = selection.get("rows", [])
                    if rows:
                        try:
                            selected_row = int(rows[0])
                        except (TypeError, ValueError):
                            selected_row = -1
                        if 0 <= selected_row < len(visible_records):
                            _toggle_site_row(
                                visible_records[selected_row],
                                row_email_lists[selected_row],
                            )
                            st.session_state["email_filter_grid_nonce"] = grid_nonce + 1
                            st.rerun()

                    def _get_selected_cells(_event):
                        """Read dataframe selection across Streamlit API variants."""
                        try:
                            selection = getattr(_event, "selection", None)
                        except Exception:
                            selection = None
                        if selection is None and isinstance(_event, dict):
                            selection = _event.get("selection", _event)

                        cells = None
                        if selection is not None:
                            try:
                                cells = getattr(selection, "cells", None)
                            except Exception:
                                cells = None
                            if cells is None and isinstance(selection, dict):
                                cells = selection.get("cells", [])
                        return list(cells or [])

                    def _cell_to_hit(cell):
                        # Newer Streamlit versions may return a dict/object with
                        # row + column_name/column; older versions may return
                        # a string such as "3:Email 2".
                        row_i = None
                        col_name = None
                        if isinstance(cell, dict):
                            row_i = cell.get("row")
                            col_name = cell.get("column_name") or cell.get("columnName")
                            if col_name is None and cell.get("column") is not None:
                                # Streamlit versions differ: `column` may be the
                                # actual column name ("Email 1") or a numeric index.
                                raw_col = cell.get("column")
                                if isinstance(raw_col, str) and raw_col in sheet_df.columns:
                                    col_name = raw_col
                                else:
                                    try:
                                        c_i = int(raw_col)
                                        all_cols = list(sheet_df.columns)
                                        if 0 <= c_i < len(all_cols):
                                            col_name = all_cols[c_i]
                                    except Exception:
                                        pass
                        else:
                            try:
                                row_i = getattr(cell, "row", None)
                                col_name = (
                                    getattr(cell, "column_name", None)
                                    or getattr(cell, "columnName", None)
                                    or getattr(cell, "column", None)
                                )
                                if isinstance(col_name, int):
                                    all_cols = list(sheet_df.columns)
                                    if 0 <= col_name < len(all_cols):
                                        col_name = all_cols[col_name]
                            except Exception:
                                pass
                            if row_i is None or col_name is None:
                                coord = str(cell)
                                if ":" in coord:
                                    left, right = coord.split(":", 1)
                                    try:
                                        row_i = int(left)
                                    except Exception:
                                        row_i = None
                                    try:
                                        col_i = int(right)
                                        all_cols = list(sheet_df.columns)
                                        if 0 <= col_i < len(all_cols):
                                            col_name = all_cols[col_i]
                                    except Exception:
                                        col_name = right.strip()

                        if row_i is None or col_name is None:
                            return None
                        try:
                            row_i = int(row_i)
                        except Exception:
                            return None
                        return cell_lookup.get(f"{row_i}:{col_name}")

                    selected_cells = _get_selected_cells(event)
                    if selected_cells:
                        hit = _cell_to_hit(selected_cells[0])
                        if hit and hit.get("email"):
                            _toggle_site_email(hit["rec"], hit["email"])
                            # Fresh widget key on the next rerun = no stale pink
                            # selection overlay and the user can immediately click
                            # another email (or the same one to unselect).
                            st.session_state["email_filter_grid_nonce"] = grid_nonce + 1
                            st.rerun()

                st.caption(
                    "↔ Left/right scroll • ↕ Up/down scroll • kisi bhi row par click = select/unselect. "
                    "Selected rows green highlight hoti hain."
                )

            # Table card: the spreadsheet is rendered inline (no popup), with a footer summary bar.
            with st.container(border=True):
                _open_email_filter_spreadsheet()
                from html import escape as _ef_escape
                _ef_sel_all = list(dict.fromkeys(e for _rec in site_records for e in _selected_for_site(_rec)))
                _ef_preview = ", ".join(_ef_sel_all[:3]) + (f" +{len(_ef_sel_all) - 3} more" if len(_ef_sel_all) > 3 else "")
                st.markdown(
                    f'<div class="ef-foot"><span>Showing {len(visible_records)} of {len(site_records)} websites</span>'
                    f'<span>{selected_rows} rows selected{(" (" + _ef_escape(_ef_preview) + ")") if _ef_preview else ""}</span></div>',
                    unsafe_allow_html=True,
                )

            # Selected output: one row per website, with Selected Email 1/2/3... in adjacent columns.
            selected_export_rows = []
            max_selected = 0
            for rec in site_records:
                selected = _selected_for_site(rec)
                if not selected:
                    continue
                max_selected = max(max_selected, len(selected))
                out = {
                    "Website URL": rec["Website URL"],
                    "Site Type": rec["Site Type"],
                    "Best Email": rec["Best Email"],
                    "Best Email Source": rec["Best Email Source"],
                    "Social Media Accounts": " | ".join(rec["Social Media Accounts"]),
                }
                for n, email_address in enumerate(selected, start=1):
                    out[f"Selected Email {n}"] = email_address
                    cat = next((c for c in category_order if email_address in rec["categories"].get(c, [])), "")
                    out[f"Selected Email {n} Type"] = cat
                selected_export_rows.append(out)

            st.markdown('<div class="ef-card-title" style="margin:10px 0 6px 0;">🎯 Selected Emails — Final Output</div>', unsafe_allow_html=True)
            if selected_export_rows:
                selected_export_df = pd.DataFrame(selected_export_rows)
                # Ensure all Selected Email N columns exist for a consistent Excel layout.
                for n in range(1, max_selected + 1):
                    if f"Selected Email {n}" not in selected_export_df.columns:
                        selected_export_df[f"Selected Email {n}"] = ""
                    if f"Selected Email {n} Type" not in selected_export_df.columns:
                        selected_export_df[f"Selected Email {n} Type"] = ""

                base_cols = ["Website URL", "Site Type", "Best Email", "Best Email Source", "Social Media Accounts"]
                dynamic_cols = []
                for n in range(1, max_selected + 1):
                    dynamic_cols.extend([f"Selected Email {n}", f"Selected Email {n} Type"])
                selected_export_df = selected_export_df[base_cols + dynamic_cols]
                st.dataframe(selected_export_df, use_container_width=True, hide_index=True)

                selected_only = []
                for rec in site_records:
                    selected_only.extend(_selected_for_site(rec))
                selected_only = list(dict.fromkeys(selected_only))
                selected_text = "\n".join(selected_only)

                exp2, exp3, _exp_pad = st.columns([1, 1, 2])
                with _ef_btn_export:
                    st.download_button(
                        f"📊 Export Selected ({total_selected})",
                        data=dataframe_to_excel(selected_export_df, "Selected Emails"),
                        file_name="selected_email_filter.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        use_container_width=True,
                        type="primary",
                        key="email_filter_selected_xlsx_v2",
                    )
                with exp2:
                    st.download_button(
                        "📝 Download Selected Emails (.txt)",
                        data=selected_text.encode("utf-8"),
                        file_name="selected_emails.txt",
                        mime="text/plain",
                        use_container_width=True,
                        type="primary",
                        key="email_filter_selected_txt_v2",
                    )
                with exp3:
                    st.download_button(
                        "📋 Download Selected CSV",
                        data=selected_export_df.to_csv(index=False).encode("utf-8-sig"),
                        file_name="selected_email_filter.csv",
                        mime="text/csv",
                        use_container_width=True,
                        type="primary",
                        key="email_filter_selected_csv_v2",
                    )
                with _ef_btn_copy:
                    if st.button(f"📋 Copy Selected ({len(selected_only)})", use_container_width=True, key="email_filter_copy_selected"):
                        import streamlit.components.v1 as components
                        components.html(
                            f"<script>navigator.clipboard.writeText({json.dumps(selected_text)});</script>",
                            height=1,
                        )
                        st.success(f"Copied {len(selected_only)} selected email addresses.")
                with _ef_btn_clear:
                    if st.button("🗑️ Clear Selection", use_container_width=True, key="email_filter_clear_all_v2"):
                        st.session_state["email_filter_site_selected"] = {}
                        st.rerun()

                st.caption(f"Footer summary: {selected_rows} rows selected · {total_selected} emails selected.")
                st.caption("TXT download mein sirf selected email addresses hain — URL, Site Type, Best Email ya koi aur material شامل نہیں ہے۔")
            else:
                st.info("Abhi koi email select nahi ki gayi. Upar table mein kisi bhi row par click karein.")
                with _ef_btn_export:
                    st.button("📊 Export Selected (0)", disabled=True, type="primary", use_container_width=True, key="email_filter_export_off")
                with _ef_btn_copy:
                    st.button("📋 Copy Selected (0)", disabled=True, use_container_width=True, key="email_filter_copy_off")
                with _ef_btn_clear:
                    st.button("🗑️ Clear Selection", disabled=True, use_container_width=True, key="email_filter_clear_off")

# =========================================================
# 19E. PAGE: PROFESSIONAL TOXIC BACKLINK AUDIT & DA/PA (V18.0)
# =========================================================
elif page == "🛡️ Toxic Backlink Audit":
    ui_layout.render_inner_hero(
        icon="🛡️",
        title="Toxic Backlink Risk, DA/PA & Spam Score Audit",
        subtitle="Live crawl + multi-signal toxicity calibration: <b>URL, Title, Anchor Text, Spam Score %, DA, PA, Link Type</b> aur Google Disavow file.",
        eyebrow="MOZ / AHREFS / SEMRUSH GRADE AUDIT",
        tone="red",
        badge="● Risk Scanner",
    )
    with st.container(border=True):
        tox_tab1, tox_tab2, tox_tab3 = st.tabs(["✍️ Paste Backlink URLs", "📂 Upload CSV / TXT", "🔗 Import from Backlink Finder"])
        tox_candidates = []
        tox_label = "Manual List"
        with tox_tab1:
            tox_paste = st.text_area(
                "Paste backlink URLs (one per line)",
                height=170,
                placeholder="https://example.com/seo-guide\nhttp://free-casino-bonuses.xyz/win",
                key="tox_paste_area",
            )
            if tox_paste.strip():
                tox_candidates = parse_raw_url_list(tox_paste.splitlines())
                tox_label = f"Pasted ({len(tox_candidates)} URLs)"
        with tox_tab2:
            tox_file = st.file_uploader("Upload CSV or TXT file with backlink URLs", type=["csv", "txt"], key="tox_file_up")
            if tox_file:
                tox_candidates = parse_uploaded_urls(tox_file)
                tox_label = f"File: {tox_file.name}"
        with tox_tab3:
            if st.session_state.backlink_df is not None and not st.session_state.backlink_df.empty:
                st.info(f"{len(st.session_state.backlink_df)} backlinks available from Backlink Finder session.")
                if st.checkbox("Use Backlink Finder results", value=True, key="tox_use_session"):
                    tox_candidates = st.session_state.backlink_df.to_dict(orient="records")
                    tox_label = f"Session Backlinks ({len(tox_candidates)})"
            else:
                st.caption("No backlinks extracted yet in Backlink Finder.")

        c_t1, c_t2, c_t3 = st.columns([2, 1, 1])
        with c_t1:
            target_dom_audit = st.text_input(
                "Your Target Domain (Optional — helps detect exact Anchor Text & DoFollow/NoFollow on referring page)",
                placeholder="e.g. techbullion.com or alphadigitalcrew.com",
                key="tox_target_domain",
            )
        with c_t2:
            disavow_threshold = st.slider("Disavow Threshold %", 25, 90, 60, key="tox_thresh_slider")
        with c_t3:
            tox_workers = st.number_input("Parallel Audit Workers", 1, 16, 10, key="tox_workers_num")

        if st.button("🚀 Run Full DA/PA & Toxic Spam Audit", type="primary", use_container_width=True, key="tox_run_btn"):
            if not tox_candidates:
                st.error("Please provide backlink URLs via paste, upload, or Backlink Finder session.")
            else:
                with st.spinner(f"Auditing {len(tox_candidates)} URLs (checking live titles, anchors, DA, PA, Spam Score & Link Type)..."):
                    df_tox = analyze_toxic_backlinks_v18(tox_candidates, target_domain=target_dom_audit, workers=int(tox_workers))
                    disavow_txt = build_disavow_file_v17(df_tox, threshold=int(disavow_threshold))
                st.session_state.toxic_df = df_tox
                st.session_state.disavow_text = disavow_txt
                flagged = int((df_tox["Spam Score Num"] >= int(disavow_threshold)).sum()) if not df_tox.empty else 0
                record_scan_history("Toxic Backlink Audit", tox_label, len(df_tox), flagged)
                st.success(f"Audited {len(df_tox)} backlinks — {flagged} high-risk link(s) flagged.")

    if st.session_state.toxic_df is not None and not st.session_state.toxic_df.empty:
        df_tox = st.session_state.toxic_df
        t1, t2, t3, t4, t5 = st.columns(5)
        t1.metric("Backlinks Audited", len(df_tox))
        t2.metric("🔴 High Risk", int((df_tox["Spam Score Num"] >= 60).sum()))
        t3.metric("🟡 Medium Risk", int(((df_tox["Spam Score Num"] >= 30) & (df_tox["Spam Score Num"] < 60)).sum()))
        t4.metric("Avg Spam Score", f"{round(df_tox['Spam Score Num'].mean(), 1)}%")
        t5.metric("Avg DA / PA", f"{round(df_tox['DA'].mean(), 1)} / {round(df_tox['PA'].mean(), 1)}")

        moz_cols = ["URL", "Title", "Anchor Text", "Spam Score", "DA", "PA", "Link Type", "Root Domain", "Live Status", "Risk Status", "Flags"]
        display_tox = df_tox[[c for c in moz_cols if c in df_tox.columns]].copy()

        with st.container(border=True):
            st.markdown("### 🛡️ Backlink Audit Results (URL • Title • Anchor Text • Spam Score • DA • PA • Link Type)")
            st.dataframe(display_tox, use_container_width=True, hide_index=True)

            moz_export_df = display_tox[["URL", "Title", "Anchor Text", "Spam Score", "DA", "PA", "Link Type"]].copy()
            render_export_buttons(
                moz_export_df,
                "backlink_audit_moz_format",
                "Backlink Audit (DA PA Spam Score)",
                key_prefix="tox_moz_exp",
                section_label="📊 Export Professional Audit Report (URL • Title • Anchor Text • Spam Score • DA • PA • Link Type)",
                box_class="export-box-extracted",
                btn_labels=(
                    "📊 Audit Excel (.xlsx)",
                    "📝 Audit Notepad (.txt)",
                    "📄 Audit CSV (.csv)",
                ),
            )
            email_report_panel(moz_export_df, "tox_email_panel", default_filename="backlink_audit_report.xlsx")

        with st.container(border=True):
            st.markdown("### 📄 Auto-Generated Google Disavow File (`disavow.txt`)")
            st.code(st.session_state.disavow_text, language="text")
            st.download_button(
                "⬇️ Download Google Disavow (.txt)",
                st.session_state.disavow_text.encode("utf-8"),
                f"google_disavow_{datetime.now().strftime('%Y%m%d')}.txt",
                "text/plain",
                use_container_width=True,
                type="primary",
                key="tox_dl_disavow",
            )

# =========================================================
# 19F. PAGE: CONTENT GAP ANALYSIS
# =========================================================
elif page == "🧠 Content Gap Analysis":
    ui_layout.render_inner_hero(
        icon="🧠",
        title="Content & Topic Gap Analysis",
        subtitle="Apne page ko competitors ke saath compare karein aur missing topics/subtopics nikaalein.",
        eyebrow="TOPICAL AUTHORITY ENGINE",
        tone="purple",
        badge="● Topic Insights",
    )
    with st.container(border=True):
        cg_your_url = st.text_input("Your Page / Article URL", placeholder="https://yourwebsite.com/blog/seo-guide", key="cg_your_url")
        cg_comp_urls = st.text_area("Competitor Page URLs (one per line, up to 5)", height=130, placeholder="https://competitor1.com/seo-guide", key="cg_comp_urls")
        if st.button("🚀 Analyze Content & Topic Gaps", type="primary", use_container_width=True, key="cg_run_btn"):
            comps = parse_raw_url_list(cg_comp_urls.splitlines())[:5]
            if not ensure_url(cg_your_url) or not comps:
                st.error("Please enter your page URL and at least one valid competitor URL.")
            else:
                with st.spinner("Scanning headings and body topics..."):
                    gap_df, heads_df, err = run_content_gap_v17(cg_your_url, comps, delay=delay, use_browser=use_browser)
                if err:
                    st.error(err)
                else:
                    st.session_state.content_gap_df = gap_df
                    st.session_state.content_gap_headings_df = heads_df
                    record_scan_history("Content Gap Analysis", f"{get_host(cg_your_url)} vs {len(comps)}", len(gap_df), len(heads_df))
                    st.success(f"Found {len(gap_df)} missing topic opportunities.")

    if st.session_state.content_gap_df is not None:
        st.dataframe(st.session_state.content_gap_df, use_container_width=True, hide_index=True)
        render_export_buttons(st.session_state.content_gap_df, "content_gap_report", "Content Gap Report", key_prefix="cg_exp")
        email_report_panel(st.session_state.content_gap_df, "cg_email_panel", default_filename="content_gap_report.xlsx")

# =========================================================
# 19G. PAGE: SERP HISTORY TRACKER
# =========================================================
elif page == "📈 SERP History Tracker":
    ui_layout.render_inner_hero(
        icon="📈",
        title="Live SERP Position & History Tracker",
        subtitle="Target keyword ke liye apni domain ki live Top-30 SERP position check karein.",
        eyebrow="RANKING MONITOR",
        tone="teal",
        badge="● Top-30 Tracker",
    )
    with st.container(border=True):
        s1, s2 = st.columns(2)
        with s1:
            serp_kw = st.text_input("Target Keyword", placeholder="e.g. guest posting service", key="serp_kw_input")
        with s2:
            serp_dom = st.text_input("Target Domain", placeholder="e.g. alphadigitalcrew.com", key="serp_dom_input")
        if st.button("📡 Check & Log Live SERP Position", type="primary", use_container_width=True, key="serp_check_btn"):
            if not clean_text(serp_kw) or not clean_text(serp_dom):
                st.error("Please enter both a target keyword and a target domain.")
            else:
                with st.spinner("Querying live SERP positions (Top 30)..."):
                    entry, err = track_serp_position_v17(serp_kw, serp_dom, delay=delay)
                if err:
                    st.error(err)
                else:
                    st.session_state.serp_history_list.insert(0, entry)
                    record_scan_history("SERP Tracker", f"{entry['Keyword']} ({entry['Target Domain']})", entry["Position"], 30)
                    st.success(f"Logged: **{entry['Keyword']}** → **{entry['Rank Label']}**")

    if st.session_state.serp_history_list:
        df_serp = pd.DataFrame(st.session_state.serp_history_list)
        st.dataframe(df_serp, use_container_width=True, hide_index=True)
        render_export_buttons(df_serp, "serp_ranking_history", "SERP Ranking History", key_prefix="serp_exp")
        email_report_panel(df_serp, "serp_email_panel", default_filename="serp_ranking_history.xlsx")

# =========================================================
# 19H. PAGE: KEYWORD DIFFICULTY
# =========================================================
elif page == "🎯 Keyword Difficulty":
    ui_layout.render_inner_hero(
        icon="🎯",
        title="Keyword Difficulty (KD) Scoring",
        subtitle="Top-10 SERP competitors aur competition difficulty score (0-100) calculate karein.",
        eyebrow="SERP COMPETITION INTELLIGENCE",
        tone="blue",
        badge="● 0–100 Score",
    )
    with st.container(border=True):
        kd_kw_input = st.text_input("Enter Target Keyword", placeholder="e.g. buy high da backlinks", key="kd_kw_box")
        if st.button("🎯 Calculate Keyword Difficulty Score", type="primary", use_container_width=True, key="kd_calc_btn"):
            if not clean_text(kd_kw_input):
                st.error("Please enter a keyword to analyze.")
            else:
                with st.spinner("Analyzing Top 10 SERP competitors..."):
                    kd_res, err = score_keyword_difficulty_v17(kd_kw_input, delay=delay)
                if err:
                    st.error(err)
                else:
                    st.session_state.kd_result = kd_res
                    record_scan_history("Keyword Difficulty", kd_res["keyword"], kd_res["kd_score"], kd_res["high_auth_hits"])
                    st.success(f"KD Score for '{kd_res['keyword']}': {kd_res['kd_score']}/100")

    if st.session_state.kd_result is not None:
        kd_res = st.session_state.kd_result
        st.markdown(f"### Verdict: {kd_res['verdict']}")
        st.dataframe(kd_res["comp_df"], use_container_width=True, hide_index=True)
        render_export_buttons(kd_res["comp_df"], "keyword_difficulty", "Keyword Difficulty SERP Breakdown", key_prefix="kd_exp")
        email_report_panel(kd_res["comp_df"], "kd_email_panel", default_filename="keyword_difficulty_report.xlsx")

# =========================================================
# 20. PAGE: REPORTS CENTER
# =========================================================
elif page == "📊 Reports Center":
    ui_layout.render_inner_hero(
        icon="📊",
        title="Reports Center",
        subtitle="Access, download, or email all reports generated during this session.",
        eyebrow="EXPORTS & REPORTING",
        tone="indigo",
        badge="● Multi-Format",
    )
    with st.container(border=True):
        has_any = False
        if st.session_state.backlink_df is not None:
            has_any = True
            st.markdown("### 🔗 Extracted Backlinks Report")
            st.dataframe(st.session_state.backlink_df, use_container_width=True, hide_index=True)
            render_export_buttons(st.session_state.backlink_df, "complete_backlinks", "Complete Backlink Report", key_prefix="rc_bl")
            email_report_panel(st.session_state.backlink_df, "rc_bl_email", default_filename="complete_backlinks.xlsx")
        if st.session_state.backlink_verification_df is not None:
            has_any = True
            st.divider()
            st.markdown("### 🛡️ Live Backlink Verification Report")
            st.dataframe(st.session_state.backlink_verification_df, use_container_width=True, hide_index=True)
            render_export_buttons(st.session_state.backlink_verification_df, "rc_verified_backlinks", "Verified Backlinks", key_prefix="rc_vbl")
        if st.session_state.toxic_df is not None:
            has_any = True
            st.divider()
            st.markdown("### 🛡️ Toxic Backlink & DA/PA Audit Report")
            st.dataframe(st.session_state.toxic_df, use_container_width=True, hide_index=True)
            render_export_buttons(st.session_state.toxic_df, "rc_toxic_audit", "Toxic Backlink Audit", key_prefix="rc_tox")
        if st.session_state.email_df is not None:
            has_any = True
            st.divider()
            st.markdown("### 📧 Email Extraction Report")
            st.dataframe(st.session_state.email_df, use_container_width=True, hide_index=True)
            render_export_buttons(st.session_state.email_df, "rc_emails", "Email Report", key_prefix="rc_em")
        if st.session_state.unique_domain_df is not None:
            has_any = True
            st.divider()
            st.markdown("### 🌐 Unique Domains Report")
            st.dataframe(st.session_state.unique_domain_df, use_container_width=True, hide_index=True)
            render_export_buttons(st.session_state.unique_domain_df, "rc_unique_domains", "Unique Domains", key_prefix="rc_ud")
        if st.session_state.keyword_df is not None:
            has_any = True
            st.divider()
            st.markdown("### 🔑 Keyword Research Report")
            st.dataframe(st.session_state.keyword_df, use_container_width=True, hide_index=True)
            render_export_buttons(st.session_state.keyword_df, "rc_keywords", "Keyword Research", key_prefix="rc_kw")
        if st.session_state.comp_audit_df is not None:
            has_any = True
            st.divider()
            st.markdown("### ⚔️ Competitor SEO Audit Report")
            st.dataframe(st.session_state.comp_audit_df, use_container_width=True, hide_index=True)
            render_export_buttons(st.session_state.comp_audit_df, "rc_comp_audit", "Competitor SEO Audit", key_prefix="rc_ca")
        if st.session_state.domain_filter_df is not None:
            has_any = True
            st.divider()
            st.markdown("### 🧹 Domain Filter Report")
            st.dataframe(st.session_state.domain_filter_df, use_container_width=True, hide_index=True)
            render_export_buttons(st.session_state.domain_filter_df, "rc_domain_filter", "Domain Filter", key_prefix="rc_df")
        if not has_any:
            st.info("No reports generated yet. Start a scan from any tool to see reports here.")

# =========================================================
# 21. PAGE: SCAN HISTORY
# =========================================================
elif page == "🕒 Scan History":
    ui_layout.render_inner_hero(
        icon="🕒",
        title="Scan History & Analytics",
        subtitle="Har scan ka record — filter, search, analytics aur export.",
        eyebrow="ACTIVITY LOG",
        tone="blue",
        badge="● Persistent Log",
    )
    hist = pd.DataFrame(st.session_state.scan_history)
    if hist.empty:
        st.markdown('<div class="empty-state"><div style="font-size:42px">🗂️</div><h3>Abhi koi scan nahi hua</h3><p>Kisi bhi tool se scan shuru karein — yahan record aa jayega.</p></div>', unsafe_allow_html=True)
    else:
        hist["Timestamp"] = pd.to_datetime(hist["Timestamp"], errors="coerce")
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Total Scans", len(hist))
        k2.metric("Today", int((hist["Timestamp"].dt.date == datetime.now().date()).sum()))
        k3.metric("Emails Found (all time)", int(hist.loc[hist["Tool"] == "Email Extraction", "Primary Metric"].sum()))
        k4.metric("Backlinks Found (all time)", int(hist.loc[hist["Tool"] == "Backlink Finder", "Secondary Metric"].sum()))
        with st.container(border=True):
            st.dataframe(
                hist.drop(columns=["ID"], errors="ignore").sort_values("Timestamp", ascending=False),
                use_container_width=True, hide_index=True,
            )
            exp = hist.copy()
            exp["Timestamp"] = exp["Timestamp"].astype(str)
            render_export_buttons(exp.drop(columns=["ID"], errors="ignore"), "scan_history", "Scan History", key_prefix="hist")
            if st.button("🗑️ Clear ALL History", use_container_width=True):
                st.session_state.scan_history = []
                with sqlite3.connect(HISTORY_DB) as conn:
                    conn.execute("DELETE FROM scan_history")
                    conn.commit()
                st.rerun()

# =========================================================
# 22. PAGE: SETTINGS & 1-CLICK EMAIL CONFIGURATION
# =========================================================
elif page == "⚙️ Settings":
    ui_layout.render_inner_hero(
        icon="⚙️",
        title="Settings & Default Sender Email Setup",
        subtitle="Ek dafa apni Sender Email aur App Password save karein — phir har report mein sirf Customer ki Email daal kar send karein.",
        eyebrow="CONFIGURATION & SMTP",
        tone="indigo",
        badge="● Workspace Config",
    )
    with st.container(border=True):
        st.markdown("### ✉️ Default Sender SMTP Configuration (1-Click Customer Reporting)")
        cfg = st.session_state.get("smtp_cfg") or load_smtp_config()
        c1, c2 = st.columns([3, 1])
        s_host = c1.text_input("SMTP Host", value=cfg.get("smtp_host", "smtp.gmail.com"), key="set_smtp_host")
        s_port = c2.number_input("SMTP TLS Port", min_value=1, max_value=65535, value=int(cfg.get("smtp_port", 587)), key="set_smtp_port")
        s_user = st.text_input("Your Sender Email (Gmail / Business Email)", value=cfg.get("smtp_user", ""), placeholder="you@gmail.com", key="set_smtp_user")
        s_pass = st.text_input("SMTP App Password", value=cfg.get("smtp_password", ""), type="password", placeholder="16-character Gmail App Password", key="set_smtp_pass")
        if st.button("💾 Save Sender Email Settings", type="primary", use_container_width=True, key="save_smtp_btn"):
            new_cfg = {
                "smtp_host": s_host.strip(),
                "smtp_port": int(s_port),
                "smtp_user": s_user.strip(),
                "smtp_password": s_pass,
            }
            save_smtp_config(new_cfg)
            st.session_state.smtp_cfg = new_cfg
            st.success("✅ Sender SMTP settings saved! Ab har report mein sirf customer ki email daal kar send karein.")

    with st.container(border=True):
        st.markdown("### 🔐 GitHub Actions token")
        if _secret("GITHUB_TOKEN"):
            st.success("GitHub token Streamlit Secrets/environment se configured hai. Queue aur repo pages ise automatically use karenge.")
        else:
            st.warning("GitHub token abhi configured nahi hai; queue page har refresh par token nahi maangega.")
            st.markdown(
                "Streamlit Community Cloud mein **Manage app → Settings → Secrets** khol kar ye value ek baar add karein. "
                "Ye deployment secret refreshes aur app reruns ke baad persistent rahega:"
            )
            st.code('GITHUB_TOKEN = "YOUR_FINE_GRAINED_GITHUB_TOKEN"', language="toml")
            st.caption(
                "Token ko app ke JSON/database mein save nahi karte; Streamlit Secrets use karein. "
                "Fine-grained token ko required repository ke Contents read/write aur Actions read/write access dein."
            )

    with st.container(border=True):
        st.markdown("### ∞ Unlimited Access & Playwright Browser")
        st.success("Koi plan limit nahi — pages, articles aur bulk URLs sab unlimited hain.")
        st.code("pip install playwright\nplaywright install chromium", language="bash")


# =========================================================
# 23. PAGE: CRAWL QUEUE (SQLite-backed bulk URL jobs)
# =========================================================
elif page == "📋 Crawl Queue":
    ui_layout.render_inner_hero(
        icon="📋",
        title="Crawl Queue",
        subtitle="1 ya 100+ URLs queue mein add karein. GitHub Actions Pending jobs ko serially process karega; status isi SQLite database mein save rahega.",
        eyebrow="PERSISTENT SQLITE QUEUE • GITHUB ACTIONS RUNNER",
        tone="purple",
        badge="● Actions Runner",
    )
    init_crawler_db()
    rcfg = load_repo_config()
    queue_data_repo = rcfg["data_repo"].strip() or "hymanseoservices/SeoSmartCrawlermain"
    queue_workflow_repo = rcfg["code_repo"].strip() or "hymanseoservices/SeoSmartCrawlermain"
    queue_token = _secret("GITHUB_TOKEN")

    with st.container(border=True):
        st.markdown("### 🔗 GitHub connection")
        if queue_token:
            st.success("GitHub token Secrets/environment se load ho gaya; ise dobara enter karne ki zaroorat nahi.")
        else:
            st.warning("Ek baar token configure karne ke liye ⚙️ Settings → GitHub Actions token dekhein.")
        st.caption(
            f"Database: `{queue_data_repo}@{rcfg['data_branch']}` • "
            f"Workflow: `{queue_workflow_repo}/{rcfg['workflow_file']}`"
        )
        if queue_data_repo != queue_workflow_repo:
            st.caption("Alag data repo use karne par workflow repository mein `DATA_REPO_TOKEN` Actions secret bhi set karein.")

    if queue_token:
        bootstrap_key = f"crawl_queue_bootstrap_synced:{queue_data_repo}:{rcfg['data_branch']}"
        if not st.session_state.get(bootstrap_key):
            local_counts = db_counts()
            local_has_data = (
                bool(local_counts.get("runs"))
                or any(counts.get("total", 0) for table, counts in local_counts.items() if isinstance(counts, dict))
                or not load_queue_df().empty
            )
            if not local_has_data:
                try:
                    github_sync_db(
                        queue_data_repo, rcfg["data_branch"], rcfg["db_path_in_repo"], queue_token
                    )
                    st.session_state.scan_history = load_persistent_history()
                except FileNotFoundError:
                    pass
                except Exception as exc:
                    st.warning(f"GitHub database sync failed: {str(exc)[:300]}")
            st.session_state[bootstrap_key] = True

    with st.container(border=True):
        st.markdown("### ➕ Add URLs to queue")
        st.caption("Email filtering/verification supplied sites ke pehle se database mein saved emails ko check karta hai; Combined mode naya crawl karke har stage chalata hai.")
        with st.form("crawl_queue_add_form", clear_on_submit=True):
            queue_urls_text = st.text_area(
                "Website / category URLs — one URL per line",
                height=170,
                placeholder="https://example.com/category/technology/\nhttps://example.org/category/business/\nhttps://example.net",
            )
            q1, q2, q3, q4 = st.columns(4)
            queue_job_type = q1.selectbox(
                "Job Type",
                ["backlinks_only", "emails_only", "combined", "unique_domains"],
                format_func=lambda value: {
                    "backlinks_only": "Backlink Finder",
                    "emails_only": "Email Extraction Only",
                    "combined": "Combined: Backlinks + Emails",
                    "unique_domains": "Unique Domains",
                }[value],
                key="crawl_queue_job_type",
            )
            queue_page_from = q2.number_input("From Page", min_value=1, max_value=10000, value=1, step=1)
            queue_page_to = q3.number_input("To Page", min_value=1, max_value=10000, value=3, step=1)
            queue_max_pages = q4.number_input(
                "Max Pages per Website", min_value=1, max_value=500,
                value=DEFAULT_EMAIL_MAX_PAGES, step=1, key="crawl_queue_max_pages",
            )
            queue_priority_pages = st.multiselect(
                "Priority Pages",
                ["Home", "About", "Contact", "FAQ"],
                default=["Home", "About", "Contact", "FAQ"],
                key="crawl_queue_priority_pages",
            )
            queue_submit = st.form_submit_button("➕ Add URLs", type="primary", use_container_width=True)
            if queue_submit:
                if not queue_urls_text.strip():
                    st.error("Kam az kam ek URL enter karein.")
                elif int(queue_page_to) < int(queue_page_from):
                    st.error("Page To, Page From se chhota nahi ho sakta.")
                else:
                    try:
                        added_ids = enqueue_urls(
                            queue_urls_text,
                            job_type=queue_job_type,
                            extract_emails="Manual",
                            page_from=int(queue_page_from),
                            page_to=int(queue_page_to),
                            max_pages=int(queue_max_pages),
                            priority_pages=queue_priority_pages,
                            request_delay=float(delay),
                            use_browser=use_browser,
                        )
                        if added_ids:
                            st.session_state["crawl_queue_unsynced"] = True
                            added_rows = load_queue_df()
                            added_rows = added_rows[added_rows["id"].isin(added_ids)]
                            st.session_state.setdefault("crawl_queue_unsynced_items", []).extend(
                                added_rows.to_dict("records")
                            )
                            st.success(f"✅ {len(added_ids)} URL(s) queue mein add ho gaye. Queue IDs: {added_ids[0]}–{added_ids[-1]}")
                        else:
                            st.warning("Koi valid HTTP/HTTPS URL nahi mila. URLs check karein.")
                    except Exception as exc:
                        st.error(f"Queue add failed: {str(exc)[:300]}")

    with st.container(border=True):
        st.markdown("### 🚀 Start Workflow")
        st.caption("Local SQLite snapshot `crawler-data` branch par sync hoga, phir GitHub Actions foran dispatch hoga.")
        if st.button("🚀 Start Workflow", type="primary", use_container_width=True, key="crawl_queue_start_workflow"):
            if not queue_token:
                st.error("GitHub token required hai. Streamlit secrets mein `GITHUB_TOKEN` set karein.")
            elif not queue_workflow_repo:
                st.error("Workflow repository configured nahi hai.")
            else:
                try:
                    active_runs = github_latest_runs(queue_workflow_repo, rcfg["workflow_file"], queue_token, limit=20)
                    if not active_runs.empty and active_runs["Status"].isin(["queued", "in_progress"]).any():
                        raise RuntimeError("Workflow pehle se queued/running hai. Uske complete hone ke baad dobara try karein.")
                    remote_synced = False
                    try:
                        github_sync_db(
                            queue_data_repo, rcfg["data_branch"], rcfg["db_path_in_repo"], queue_token
                        )
                        st.session_state.scan_history = load_persistent_history()
                        remote_synced = True
                    except FileNotFoundError:
                        pass
                    if remote_synced:
                        for item in st.session_state.get("crawl_queue_unsynced_items", []):
                            _priority_pages = item.get("priority_pages") or '["Home","About","Contact","FAQ"]'
                            if isinstance(_priority_pages, str):
                                try:
                                    _priority_pages = json.loads(_priority_pages)
                                except ValueError:
                                    _priority_pages = ["Home", "About", "Contact", "FAQ"]
                            enqueue_urls(
                                [item["url"]],
                                job_type=item["job_type"],
                                extract_emails=item["extract_emails"],
                                page_from=int(item.get("page_from") or 1),
                                page_to=int(item.get("page_to") or 3),
                                max_pages=int(item.get("max_pages") or DEFAULT_EMAIL_MAX_PAGES),
                                priority_pages=_priority_pages,
                                request_delay=item.get("request_delay"),
                                use_browser=item.get("use_browser"),
                            )
                    batch_id = datetime.utcnow().strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:8]
                    queued_count = assign_pending_queue_batch(batch_id)
                    if not queued_count:
                        raise RuntimeError("Queue mein koi Pending job nahi hai.")
                    snapshot = os.path.join(tempfile.mkdtemp(), "crawler_queue_snapshot.sqlite3")
                    make_db_snapshot(snapshot)
                    with st.spinner("Queue database GitHub par sync ho raha hai..."):
                        github_upload_db(
                            queue_data_repo, rcfg["data_branch"], rcfg["db_path_in_repo"],
                            queue_token, snapshot,
                        )
                    st.session_state["crawl_queue_unsynced"] = False
                    st.session_state["crawl_queue_unsynced_items"] = []
                    with st.spinner("GitHub Actions workflow dispatch ho raha hai..."):
                        github_dispatch_workflow(
                            queue_workflow_repo,
                            rcfg["workflow_file"],
                            rcfg["code_ref"],
                            {"data_repo": queue_data_repo},
                            queue_token,
                        )
                    st.success(
                        f"✅ Workflow batch `{batch_id}` start ho gaya ({queued_count} queued job(s)). "
                        "Is batch ka status neeche filter kar sakte hain."
                    )
                except Exception as exc:
                    st.error(f"Workflow start failed: {str(exc)[:350]}")
        if st.button("⏹ Stop Execution", use_container_width=True, key="crawl_queue_stop_workflow",
                     help="GitHub Actions ke queued / running workflow runs cancel karta hai. Crawl results database me safe rehte hain."):
            if not queue_token:
                st.error("GitHub token required hai.")
            else:
                try:
                    n_cancelled = ui_layout.cancel_workflow_runs(
                        queue_workflow_repo, rcfg["workflow_file"], queue_token, _gh_headers(queue_token)
                    )
                    if n_cancelled:
                        st.warning(f"⏹ {n_cancelled} workflow run(s) cancel kar diye gaye.")
                    else:
                        st.info("Koi queued / running workflow nahi mila.")
                except Exception as exc:
                    st.error(f"Stop failed: {str(exc)[:300]}")

    queue_df = load_queue_df()
    if queue_df.empty:
        st.info("Queue abhi khali hai. Upar URLs add karein.")
    else:
        _batch_ids = sorted(
            {str(value) for value in queue_df["batch_id"].fillna("") if str(value).strip()},
            reverse=True,
        )
        _batch_filter_options = ["Latest workflow", "All workflows", "Unassigned / historical"] + _batch_ids
        _selected_batch = st.selectbox(
            "Workflow batch",
            _batch_filter_options,
            key="crawl_queue_batch_filter",
        )
        if _selected_batch == "All workflows":
            _visible_queue = queue_df.copy()
        elif _selected_batch == "Unassigned / historical":
            _visible_queue = queue_df[queue_df["batch_id"].fillna("").astype(str).str.strip() == ""].copy()
        else:
            _batch_id = _batch_ids[0] if _selected_batch == "Latest workflow" and _batch_ids else _selected_batch
            _visible_queue = queue_df[queue_df["batch_id"].fillna("").astype(str) == _batch_id].copy()
            if not _batch_ids:
                _visible_queue = queue_df[queue_df["batch_id"].fillna("").astype(str).str.strip() == ""].copy()
        st.markdown("### 📊 Live queue status")
        if _selected_batch == "Latest workflow" and _batch_ids:
            st.caption(f"Showing only workflow batch `{_batch_ids[0]}`. Select All workflows to see history.")
        qstatus = _visible_queue["status"].astype(str)
        ui_layout.stat_cards([
            ("⏳ Pending", int((qstatus == "Pending").sum()), "indigo"),
            ("🔄 Running", int((qstatus == "Running").sum()), "teal"),
            ("🟠 Retrying", int((qstatus == "Retrying").sum()), "amber"),
            ("✅ Completed", int((qstatus == "Completed").sum()), "green"),
            ("❌ Failed", int((qstatus == "Failed").sum()), "red"),
        ])

        qf1, qf2 = st.columns([1, 2])
        queue_status_filter = qf1.multiselect(
            "Filter status", ["Pending", "Running", "Retrying", "Completed", "Failed"],
            default=["Pending", "Running", "Retrying", "Completed", "Failed"], key="queue_status_filter",
        )
        queue_search = qf2.text_input("Search URL / error", key="queue_search").strip().lower()
        filtered_queue = _visible_queue[_visible_queue["status"].isin(queue_status_filter)].copy()
        if queue_search:
            filtered_queue = filtered_queue[
                filtered_queue.astype(str).apply(lambda row: queue_search in " ".join(row).lower(), axis=1)
            ]
        filtered_queue["Status Display"] = filtered_queue["status"].map(
            {"Running": "🔄 Crawling", "Retrying": "🟠 Retrying", "Completed": "✅ Completed",
             "Failed": "❌ Failed", "Pending": "⏳ Pending"}
        ).fillna(filtered_queue["status"])
        if st.button("🔄 Refresh queue status", use_container_width=True, key="queue_refresh"):
            if not queue_token:
                st.error("GitHub token required hai, taake latest database status sync kiya ja sake.")
            elif st.session_state.get("crawl_queue_unsynced"):
                st.warning("Local queue changes abhi sync nahi hue. Pehle Start Workflow karein.")
            else:
                try:
                    with st.spinner("GitHub se latest queue status load ho raha hai..."):
                        github_sync_db(
                            queue_data_repo, rcfg["data_branch"], rcfg["db_path_in_repo"], queue_token
                        )
                        st.session_state.scan_history = load_persistent_history()
                    st.rerun()
                except Exception as exc:
                    st.error(f"Queue refresh failed: {str(exc)[:300]}")
        st.dataframe(filtered_queue, use_container_width=True, hide_index=True)
        render_export_buttons(
            filtered_queue, "crawl_queue", "Crawl Queue",
            key_prefix="crawl_queue_export", show_copy_box=False,
        )
        st.caption("Status `Pending`, `Running`, `Retrying`, `Completed`, ya `Failed` aur backlinks/domains/emails counts SQLite mein persist hote hain. Refresh queue status GitHub par saved database se update karta hai.")

        if not filtered_queue.empty:
            st.markdown("### 🔎 Interactive Results Inspector")
            inspect_url = st.selectbox(
                "Choose a queued website",
                filtered_queue["url"].astype(str).drop_duplicates().tolist(),
                key="crawl_queue_inspect_url",
            )
            inspect_domain = get_root_domain(inspect_url)
            inspect_emails, inspect_backlinks, inspect_pages = st.tabs(
                ["Extracted Emails", "Found Backlinks", "Crawled Pages & HTML Logs"]
            )
            with inspect_emails:
                inspect_email_df = load_emails_df(None)
                if not inspect_email_df.empty and "Root Domain" in inspect_email_df.columns:
                    inspect_email_df = inspect_email_df[
                        inspect_email_df["Root Domain"] == inspect_domain
                    ]
                st.dataframe(inspect_email_df, use_container_width=True, hide_index=True)
                if not inspect_email_df.empty:
                    st.download_button(
                        "Download CSV", inspect_email_df.to_csv(index=False).encode("utf-8-sig"),
                        "queue_emails.csv", "text/csv", key="queue_inspector_emails_csv",
                    )
            with inspect_backlinks:
                inspect_backlink_df = load_backlinks_df(None)
                if not inspect_backlink_df.empty and "Root Domain" in inspect_backlink_df.columns:
                    inspect_backlink_df = inspect_backlink_df[
                        inspect_backlink_df["Root Domain"] == inspect_domain
                    ]
                st.dataframe(inspect_backlink_df, use_container_width=True, hide_index=True)
                if not inspect_backlink_df.empty:
                    st.download_button(
                        "Download CSV", inspect_backlink_df.to_csv(index=False).encode("utf-8-sig"),
                        "queue_backlinks.csv", "text/csv", key="queue_inspector_backlinks_csv",
                    )
            with inspect_pages:
                inspect_page_df = load_site_records_df(None)
                if not inspect_page_df.empty and "Root Domain" in inspect_page_df.columns:
                    inspect_page_df = inspect_page_df[
                        inspect_page_df["Root Domain"] == inspect_domain
                    ]
                st.dataframe(inspect_page_df, use_container_width=True, hide_index=True)
                if not inspect_page_df.empty:
                    st.download_button(
                        "Download CSV", inspect_page_df.to_csv(index=False).encode("utf-8-sig"),
                        "queue_page_logs.csv", "text/csv", key="queue_inspector_pages_csv",
                    )

        with st.expander("🧹 Clear old queue status", expanded=False):
            st.caption(
                "Selected Completed/Failed rows are deleted across all batches. Pending/Running jobs and saved Crawl Database results remain unchanged."
            )
            _clear_statuses = st.multiselect(
                "Delete queue rows with status",
                ["Completed", "Failed"],
                key="crawl_queue_clear_statuses",
            )
            _confirm_clear = st.checkbox(
                "I confirm queue-history deletion (Crawl Database results are retained).",
                key="crawl_queue_clear_confirm",
            )
            if st.button("🗑️ Delete selected queue history", key="crawl_queue_clear_button"):
                if not queue_token:
                    st.error("GitHub token required hai, taake remote queue database bhi update ho.")
                elif not _clear_statuses:
                    st.warning("Delete karne ke liye Completed ya Failed status select karein.")
                elif not _confirm_clear:
                    st.warning("Deletion se pehle confirmation checkbox select karein.")
                elif st.session_state.get("crawl_queue_unsynced"):
                    st.warning("Local queue changes abhi sync nahi hue. Pehle workflow start/sync karein.")
                else:
                    try:
                        with st.spinner("Latest queue database sync ho raha hai..."):
                            github_sync_db(
                                queue_data_repo, rcfg["data_branch"], rcfg["db_path_in_repo"], queue_token
                            )
                        _deleted = delete_crawl_queue_items(_clear_statuses)
                        _snapshot = os.path.join(tempfile.mkdtemp(), "crawler_queue_cleanup.sqlite3")
                        make_db_snapshot(_snapshot)
                        with st.spinner("Queue cleanup GitHub par save ho raha hai..."):
                            github_upload_db(
                                queue_data_repo, rcfg["data_branch"], rcfg["db_path_in_repo"],
                                queue_token, _snapshot,
                            )
                        st.success(f"{_deleted} completed/failed queue row(s) deleted. Crawl Database data retained.")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Queue history cleanup failed: {str(exc)[:300]}")

# =========================================================
# 24. PAGE: CRAWL DATABASE (GitHub Actions ka data — New / Old, filter, export)
# =========================================================
elif page == "🗄️ Crawl Database":
    ui_layout.render_inner_hero(
        icon="🗄️",
        title="Crawl Database",
        subtitle="GitHub Actions ka crawler jo data database mein save karta hai wo yahan dikhta hai — <b>New</b> aur <b>Old</b> alag alag, timestamp ke sath. Filter karein, export karein, ya session mein load karein.",
        eyebrow="AUTOMATED CRAWLER • DATABASE VIEW",
        tone="teal",
        badge="● SQLite Live",
    )
    init_crawler_db()
    _counts = db_counts()
    _has_data = bool(_counts["runs"]) or any(_counts[t]["total"] for t in CRAWL_TABLES)
    if not _has_data:
        with st.container(border=True):
            st.markdown("### 🤖 AI Database Agent — No External API Required")
            st.caption("Local SQLite search is ready; sync or run a crawl to add searchable records.")
            _empty_query = st.text_input(
                "Ask about local crawl data",
                placeholder="e.g. Show all emails from techcorp.com",
                key="cdb_agent_query",
            )
            if st.button("Search DB", key="cdb_agent_search_empty", type="primary"):
                st.info("The local crawl database does not contain records yet.")
        st.markdown('<div class="empty-state"><div style="font-size:42px">🛰️</div><h3>Database abhi khali hai</h3>'
                    '<p>Crawler workflow chalayein, phir "☁️ Backup &amp; Repo" page se database sync karein.</p></div>',
                    unsafe_allow_html=True)
    else:
        ui_layout.stat_cards([
            ("Crawl Runs", _counts["runs"], "indigo"),
            ("Backlinks (new / total)", f"{_counts['backlinks']['new']} / {_counts['backlinks']['total']}", "teal"),
            ("Domains (new / total)", f"{_counts['domains']['new']} / {_counts['domains']['total']}", "green"),
            ("Sites scanned (new / total)", f"{_counts['site_scans']['new']} / {_counts['site_scans']['total']}", "indigo"),
            ("Emails (new / total)", f"{_counts['emails']['new']} / {_counts['emails']['total']}", "amber"),
            ("Articles (new / total)", f"{_counts['articles']['new']} / {_counts['articles']['total']}", "red"),
        ])
        try:
            _db_rep = storage_report(threshold_mb=float(load_repo_config().get("storage_threshold_mb", 80)))
            st.progress(
                min(1.0, _db_rep["percent_used"] / 100.0) if _db_rep["threshold_mb"] else 0.0,
                text=f"Storage: {_db_rep['size_mb']} MB / {_db_rep['threshold_mb']} MB",
            )
        except Exception:
            pass
        _lr = _counts.get("last_run") or {}
        if _lr:
            st.caption(f"Last run #{_lr.get('id')} • {_lr.get('status')} • started {_lr.get('started_at')} UTC • "
                       f"trigger: {_lr.get('trigger_type')} • DB size at finish: {_lr.get('db_size_mb')} MB")
        if st.button("📥 Export All DB (Excel)", key="cdb_export_all"):
            try:
                _db_buffer = io.BytesIO()
                _db_tables = list(CRAWL_TABLES) + ["crawl_runs", "crawl_queue"]
                with sqlite3.connect(HISTORY_DB) as _db_connection:
                    with pd.ExcelWriter(_db_buffer) as _writer:
                        for _table in _db_tables:
                            _table_df = pd.read_sql_query(f"SELECT * FROM {_table}", _db_connection)
                            _table_df.to_excel(_writer, sheet_name=_table[:31], index=False)
                st.session_state["cdb_export_excel"] = _db_buffer.getvalue()
            except Exception as exc:
                st.error(f"Database export failed: {str(exc)[:300]}")
        if st.session_state.get("cdb_export_excel"):
            st.download_button(
                "Download Database Workbook",
                data=st.session_state["cdb_export_excel"],
                file_name="seo_smart_crawler_database.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                key="cdb_export_all_download",
            )

        with st.container(border=True):
            st.markdown("### 🤖 AI Database Agent — No External API Required")
            st.caption("Natural-language shortcuts run against this app's local SQLite database only.")

            def _set_database_query(value):
                st.session_state["cdb_agent_query"] = value
                st.session_state["cdb_agent_search_requested"] = True

            chip_cols = st.columns(4)
            quick_queries = [
                ("Last Run Emails", "Last Run Emails"),
                ("Errors / Retries", "Errors / Retries"),
                ("Latest Email Collections", "Latest Email Collections"),
                ("Top Backlinks", "Top Backlinks"),
            ]
            for chip_col, (label, query_value) in zip(chip_cols, quick_queries):
                chip_col.button(
                    label, key=f"cdb_agent_chip_{label}",
                    on_click=_set_database_query, args=(query_value,),
                    use_container_width=True,
                )
            agent_query_col, agent_search_col, agent_refresh_col = st.columns([5, 1, 1])
            agent_query = agent_query_col.text_input(
                "Ask about local crawl data",
                placeholder="e.g. Show all emails from techcorp.com",
                key="cdb_agent_query",
            ).strip()
            agent_search = agent_search_col.button(
                "Search DB", type="primary", key="cdb_agent_search",
                use_container_width=True,
            ) or st.session_state.pop("cdb_agent_search_requested", False)
            agent_refresh_col.button(
                "Refresh", key="cdb_agent_refresh", use_container_width=True,
            )
            if agent_search and agent_query:
                query_lower = agent_query.lower()
                if "last run email" in query_lower:
                    agent_df = load_emails_df(STATUS_NEW)
                    agent_title = "Emails from the latest crawl run"
                elif "latest email" in query_lower:
                    agent_df = load_site_records_df(STATUS_NEW)
                    agent_title = "Latest site and email collections"
                elif "error" in query_lower or "retr" in query_lower:
                    agent_df = load_queue_df()
                    if not agent_df.empty:
                        agent_df = agent_df[
                            agent_df["status"].astype(str).str.lower().isin(["failed", "running"])
                            | agent_df["error_note"].fillna("").astype(str).str.strip().ne("")
                        ]
                    agent_title = "Queue errors and retries"
                elif "top backlink" in query_lower:
                    raw_backlinks = load_backlinks_df(None)
                    if raw_backlinks.empty:
                        agent_df = raw_backlinks
                    else:
                        agent_df = (
                            raw_backlinks.groupby("Root Domain", as_index=False)
                            .agg(**{"Backlink Count": ("Backlink URL", "size")})
                            .sort_values("Backlink Count", ascending=False)
                            .head(25)
                        )
                    agent_title = "Top backlink domains"
                elif "email" in query_lower:
                    agent_df = load_emails_df(None)
                    agent_title = "Email records matching your query"
                elif "backlink" in query_lower:
                    agent_df = load_backlinks_df(None)
                    agent_title = "Backlink records matching your query"
                else:
                    agent_df = load_site_records_df(None)
                    agent_title = "Local crawl records matching your query"

                is_quick_query = any(
                    shortcut in query_lower
                    for shortcut in (
                        "last run email", "latest email", "error", "retr", "top backlink",
                    )
                )
                search_terms = [] if is_quick_query else [
                    term for term in re.findall(r"[a-z0-9.-]+", query_lower)
                    if term not in {"show", "all", "from", "the", "last", "run", "latest",
                                    "emails", "email", "records", "find", "top", "backlinks"}
                ]
                if search_terms and not agent_df.empty:
                    agent_df = agent_df[
                        agent_df.astype(str).apply(
                            lambda row: any(
                                term in " ".join(row).lower() for term in search_terms
                            ),
                            axis=1,
                        )
                    ]
                st.markdown(f"#### {agent_title}")
                st.dataframe(agent_df, use_container_width=True, hide_index=True)

        db_filter_cols = st.columns(3)
        _status_label = db_filter_cols[0].selectbox(
            "Record Status", ["All", "🆕 New (latest run)", "📦 Old (earlier runs)"],
            key="cdb_status",
        )
        _status_val = {"All": None, "🆕 New (latest run)": STATUS_NEW, "📦 Old (earlier runs)": STATUS_OLD}[_status_label]
        _date_range = db_filter_cols[1].selectbox(
            "Date Range", ["All", "Last 7 days", "Last 30 days", "Last 90 days"],
            key="cdb_date_range",
        )
        _job_filter = db_filter_cols[2].selectbox(
            "Job Type", ["All Jobs", "Email Extraction", "Backlink Finder", "Combined"],
            key="cdb_job_type",
        )

        t_bl, t_source, t_dom, t_site, t_em, t_art, t_runs = st.tabs(
            ["🔗 Backlinks", "🎯 By Source URL", "🌐 Domains", "📧 Sites & Emails", "✉️ Email list", "📰 Articles", "🕒 Run history"]
        )

        with t_bl:
            _bl = load_backlinks_df(_status_val)
            if _bl.empty:
                st.info("Is status ke liye koi backlink nahi mila.")
            else:
                c1, c2 = st.columns([1, 2])
                _types = c1.multiselect("Link type", ["DoFollow", "NoFollow"], default=["DoFollow", "NoFollow"], key="cdb_bl_type")
                _q = c2.text_input("Search URL / anchor / domain", key="cdb_bl_q").strip().lower()
                _bl = _bl[_bl["Type"].isin(_types)]
                if _q:
                    _bl = _bl[_bl[["Backlink URL", "Anchor Text", "Root Domain"]].astype(str).apply(
                        lambda r: _q in " ".join(r).lower(), axis=1)]
                _bl_cfg = render_domain_filter_panel("cdb_bl")
                _bl, _bl_removed = apply_domain_filter_df(_bl, _bl_cfg, ["Backlink URL"])
                if _bl_removed:
                    st.caption(f"🌐 Domain filter ne {sum(_bl_removed.values())} row(s) hide ki — {format_filter_reasons(_bl_removed)}")
                st.dataframe(_bl, use_container_width=True, hide_index=True)
                render_export_buttons(_bl, "crawl_db_backlinks", "Crawl DB Backlinks", key_prefix="cdb_bl_exp")
                if st.button("⬆️ Load into session (Backlink Finder + Unique Domain Finder)", use_container_width=True, key="cdb_bl_load"):
                    _core_cols = [c for c in BACKLINK_COLUMNS if c in _bl.columns]
                    st.session_state.backlink_df = _bl[_core_cols].reset_index(drop=True)
                    st.session_state.article_df = pd.DataFrame({"Article URL": sorted(_bl["Source Article URL"].dropna().unique())})
                    st.session_state.backlink_verification_df = None
                    _u, _d, _a, _s = group_urls_by_root_domain(_bl[_core_cols].to_dict(orient="records"))
                    st.session_state.unique_domain_df, st.session_state.duplicate_domain_df = _u, _d
                    st.session_state.all_grouped_domain_df, st.session_state.domain_summary = _a, _s
                    st.success(f"{len(_bl)} backlinks session mein load ho gaye — ab baqi pages (Unique Domain Finder, Toxic Audit...) use karein.")

        with t_source:
            _source_backlinks = load_backlinks_df(_status_val)
            if _source_backlinks.empty:
                st.info("Is status ke liye koi backlink nahi mila.")
            else:
                _source_backlinks = _source_backlinks[
                    _source_backlinks["Source Article URL"].fillna("").astype(str).str.strip() != ""
                ].copy()
                if _source_backlinks.empty:
                    st.info("Backlinks ke saath source article URL record nahi hai.")
                else:
                    _source_summary = (
                        _source_backlinks.groupby("Source Article URL", as_index=False)
                        .agg(
                            **{
                                "Total Backlinks": ("Backlink URL", "size"),
                                "Unique Root Domains": ("Root Domain", "nunique"),
                            }
                        )
                        .sort_values(["Total Backlinks", "Source Article URL"], ascending=[False, True])
                        .reset_index(drop=True)
                    )
                    st.markdown("#### Har source article ke backlinks")
                    st.caption(
                        "Source Article URL woh page hai jahan crawler ne backlink dekha; count saved records ka exact total hai."
                    )
                    st.dataframe(_source_summary, use_container_width=True, hide_index=True)
                    render_export_buttons(
                        _source_summary, "crawl_db_source_url_counts", "Backlink Counts by Source URL",
                        key_prefix="cdb_source_summary",
                    )

                    _source_counts = dict(zip(
                        _source_summary["Source Article URL"],
                        _source_summary["Total Backlinks"],
                    ))
                    _selected_source = st.selectbox(
                        "Specific source URL select karein",
                        _source_summary["Source Article URL"].tolist(),
                        format_func=lambda source: f"{source} — {_source_counts[source]} backlinks",
                        key="cdb_source_url_select",
                    )
                    _selected_backlinks = _source_backlinks[
                        _source_backlinks["Source Article URL"] == _selected_source
                    ].copy()
                    st.metric("Total backlinks on selected source", _source_counts[_selected_source])
                    _source_domains = sorted(
                        _selected_backlinks["Root Domain"].dropna().astype(str).unique()
                    )
                    _selected_domains = st.multiselect(
                        "Root domain filter",
                        _source_domains,
                        key="cdb_source_domain_filter",
                    )
                    if _selected_domains:
                        _selected_backlinks = _selected_backlinks[
                            _selected_backlinks["Root Domain"].isin(_selected_domains)
                        ]
                    if _selected_domains:
                        st.metric("Rows after domain filter", len(_selected_backlinks))
                    st.dataframe(_selected_backlinks, use_container_width=True, hide_index=True)
                    _source_parts = urlparse(_selected_source)
                    _source_slug = re.sub(
                        r"[^A-Za-z0-9._-]+", "_",
                        f"{_source_parts.netloc}{_source_parts.path}",
                    ).strip("._-") or "source"
                    render_export_buttons(
                        _selected_backlinks, f"backlinks_{_source_slug}", "Selected Source URL Backlinks",
                        key_prefix="cdb_source_detail",
                    )

        with t_dom:
            _dm = load_domains_df(_status_val)
            if _dm.empty:
                st.info("Is status ke liye koi domain nahi mila.")
            else:
                _fs = st.multiselect("Filter status", ["kept", "removed"], default=["kept", "removed"], key="cdb_dom_fs")
                _dm = _dm[_dm["Filter Status"].isin(_fs)]
                _dm_cfg = render_domain_filter_panel("cdb_dom")
                _dm, _dm_removed = apply_domain_filter_df(_dm, _dm_cfg, ["Root Domain", "Representative URL"])
                if _dm_removed:
                    st.caption(f"🌐 Domain filter ne {sum(_dm_removed.values())} row(s) hide ki — {format_filter_reasons(_dm_removed)}")
                st.dataframe(_dm, use_container_width=True, hide_index=True)
                render_export_buttons(_dm, "crawl_db_domains", "Crawl DB Domains", key_prefix="cdb_dom_exp")

        with t_site:
            _sites = load_site_records_df(_status_val)
            if _sites.empty:
                st.info("Is status ke liye koi scanned site nahi mili.")
            else:
                _qo = {"A • Same Domain Priority": 0, "B • Same Domain Outreach Role": 1, "C • Same Domain Support": 2,
                       "D • Gmail / Free Mail": 3, "E • Other Domain": 4, "Vendor Site": 5, "—": 6}
                if "Quality" in _sites.columns:
                    _sites = _sites.sort_values("Quality", key=lambda s: s.map(_qo)).reset_index(drop=True)
                s1, s2, s3 = st.columns(3)
                _only_em = s1.checkbox("Sirf wo sites jahan email mili", key="cdb_site_only")
                _hide_v = s2.checkbox("🚫 Vendor / Multi-Niche sites hide karo", key="cdb_site_vendor")
                _sq = s3.text_input("Search domain / email", key="cdb_site_q").strip().lower()
                if _only_em and "Email Count" in _sites.columns:
                    _sites = _sites[_sites["Email Count"] > 0]
                if _hide_v and "Site Type" in _sites.columns:
                    _sites = _sites[_sites["Site Type"] != "Vendor / Guest-Post Site"]
                if _sq:
                    _sites = _sites[_sites.astype(str).apply(lambda r: _sq in " ".join(r).lower(), axis=1)]
                _st_cfg = render_domain_filter_panel("cdb_site")
                _sites, _st_removed = apply_domain_filter_df(_sites, _st_cfg, ["Root Domain", "Website"])
                if _st_removed:
                    st.caption(f"🌐 Domain filter ne {sum(_st_removed.values())} site(s) hide ki — {format_filter_reasons(_st_removed)}")
                st.dataframe(_sites, use_container_width=True, hide_index=True)
                render_export_buttons(_sites, "crawl_db_sites_emails", "Crawl DB Sites & Emails", key_prefix="cdb_site_exp",
                                      box_class="export-box-outreach")
                if st.button("⬆️ Load into session (Email Filters / Reports)", use_container_width=True, key="cdb_site_load"):
                    st.session_state.email_df = _sites.reset_index(drop=True)
                    st.session_state.pop("email_filter_imported_df", None)
                    st.success(f"{len(_sites)} sites session mein load ho gayi — ab '🧰 Email Filters' page kholein.")

        with t_em:
            _em = load_emails_df(_status_val)
            if _em.empty:
                st.info("Is status ke liye koi email nahi mili.")
            else:
                e1, e2 = st.columns(2)
                _grp = e1.multiselect("Group", sorted(_em["Group"].unique()), key="cdb_em_grp")
                _typ = e2.multiselect("Type", sorted(_em["Type"].unique()), key="cdb_em_typ")
                if _grp:
                    _em = _em[_em["Group"].isin(_grp)]
                if _typ:
                    _em = _em[_em["Type"].isin(_typ)]
                _em_cfg = render_domain_filter_panel("cdb_em")
                _em, _em_removed = apply_domain_filter_df(_em, _em_cfg, ["Root Domain", "Website"])
                if _em_removed:
                    st.caption(f"🌐 Domain filter ne {sum(_em_removed.values())} email(s) hide ki — {format_filter_reasons(_em_removed)}")
                st.dataframe(_em, use_container_width=True, hide_index=True)
                render_export_buttons(_em, "crawl_db_emails", "Crawl DB Emails", key_prefix="cdb_em_exp")

        with t_art:
            _ar = load_articles_df(_status_val)
            if _ar.empty:
                st.info("Is status ke liye koi article nahi mila.")
            else:
                st.dataframe(_ar, use_container_width=True, hide_index=True)
                render_export_buttons(_ar, "crawl_db_articles", "Crawl DB Articles", key_prefix="cdb_art_exp")

        with t_runs:
            _runs = load_runs_df()
            if not _runs.empty:
                if _date_range != "All":
                    _days = int(_date_range.split()[1])
                    _started = pd.to_datetime(_runs["Started (UTC)"], errors="coerce", utc=True)
                    _cutoff = pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=_days)
                    _runs = _runs[_started >= _cutoff]
                if _job_filter != "All Jobs":
                    _needle = {
                        "Email Extraction": "email",
                        "Backlink Finder": "backlink",
                        "Combined": "combined",
                    }[_job_filter]
                    _runs = _runs[
                        _runs["Trigger"].fillna("").astype(str).str.lower().str.contains(_needle)
                    ]
            st.dataframe(_runs, use_container_width=True, hide_index=True)
            render_export_buttons(_runs, "crawl_db_runs", "Crawl Runs", key_prefix="cdb_run_exp", show_copy_box=False)

# =========================================================
# 24. PAGE: BACKUP & REPO (manual control — sync • workflow trigger • Google Drive backup)
# =========================================================
elif page == "☁️ Backup & Repo":
    ui_layout.render_inner_hero(
        icon="☁️",
        title="Backup & Repo Control",
        subtitle="Database size check, repository configuration, workflow ko manually chalana aur <b>sirf zaroorat par</b> Google Drive par backup — sab yahan se.",
        eyebrow="MANUAL CONTROL • NOTHING UPLOADS AUTOMATICALLY",
        tone="green",
        badge="● GitHub Sync",
    )
    rcfg = load_repo_config()

    # ---- 1. Database status & size check ----
    with st.container(border=True):
        st.markdown("### 1. Database status & size")
        _rep = storage_report(threshold_mb=float(rcfg.get("storage_threshold_mb", 80)))
        d1, d2, d3 = st.columns(3)
        d1.metric("Local DB size", f"{_rep['size_mb']} MB")
        d2.metric("Threshold", f"{_rep['threshold_mb']} MB")
        d3.metric("Used", f"{_rep['percent_used']}%")
        st.progress(min(1.0, _rep["percent_used"] / 100.0) if _rep["threshold_mb"] else 0.0)
        st.caption(f"File: `{_rep['db_path']}`")
        if _rep["over_threshold"]:
            st.warning("⚠️ Database threshold cross kar gaya. Naya data repo bana kar neeche 'Repository configuration' mein "
                       "`Data repo` badlein, aur workflow chalate waqt 'target_repo' (ya repo variable NEXT_DATA_REPO) set karein.")
        else:
            st.success("Database size threshold ke andar hai.")
        if st.button("📦 Prepare database snapshot for download", key="bk_prep_snapshot", use_container_width=True):
            _tmp = os.path.join(tempfile.mkdtemp(), "crawler_snapshot.sqlite3")
            make_db_snapshot(_tmp)
            with open(_tmp, "rb") as _f:
                st.session_state["bk_snapshot_bytes"] = _f.read()
        if st.session_state.get("bk_snapshot_bytes"):
            st.download_button(
                "⬇️ Download database (.sqlite3)", st.session_state["bk_snapshot_bytes"],
                f"crawler_backup_{datetime.now().strftime('%Y%m%d_%H%M')}.sqlite3", "application/x-sqlite3",
                use_container_width=True, key="bk_dl_snapshot",
            )

    # ---- 2. Repository configuration ----
    with st.container(border=True):
        st.markdown("### 2. Repository configuration")
        with st.form("bk_repo_form"):
            r1, r2 = st.columns(2)
            f_data_repo = r1.text_input("Data repo (owner/repo) — jahan database hai", value=rcfg["data_repo"], placeholder="myuser/seo-crawler-data")
            f_branch = r2.text_input("Data branch", value=rcfg["data_branch"])
            r3, r4 = st.columns(2)
            f_path = r3.text_input("Database path in repo", value=rcfg["db_path_in_repo"])
            f_thr = r4.number_input("Storage threshold (MB)", 1, 5000, int(rcfg["storage_threshold_mb"]))
            r5, r6, r7 = st.columns(3)
            f_code_repo = r5.text_input("Workflow repo (khali = data repo)", value=rcfg["code_repo"], placeholder="myuser/seo-crawler")
            f_ref = r6.text_input("Workflow branch / ref", value=rcfg["code_ref"])
            f_wf = r7.text_input("Workflow file", value=rcfg["workflow_file"])
            if st.form_submit_button("💾 Save repository configuration", use_container_width=True):
                save_repo_config({
                    "data_repo": f_data_repo.strip(), "data_branch": f_branch.strip() or "crawler-data",
                    "db_path_in_repo": f_path.strip() or "data/crawler.sqlite3", "code_repo": f_code_repo.strip(),
                    "code_ref": f_ref.strip() or "main", "workflow_file": f_wf.strip() or "auto_crawler.yml",
                    "storage_threshold_mb": int(f_thr),
                })
                st.success("✅ Repository configuration save ho gayi.")
                st.rerun()
        _tok_default = _secret("GITHUB_TOKEN")
        _tok_in = st.text_input(
            "GitHub token (fine-grained PAT — Contents: read, Actions: read/write)", type="password",
            value="", placeholder="Khali chhorein agar st.secrets / env mein GITHUB_TOKEN set hai", key="bk_token",
        )
        gh_token = _tok_in.strip() or _tok_default
        st.caption("Token disk par save nahi hota. Behtar: Streamlit secrets / environment variable `GITHUB_TOKEN`.")

        _data_repo = rcfg["data_repo"]
        _wf_repo = rcfg["code_repo"] or _data_repo
        g1, g2 = st.columns(2)
        with g1:
            if st.button("⬇️ Sync database from data repo", use_container_width=True, key="bk_sync_btn"):
                if not (_data_repo and gh_token):
                    st.error("Data repo aur GitHub token dono chahiye.")
                else:
                    try:
                        with st.spinner("Database download ho raha hai..."):
                            blob = github_download_db(_data_repo, rcfg["data_branch"], rcfg["db_path_in_repo"], gh_token)
                        if not blob.startswith(b"SQLite format 3"):
                            raise RuntimeError("Download hui file valid SQLite database nahi hai.")
                        if os.path.exists(HISTORY_DB):
                            os.replace(HISTORY_DB, HISTORY_DB + ".bak")
                        os.makedirs(os.path.dirname(os.path.abspath(HISTORY_DB)), exist_ok=True)
                        with open(HISTORY_DB, "wb") as _f:
                            _f.write(blob)
                        init_crawler_db()
                        st.session_state.scan_history = load_persistent_history()
                        st.success(f"✅ Database sync ho gaya ({round(len(blob) / 1048576, 2)} MB). Purani copy `.bak` mein mehfooz hai.")
                    except Exception as exc:
                        st.error(f"Sync failed: {str(exc)[:300]}")
        with g2:
            if st.button("📜 Show latest workflow runs", use_container_width=True, key="bk_runs_btn"):
                if not (_wf_repo and gh_token):
                    st.error("Workflow repo aur GitHub token dono chahiye.")
                else:
                    try:
                        st.session_state["bk_runs_df"] = github_latest_runs(_wf_repo, rcfg["workflow_file"], gh_token)
                    except Exception as exc:
                        st.error(f"Could not fetch runs: {str(exc)[:300]}")
        if st.session_state.get("bk_runs_df") is not None:
            st.dataframe(st.session_state["bk_runs_df"], use_container_width=True, hide_index=True,
                         column_config={"URL": st.column_config.LinkColumn("URL")})

        st.markdown("#### ⬆️ Publish local SQLite database (including Pending queue)")
        st.caption("Queue mein add kiye gaye URLs pehle local database mein save hote hain. GitHub Actions ko un tak access dene ke liye workflow trigger karne se pehle yahan database data branch par upload karein.")
        if st.button("⬆️ Push local database to data repo", use_container_width=True, key="bk_push_db_btn"):
            if not (_data_repo and gh_token):
                st.error("Data repo aur GitHub token dono chahiye.")
            elif not os.path.exists(HISTORY_DB):
                st.error("Local database nahi mila. Pehle queue mein URLs add karein ya database initialize karein.")
            else:
                try:
                    _tmp_push = os.path.join(tempfile.mkdtemp(), "crawler_queue_snapshot.sqlite3")
                    make_db_snapshot(_tmp_push)
                    with st.spinner("SQLite snapshot data branch par upload ho raha hai..."):
                        _push_result = github_upload_db(
                            _data_repo, rcfg["data_branch"], rcfg["db_path_in_repo"], gh_token, _tmp_push
                        )
                    st.success("✅ Local database aur Pending queue data branch par upload ho gaye. Ab workflow trigger kar sakte hain.")
                except Exception as exc:
                    st.error(f"Database push failed: {str(exc)[:350]}")

    # ---- 3. Manual workflow trigger ----
    with st.container(border=True):
        st.markdown("### 3. Run crawler now (manual trigger)")
        w1, w2 = st.columns([3, 1])
        _target = w1.text_input("Alternate data repo for this run (optional — manual repo switch)", placeholder="owner/new-data-repo", key="bk_target_repo")
        _maxrt = w2.number_input("Max runtime (min)", 10, 350, 300, key="bk_maxrt")
        if st.button("🚀 Trigger GitHub Actions crawler", type="primary", use_container_width=True, key="bk_dispatch_btn"):
            if not (_wf_repo and gh_token):
                st.error("Workflow repo aur GitHub token dono chahiye (section 2).")
            else:
                try:
                    github_dispatch_workflow(
                        _wf_repo, rcfg["workflow_file"], rcfg["code_ref"],
                        {"target_repo": _target.strip(), "max_runtime_minutes": str(int(_maxrt))},
                        gh_token,
                    )
                    st.success("✅ Workflow trigger ho gaya. Kuch minute baad 'Show latest workflow runs' / Sync use karein.")
                except Exception as exc:
                    st.error(f"Trigger failed: {str(exc)[:300]}")

    # ---- 4. Google Drive (manual only) ----
    with st.container(border=True):
        st.markdown("### 4. Google Drive backup (manual — sirf zaroorat par)")
        st.caption("Workflow Drive par kuch upload nahi karta. Backup sirf is button se hota hai. "
                   "Service-account ko target Drive folder (ya Shared Drive) mein Editor access dein.")
        _sa_info = None
        try:
            if "gcp_service_account" in st.secrets:
                _sa_info = dict(st.secrets["gcp_service_account"])
        except Exception:
            _sa_info = None
        _sa_file = st.file_uploader("Service-account JSON (ya st.secrets['gcp_service_account'] set karein)", type=["json"], key="bk_sa_file")
        if _sa_file is not None:
            try:
                _sa_info = json.loads(_sa_file.getvalue().decode("utf-8"))
            except Exception:
                st.error("Invalid service-account JSON file.")
                _sa_info = None
        dd1, dd2 = st.columns(2)
        _folder = dd1.text_input("Drive folder ID", value=_secret("GDRIVE_FOLDER_ID"), key="bk_drive_folder")
        _fname = dd2.text_input("File name", value=f"seo_crawler_backup_{datetime.now().strftime('%Y%m%d_%H%M')}.sqlite3", key="bk_drive_name")
        _confirm = st.checkbox("Haan, abhi database ka backup Google Drive par upload karna hai", key="bk_drive_confirm")
        if st.button("☁️ Upload backup to Google Drive", use_container_width=True, key="bk_drive_btn"):
            if not _confirm:
                st.error("Pehle confirmation checkbox select karein.")
            elif not _sa_info:
                st.error("Service-account credentials chahiye.")
            elif not os.path.exists(HISTORY_DB):
                st.error("Local database maujood nahi — pehle sync karein.")
            else:
                try:
                    _tmp = os.path.join(tempfile.mkdtemp(), "drive_snapshot.sqlite3")
                    make_db_snapshot(_tmp)
                    with st.spinner("Google Drive par upload ho raha hai..."):
                        _res = upload_snapshot_to_drive(_tmp, _sa_info, _folder.strip(), _fname.strip() or "seo_crawler_backup.sqlite3")
                    st.success(f"✅ Upload ho gaya: {_res.get('name')}")
                    if _res.get("webViewLink"):
                        st.markdown(f"[Drive mein kholein]({_res['webViewLink']})")
                except ImportError:
                    st.error("Google libraries missing hain: `pip install google-api-python-client google-auth`")
                except Exception as exc:
                    st.error(f"Drive upload failed: {str(exc)[:300]}")
