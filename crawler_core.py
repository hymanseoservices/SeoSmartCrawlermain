"""
crawler_core.py — SEO Smart Crawler backend (Streamlit-free).

Saare crawling / backlink / domain / email functions yahan hain, bilkul original code ke mutabiq.
Isay GitHub Actions mein UI ke bina chalaya ja sakta hai:

    python crawler_core.py --config crawl_config.json --db data/crawler.sqlite3
"""
import io
import json
import random
import re
import ipaddress
import socket
import threading
import smtplib
import sqlite3
import os
import time
import traceback
import unicodedata
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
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
)
import pandas as pd
import requests
from bs4 import BeautifulSoup, Comment
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

try:
    import dns.resolver as _dns_resolver
except Exception:
    _dns_resolver = None

# =========================================================
# 1. PAGE & VERSION CONFIGURATION
# =========================================================
VERSION = "23.1"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SMTP_CONFIG_FILE = os.path.join(BASE_DIR, "smtp_config.json")
# CRAWLER_DB_PATH env var se database path badla ja sakta hai (GitHub Actions).
HISTORY_DB = os.environ.get("CRAWLER_DB_PATH") or os.path.join(BASE_DIR, "data", "crawler.sqlite3")

def load_smtp_config() -> dict:
    default_cfg = {
        "smtp_host": "smtp.gmail.com",
        "smtp_port": 587,
        "smtp_user": "",
        "smtp_password": "",
    }
    try:
        if os.path.exists(SMTP_CONFIG_FILE):
            with open(SMTP_CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                default_cfg.update(data)
    except Exception:
        pass
    return default_cfg

def save_smtp_config(cfg: dict):
    with open(SMTP_CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)

BLACKLIST_FILE = os.path.join(BASE_DIR, "domain_blacklist.json")

def load_domain_blacklist() -> list:
    try:
        if os.path.exists(BLACKLIST_FILE):
            with open(BLACKLIST_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            return sorted({str(d).strip().lower() for d in data.get("domains", []) if str(d).strip()})
    except Exception:
        pass
    return []

def save_domain_blacklist(domains) -> None:
    try:
        with open(BLACKLIST_FILE, "w", encoding="utf-8") as f:
            json.dump({"domains": sorted(set(domains))}, f, indent=2)
    except Exception:
        pass

# =========================================================
# 2. CONSTANTS & REGEX RULES
# =========================================================
DEFAULT_DELAY = 0.15
DEFAULT_TIMEOUT = 20
DEFAULT_EMAIL_MAX_PAGES = 25

SOCIAL_DOMAINS = {
    "instagram.com", "facebook.com", "twitter.com", "x.com", "linkedin.com",
    "youtube.com", "youtu.be", "pinterest.com", "tiktok.com", "reddit.com",
    "t.me", "telegram.me", "whatsapp.com", "threads.net", "tumblr.com",
}
SKIP_SEGMENTS = {
    "contact", "contact-us", "about", "about-us", "privacy", "privacy-policy",
    "terms", "login", "register", "cart", "checkout", "tag", "tags", "author",
    "authors", "wp-admin", "wp-login", "wp-content", "wp-json", "feed", "search",
    "account", "my-account", "cookie-policy", "category", "categories", "topic",
    "topics", "page", "pages", "product-category", "product-tag", "comments",
}
ASSET_EXTENSIONS = (
    ".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".pdf", ".zip", ".mp4",
    ".mp3", ".doc", ".docx", ".xls", ".xlsx", ".css", ".js", ".woff", ".woff2",
)
TRACKING_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "gclid", "fbclid", "mc_cid", "mc_eid",
}
MULTI_LEVEL_TLDS = {
    "co.uk", "org.uk", "ac.uk", "gov.uk", "co.in", "net.in", "org.in", "gov.in",
    "com.pk", "net.pk", "org.pk", "edu.pk", "gov.pk", "com.au", "net.au",
    "org.au", "co.nz", "com.br", "com.cn", "co.jp", "co.kr", "com.sg", "com.my",
    "com.tr", "com.sa", "co.za", "com.mx", "com.ar", "com.ng", "com.bd", "com.ph",
    "com.vn", "com.eg", "com.ua",
}
CHALLENGE_MARKERS = (
    "just a moment", "checking your browser before accessing", "verify you are human",
    "cf-browser-verification", "attention required! | cloudflare",
    "enable javascript and cookies to continue", "ddos-guard", "sucuri website firewall",
)
SHARE_URL_PATTERNS = (
    "sharer.php", "/share", "intent/tweet", "sharearticle", "api.whatsapp.com/send",
    "t.me/share", "pinterest.com/pin/create",
)
SHARE_TEXT_MARKERS = (
    "share this", "share post", "share article", "share on", "tweet", "pin it", "like & share",
)
EMAIL_REGEX = re.compile(
    r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@"
    r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+",
    re.IGNORECASE,
)
EMAIL_FORMAT_REGEX = re.compile(
    r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@"
    r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$"
)
FREE_MAIL_DOMAINS = {
    "gmail.com", "googlemail.com", "yahoo.com", "hotmail.com", "outlook.com", "live.com",
    "icloud.com", "aol.com", "proton.me", "protonmail.com", "yandex.com", "mail.com", "gmx.com",
    "zoho.com", "msn.com", "rediffmail.com", "ymail.com",
}
STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has", "have",
    "he", "her", "his", "if", "in", "into", "is", "it", "its", "of", "on", "or",
    "our", "out", "so", "that", "the", "their", "them", "then", "there", "these",
    "they", "this", "to", "up", "was", "we", "were", "what", "when", "where",
    "which", "who", "will", "with", "you", "your", "can", "all", "more", "most",
    "other", "some", "such", "than", "too", "very", "just", "also", "about",
}
VENDOR_GUEST_POST_PHRASES = (
    "write for us", "write-for-us", "guest post", "guest-post", "guest posting",
    "submit a guest post", "submit guest post", "submit an article", "submit article",
    "sponsored post", "sponsored article", "paid post", "link insertion",
    "buy backlinks", "contributor guidelines", "become a contributor",
    "accepting guest posts", "advertise with us", "editorial guidelines",
)
MULTI_NICHE_CLUSTERS = {
    "crypto": ("crypto", "cryptocurrency", "bitcoin", "blockchain", "forex", "trading"),
    "tech_coding": ("coding", "programming", "software", "cloud computing", "cybersecurity", "ai", "technology"),
    "fashion_beauty": ("fashion", "beauty", "skincare", "makeup", "style", "lifestyle"),
    "health_fitness": ("health", "fitness", "wellness", "medical", "nutrition", "cbd"),
    "casino_gaming": ("casino", "gambling", "betting", "poker", "slots", "gaming", "esports"),
    "finance_biz": ("finance", "business", "real estate", "marketing", "seo", "insurance"),
}
UNLIMITED = 10 ** 9
TIER_LIMITS = {
    "Unlimited": {"max_pages": UNLIMITED, "max_articles": UNLIMITED, "max_bulk_urls": UNLIMITED},
}

# =========================================================
# 4. HTTP SESSION & RETRIES
# =========================================================
def create_session() -> requests.Session:
    session = requests.Session()
    session.headers.update(
        {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        }
    )
    retry = Retry(
        total=2,
        connect=2,
        read=2,
        backoff_factor=0.6,
        status_forcelist=[500, 502, 503, 504],
        allowed_methods=frozenset(["GET", "HEAD"]),
        respect_retry_after_header=True,
        raise_on_status=False,
    )
    adapter = HTTPAdapter(max_retries=retry, pool_connections=32, pool_maxsize=32)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    return session

SESSION = create_session()

# =========================================================
# 5. URL & ROOT DOMAIN UTILITIES
# =========================================================
def normalize_url(url):
    if not url:
        return None
    try:
        cleaned = urldefrag(str(url).strip())[0]
        parsed = urlparse(cleaned)
        if parsed.scheme.lower() not in ("http", "https"):
            return None
        if not parsed.netloc:
            return None
        host = parsed.netloc.lower()
        path = re.sub(r"/{2,}", "/", parsed.path or "/")
        query_items = []
        for key, values in parse_qs(parsed.query, keep_blank_values=True).items():
            if key.lower() not in TRACKING_PARAMS:
                for value in values:
                    query_items.append((key, value))
        return urlunparse(
            (parsed.scheme.lower(), host, path.rstrip("/") or "/", "", urlencode(query_items), "")
        )
    except Exception:
        return None

def ensure_url(url):
    raw = str(url or "").strip()
    if not raw:
        return None
    if not re.match(r"^https?://", raw, re.IGNORECASE):
        raw = "https://" + raw
    return normalize_url(raw)

def get_host(url) -> str:
    if not url:
        return ""
    target = str(url).strip()
    if "://" not in target:
        target = "https://" + target
    try:
        hostname = urlparse(target).hostname or ""
    except Exception:
        hostname = ""
    return hostname.lower().removeprefix("www.")

def get_root_domain(url_or_host) -> str:
    host = get_host(url_or_host)
    if not host:
        return ""
    if re.fullmatch(r"\d{1,3}(?:\.\d{1,3}){3}", host):
        return host
    parts = [p for p in host.split(".") if p]
    if len(parts) <= 2:
        return host
    last_two = ".".join(parts[-2:])
    if last_two in MULTI_LEVEL_TLDS and len(parts) >= 3:
        return ".".join(parts[-3:])
    return last_two

def same_domain(url, base_url) -> bool:
    host = get_host(url)
    base = get_host(base_url)
    return bool(host and base and (host == base or host.endswith("." + base)))

def is_asset(url) -> bool:
    try:
        return urlparse(str(url)).path.lower().endswith(ASSET_EXTENSIONS)
    except Exception:
        return False

def clean_text(value) -> str:
    return " ".join(str(value or "").split())

# =========================================================
# 6. REQUEST HANDLER & BROWSER FALLBACK
# =========================================================
def _looks_like_challenge(html_or_text: str) -> bool:
    sample = (html_or_text or "")[:12000].lower()
    return any(marker in sample for marker in CHALLENGE_MARKERS)

def fetch_response(url, delay=DEFAULT_DELAY, timeout=DEFAULT_TIMEOUT):
    if delay > 0:
        time.sleep(float(delay))
    try:
        response = SESSION.get(url, timeout=timeout, allow_redirects=True)
        if response.status_code in (403, 429):
            time.sleep(3.0)
            retry_resp = SESSION.get(url, timeout=timeout, allow_redirects=True)
            if retry_resp.status_code < 400:
                response = retry_resp
            else:
                return None, f"HTTP {response.status_code} (Challenge/Rate-limit)"
        if response.status_code >= 400:
            return None, f"HTTP {response.status_code}"
        content_type = response.headers.get("Content-Type", "").lower()
        if content_type and not any(t in content_type for t in ("html", "xml", "text", "json")):
            return None, "Unsupported content type"
        if "html" in content_type and _looks_like_challenge(response.text):
            return None, "Bot/Cloudflare challenge page detected"
        return response, None
    except requests.RequestException as exc:
        return None, str(exc)[:250]

def fetch_soup(url, delay=DEFAULT_DELAY, timeout=DEFAULT_TIMEOUT):
    response, error = fetch_response(url, delay=delay, timeout=timeout)
    if not response:
        return None, None, error
    return BeautifulSoup(response.content, "html.parser"), response, None

def browser_fetch_soup(url, timeout_ms=30000):
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            launch_options = {"headless": True}
            # Honour the same optional proxy for the Playwright fallback too.
            active_proxy = (SESSION.proxies or {}).get("https") or (SESSION.proxies or {}).get("http")
            if active_proxy:
                proxy_parts = urlparse(active_proxy)
                proxy_server = f"{proxy_parts.scheme}://{proxy_parts.hostname}:{proxy_parts.port}"
                proxy_config = {"server": proxy_server}
                if proxy_parts.username:
                    proxy_config["username"] = unquote(proxy_parts.username)
                if proxy_parts.password:
                    proxy_config["password"] = unquote(proxy_parts.password)
                launch_options["proxy"] = proxy_config
            browser = p.chromium.launch(**launch_options)
            page = browser.new_page()
            page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
            page.wait_for_timeout(1500)
            html = page.content()
            if _looks_like_challenge(html):
                for _ in range(5):
                    page.wait_for_timeout(2000)
                    html = page.content()
                    if not _looks_like_challenge(html):
                        break
            try:
                page.evaluate("window.scrollTo(0, document.body.scrollHeight * 0.6)")
                page.wait_for_timeout(800)
                html = page.content()
            except Exception:
                pass
            browser.close()
        if _looks_like_challenge(html):
            return None
        return BeautifulSoup(html, "html.parser")
    except Exception:
        return None

def smart_fetch_soup(url, delay, use_browser, timeout=DEFAULT_TIMEOUT):
    soup, response, error = fetch_soup(url, delay=delay, timeout=timeout)
    if not soup and use_browser:
        browser_soup = browser_fetch_soup(url)
        if browser_soup:
            return browser_soup, response, None
        if error and "challenge" in error.lower():
            return None, response, f"{error} (Browser fallback could not pass challenge)"
    return soup, response, error

# =========================================================
# 7. "CHROME" DETECTION (menu / header / sidebar / footer / related / share)
# =========================================================
_SAFE_PREFIXES = (
    "has-", "with-", "no-", "without-", "elementor-", "et_pb", "page-template",
    "layout-", "is-", "type-", "format-", "status-", "category-", "tag-",
    "wp-singular", "single-", "archive", "woocommerce", "theme-",
)
CHROME_TOKEN_RE = re.compile(
    r"sidebar|side-bar|widget|menu|navbar|navigation|(?:^|[-_])nav(?:$|[-_])|footer|masthead|"
    r"site-header|page-header|breadcrumb|related|popular|trending|recent-post|recommended|"
    r"newsletter|subscribe|share|sharing|social|comment|respond|pagination|pager|cookie|"
    r"advert|promo|tagcloud|topbar|top-bar|offcanvas|latest-posts|wp-block-latest|yarpp|"
    r"author-box|author-bio|about-author|post-navigation|post-nav|nav-previous|nav-next|"
    r"entry-meta|entry-footer|post-meta|post-tags|tags-links|cat-links|byline|sharedaddy|"
    r"addtoany|a2a_|heateor|essb|swp_|disqus|wpd-|jp-relatedposts|td-post-sharing|"
    r"td-post-next-prev|modal|popup|sticky-bar|ad-slot|adsbygoogle"
)
ELEMENTOR_CHROME_RE = re.compile(
    r"elementor-location-(?:header|footer)|elementor-widget-(?:nav-menu|sidebar|wp-widget|"
    r"breadcrumbs|share-buttons|post-navigation|search-form|social-icons|author-box|post-comments)"
)
RELAXED_CHROME_RE = re.compile(
    r"sidebar|widget-area|widget|secondary|menu|main-menu|site-footer|site-header|footer|masthead"
)

def _node_tokens(node):
    try:
        classes = node.get("class") or []
        if isinstance(classes, str):
            classes = classes.split()
        node_id = node.get("id") or ""
    except Exception:
        return []
    tokens = [str(c).lower() for c in classes]
    if node_id:
        tokens.append(str(node_id).lower())
    return tokens

def _chrome_tokens(node, strict=True) -> bool:
    for token in _node_tokens(node):
        if strict:
            if ELEMENTOR_CHROME_RE.search(token):
                return True
            if token.startswith(_SAFE_PREFIXES):
                continue
            if CHROME_TOKEN_RE.search(token):
                return True
        else:
            if token.startswith(_SAFE_PREFIXES):
                continue
            if RELAXED_CHROME_RE.fullmatch(token):
                return True
    return False

def in_chrome(tag, strict=True) -> bool:
    try:
        in_article = tag.find_parent("article") is not None
        for parent in tag.parents:
            name = (getattr(parent, "name", None) or "").lower()
            if name in ("[document]", "html", "body"):
                break
            if name in ("nav", "aside", "footer"):
                return True
            if name == "header" and not in_article:
                return True
            if _chrome_tokens(parent, strict):
                return True
    except Exception:
        return False
    return False

# =========================================================
# 8. PAGINATION DETECTION
# =========================================================
PAGE_PATH_RE = re.compile(r"^(.*?)/(page|pages)/(\d+)/?$", re.IGNORECASE)
PAGE_QUERY_KEYS = ("paged", "page", "pg", "pagenum", "page_num", "pageno", "pagenumber")

def _page_key(netloc, path, query_items):
    return (
        netloc.lower().removeprefix("www.")
        + path.rstrip("/")
        + "?"
        + urlencode(sorted(query_items))
    )

def _split_page_url(url):
    p = urlparse(url)
    q = parse_qs(p.query, keep_blank_values=True)
    items = [(k, v) for k, vals in q.items() for v in vals]
    m = PAGE_PATH_RE.match(p.path)
    if m:
        return _page_key(p.netloc, m.group(1) or "", items), int(m.group(3)), ("path", m.group(2).lower())
    for key in PAGE_QUERY_KEYS:
        vals = q.get(key)
        if vals and vals[0].isdigit():
            rest = [(k, v) for k, v in items if k != key]
            return _page_key(p.netloc, p.path, rest), int(vals[0]), ("query", key)
    return _page_key(p.netloc, p.path, items), None, None

def _page_one_url(url):
    p = urlparse(url)
    m = PAGE_PATH_RE.match(p.path)
    if m:
        return normalize_url(urlunparse((p.scheme, p.netloc, m.group(1) or "/", "", p.query, "")))
    q = parse_qs(p.query, keep_blank_values=True)
    for key in PAGE_QUERY_KEYS:
        if key in q:
            q.pop(key)
            return normalize_url(
                urlunparse((p.scheme, p.netloc, p.path, "", urlencode(q, doseq=True), ""))
            )
    return url

def make_page_url(first_url, pattern, n):
    if n <= 1 or not pattern:
        return first_url
    p = urlparse(first_url)
    kind, token = pattern
    if kind == "path":
        path = p.path.rstrip("/") + f"/{token}/{n}/"
        return urlunparse((p.scheme, p.netloc, path, "", p.query, ""))
    q = parse_qs(p.query, keep_blank_values=True)
    q[token] = [str(n)]
    return urlunparse((p.scheme, p.netloc, p.path, "", urlencode(q, doseq=True), ""))

PAGINATION_RE = re.compile(r"pagina|pager|page-numbers|nav-links|pagenavi|paging|page-nav")

def _in_pagination_zone(tag) -> bool:
    for parent in tag.parents:
        if _node_tokens_match(parent) or PAGINATION_RE.search(
            (str(parent.get("aria-label", "")) + " " + str(parent.get("role", ""))).lower()
        ):
            return True
    return False

def _node_tokens_match(node) -> bool:
    return any(PAGINATION_RE.search(t) for t in _node_tokens(node))

def detect_pagination(soup, page_url):
    cur_key, _, _ = _split_page_url(page_url)
    max_n, pattern = 1, None
    for a in soup.find_all("a", href=True):
        href = normalize_url(urljoin(page_url, a["href"]))
        if not href or not same_domain(href, page_url):
            continue
        key, n, pat = _split_page_url(href)
        if n is None or key != cur_key:
            continue
        if in_chrome(a, True) and not _in_pagination_zone(a):
            continue
        max_n = max(max_n, n)
        pattern = pattern or pat
    return max_n, pattern

def _page_text_next(tag):
    return clean_text(tag.get_text(" ", strip=True)).lower()

def find_next_page(soup, current_url, page_number):
    ranked = []
    for tag in soup.find_all("a", href=True):
        href = normalize_url(urljoin(current_url, tag["href"]))
        if not href or href == normalize_url(current_url) or not same_domain(href, current_url):
            continue
        rel = tag.get("rel", [])
        rel_text = " ".join(rel).lower() if isinstance(rel, list) else str(rel).lower()
        text = _page_text_next(tag)
        classes = " ".join(tag.get("class", [])).lower()
        aria = str(tag.get("aria-label", "")).lower()
        combined = " ".join((text, rel_text, aria, classes))
        if "next" in rel_text or re.search(r"\b(next|older posts|older entries|load more)\b", combined):
            ranked.append((10, href))
        elif text in ("›", "»", "→"):
            ranked.append((8, href))
    if ranked:
        ranked.sort(key=lambda item: item[0], reverse=True)
        return ranked[0][1]
    return None

def detect_total_pages(category_url, delay=DEFAULT_DELAY, use_browser=False,
                       hard_cap=1000, chain_cap=200, progress_cb=None):
    say = progress_cb or (lambda msg: None)
    start = ensure_url(category_url)
    if not start:
        return None, "Invalid URL"
    first_url = _page_one_url(start) or start
    say(f"Loading first page: {first_url}")
    soup, resp, err = smart_fetch_soup(first_url, delay, use_browser)
    if not soup:
        return None, err or "Could not load the page"
    real = normalize_url(resp.url) if resp else first_url
    if real and _split_page_url(real)[1] is None:
        first_url = real
    max_n, pattern = detect_pagination(soup, first_url)
    load_more = bool(
        soup.find(attrs={"class": re.compile(r"load-?more|infinite|ajax-?pag", re.I)})
        or soup.find(string=re.compile(r"^\s*load more\s*$", re.I))
    )
    info = {
        "first_url": first_url,
        "pattern": pattern,
        "total": max(1, max_n),
        "mode": "pattern" if pattern else "single",
        "chain": None,
        "exact": True,
        "load_more": load_more,
    }
    if pattern:
        total, tries, fails = max(1, max_n), 0, 0
        while tries < 30 and total < hard_cap:
            tries += 1
            say(f"Verifying page {total}...")
            url = make_page_url(first_url, pattern, total)
            s, r, _ = smart_fetch_soup(url, delay, use_browser)
            if not s:
                fails += 1
                if fails > 3 or total <= 1:
                    break
                total -= 1
                continue
            real_url = normalize_url(r.url) if r else url
            m, _ = detect_pagination(s, real_url)
            if m > total:
                total = m
                continue
            break
        info["total"] = min(max(1, total), hard_cap)
        return info, None
    nxt = find_next_page(soup, first_url, 1)
    if nxt:
        chain, seen, cur, exact = [first_url], {first_url}, nxt, True
        while cur and cur not in seen:
            if len(chain) >= chain_cap:
                exact = False
                break
            say(f"Counting pages by following 'Next'... {len(chain) + 1}")
            s, r, _ = smart_fetch_soup(cur, delay, use_browser)
            if not s:
                break
            real_url = normalize_url(r.url) if r else cur
            seen.add(cur)
            chain.append(real_url)
            cur = find_next_page(s, real_url, len(chain))
        info.update(mode="chain", chain=chain, total=len(chain), exact=exact)
    return info, None

def get_page_url(info, n):
    if info.get("pattern"):
        return make_page_url(info["first_url"], info["pattern"], n)
    chain = info.get("chain")
    if chain and 1 <= n <= len(chain):
        return chain[n - 1]
    return info["first_url"]

# =========================================================
# 9. ARTICLE LINKS FROM CATEGORY PAGES
# =========================================================
QUERY_REJECT_KEYS = {"paged", "page", "pg", "s", "cat", "tag", "author", "orderby", "order", "filter", "sort"}

def is_article_url(url, category_url) -> bool:
    if not url or is_asset(url) or not same_domain(url, category_url):
        return False
    p = urlparse(url)
    path = p.path.lower().strip("/")
    query = parse_qs(p.query)
    if not path:
        return bool(query.get("p") or query.get("post"))
    if QUERY_REJECT_KEYS.intersection(k.lower() for k in query):
        return False
    cat_path = re.sub(r"(^|/)(page|pages)/\d+$", "", urlparse(category_url).path.lower().strip("/"))
    if path == cat_path or cat_path.startswith(path + "/"):
        return False
    check_path = path[len(cat_path) + 1:] if cat_path and path.startswith(cat_path + "/") else path
    if any(seg in SKIP_SEGMENTS for seg in check_path.split("/")):
        return False
    return True

def _looks_like_post_url(url) -> bool:
    path = urlparse(url).path.lower().strip("/")
    last = path.split("/")[-1] if path else ""
    return bool(
        re.search(r"/\d{4}/\d{1,2}/", "/" + path + "/")
        or last.count("-") >= 2
        or last.endswith((".html", ".htm"))
    )

_TITLE_SELECTORS = (
    "h1 a[href]", "h2 a[href]", "h3 a[href]", "h4 a[href]",
    ".entry-title a[href]", ".post-title a[href]", "a[rel~=bookmark]",
)

def _card_link(card):
    for selector in _TITLE_SELECTORS:
        for a in card.select(selector):
            if a.get("href"):
                return a
    for a in card.find_all("a", href=True):
        if len(clean_text(a.get_text(" ", strip=True))) >= 20:
            return a
    return card.find("a", href=True)

def _anchor_title(a, url):
    title = clean_text(a.get_text(" ", strip=True))
    if not title:
        title = clean_text(a.get("title", ""))
    if not title:
        img = a.find("img")
        title = clean_text(img.get("alt", "")) if img else ""
    if not title:
        slug = urlparse(url).path.strip("/").split("/")[-1]
        title = slug.replace("-", " ").replace("_", " ").title()
    return title

def _extract_from_root(root, page_url, category_url, strict):
    results, seen = [], set()
    def add(a, require_post_like=False):
        url = normalize_url(urljoin(page_url, a.get("href", "")))
        if not url or url in seen or not is_article_url(url, category_url):
            return
        if require_post_like and not _looks_like_post_url(url):
            return
        if in_chrome(a, strict):
            return
        seen.add(url)
        results.append({"Article URL": url, "Title": _anchor_title(a, url)})
    for card in root.find_all("article"):
        if in_chrome(card, strict):
            continue
        link = _card_link(card)
        if link:
            add(link)
    if not results:
        for a in root.select("h1 a[href], h2 a[href], h3 a[href], h4 a[href]"):
            add(a)
    if not results:
        for a in root.find_all("a", href=True):
            if len(clean_text(a.get_text(" ", strip=True))) >= 20:
                add(a, require_post_like=True)
    return results

def extract_listing_articles(soup, page_url, category_url):
    main = (
        soup.find("main")
        or soup.find(attrs={"role": "main"})
        or soup.find(id=re.compile(r"^(content|primary|main)$", re.I))
    )
    roots = [r for r in (main, soup.body or soup) if r is not None]
    for strict in (True, False):
        for root in roots:
            found = _extract_from_root(root, page_url, category_url, strict)
            if found:
                return found
    return []

def collect_articles(info, page_from, page_to, article_limit, delay, use_browser, progress_cb=None):
    category_url = info["first_url"]
    rows, errors = [], []
    seen, counts = set(), {}
    scanned = 0
    total_steps = max(1, page_to - page_from + 1)
    for step, n in enumerate(range(page_from, page_to + 1), start=1):
        url = get_page_url(info, n)
        soup, resp, err = smart_fetch_soup(url, delay, use_browser)
        if not soup:
            errors.append(f"Page {n} ({url}): {err or 'could not load'}")
            if err and "404" in err:
                break
            continue
        real_url = normalize_url(resp.url) if resp else url
        if n > 1 and info.get("pattern"):
            landed = _split_page_url(real_url)[1] or 1
            if landed != n:
                errors.append(f"Page {n} redirected to page {landed}; stopped.")
                break
        scanned += 1
        for item in extract_listing_articles(soup, real_url, category_url):
            u = item["Article URL"]
            counts[u] = counts.get(u, 0) + 1
            if u in seen:
                continue
            seen.add(u)
            rows.append({"Page": n, "Title": item["Title"], "Article URL": u})
        if progress_cb:
            progress_cb(int(100 * step / total_steps), f"Page {n} done: {len(rows)} articles found so far")
        if len(rows) >= article_limit:
            rows = rows[:article_limit]
            break
    if scanned >= 3:
        threshold = max(3, int(round(scanned * 0.7)))
        sitewide = {u for u, c in counts.items() if c >= threshold}
        rows = [r for r in rows if r["Article URL"] not in sitewide]
    return rows, errors, scanned

# =========================================================
# 10. BACKLINK EXTRACTION
# =========================================================
BODY_SELECTORS = (
    "[itemprop='articleBody']", ".wp-block-post-content", ".entry-content", ".post-content",
    ".td-post-content", ".article-content", ".article-body", ".post-body",
    ".single-post-content", ".elementor-widget-theme-post-content", ".blog-content",
    ".story-body", ".content__body", ".post__content", ".post-entry", ".blog-post-content",
    ".single-content", ".prose", ".rich-text", ".markdown-body", ".entry",
)

def find_article_body(soup):
    for selector in BODY_SELECTORS:
        best, best_len = None, 0
        try:
            nodes = soup.select(selector)
        except Exception:
            continue
        for node in nodes:
            if in_chrome(node, True):
                continue
            length = len(node.get_text(" ", strip=True))
            if length > best_len:
                best, best_len = node, length
        if best is not None and best_len >= 200:
            return best
    best, best_score = None, 0
    for node in soup.find_all(["article", "main", "div", "section"]):
        if in_chrome(node, True):
            continue
        score = sum(len(p.get_text(" ", strip=True)) for p in node.find_all("p", recursive=False))
        if score > best_score:
            best, best_score = node, score
    if best is not None and best_score >= 300:
        return best
    return soup.find("article") or soup.find("main") or soup.body or soup

def clean_body(content):
    for tag in list(content.find_all(["script", "style", "noscript", "svg", "iframe", "nav",
                                      "aside", "footer", "header", "button", "template"])):
        tag.extract()
    for form in list(content.find_all("form")):
        if form.find(["input", "textarea", "select"]):
            form.extract()
    marked = [n for n in content.find_all(True) if n is not content and _chrome_tokens(n, True)]
    for node in marked:
        node.extract()

def _is_share_or_ui_link(href: str, anchor: str) -> bool:
    href_l = (href or "").lower()
    anchor_l = (anchor or "").strip().lower()
    if any(p in href_l for p in SHARE_URL_PATTERNS):
        return True
    return any(m in anchor_l for m in SHARE_TEXT_MARKERS)

def extract_backlinks(article_url, delay=DEFAULT_DELAY, use_browser=False):
    soup, resp, error = smart_fetch_soup(article_url, delay, use_browser)
    if not soup:
        return [], error or "Page could not load"
    base_url = normalize_url(resp.url) if resp else article_url
    article_root = get_root_domain(base_url) or get_root_domain(article_url)
    h1 = soup.find("h1")
    title = clean_text(h1.get_text(" ", strip=True)) if h1 else clean_text(
        soup.title.get_text(" ", strip=True) if soup.title else ""
    )
    content = find_article_body(soup)
    if content is None:
        return [], "Article content container not found"
    clean_body(content)
    records = {}
    for tag in content.find_all("a", href=True):
        href = str(tag.get("href") or "").strip()
        if not href or href.lower().startswith(("#", "mailto:", "tel:", "javascript:", "data:")):
            continue
        anchor = clean_text(tag.get_text(" ", strip=True))
        if not anchor:
            img = tag.find("img")
            anchor = f"[Image] {clean_text(img.get('alt', ''))}".strip() if img else "[No Text]"
        if _is_share_or_ui_link(href, anchor):
            continue
        full_url = normalize_url(urljoin(base_url, href))
        if not full_url or is_asset(full_url):
            continue
        root = get_root_domain(full_url)
        if not root or root == article_root:
            continue
        host = get_host(full_url)
        if any(host == s or host.endswith("." + s) for s in SOCIAL_DOMAINS):
            continue
        rel = tag.get("rel") or []
        rel_tokens = {str(t).lower() for t in rel} if isinstance(rel, list) else set(str(rel).lower().split())
        link_type = "NoFollow" if rel_tokens & {"nofollow", "sponsored", "ugc"} else "DoFollow"
        holder = tag.find_parent(["p", "li", "td", "blockquote", "h2", "h3", "h4"])
        context = clean_text(holder.get_text(" ", strip=True))[:180] if holder else ""
        key = (full_url, anchor, link_type)
        records[key] = {
            "Backlink URL": full_url,
            "Anchor Text": anchor,
            "Source Article URL": article_url,
            "Type": link_type,
            "Target Domain": host,
            "Root Domain": root,
            "Article Title": title,
            "Context": context,
        }
    return list(records.values()), None

# =========================================================
# 10B. LIVE BACKLINK VERIFICATION ENGINE
# =========================================================
VERIFY_TIMEOUT = 10
VERIFY_MAX_REDIRECTS = 5
VERIFY_WORKERS_DEFAULT = 8

def _verification_url_is_public(url):
    try:
        parsed = urlparse(str(url or ""))
        if parsed.scheme.lower() not in ("http", "https") or not parsed.hostname:
            return False, "Invalid URL or unsupported scheme"
        if parsed.username or parsed.password:
            return False, "URLs containing credentials are not allowed"
        host = parsed.hostname.rstrip(".").lower()
        if host in {"localhost", "localhost.localdomain"} or host.endswith(".localhost") or host.endswith(".local"):
            return False, "Local host is not allowed"
        try:
            ip = ipaddress.ip_address(host)
            addresses = [ip]
        except ValueError:
            try:
                addresses = [ipaddress.ip_address(item[4][0]) for item in socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)]
            except Exception:
                return False, "Hostname could not be resolved"
        if not addresses or any(not (a.is_global and not a.is_private and not a.is_loopback and not a.is_link_local and not a.is_reserved and not a.is_multicast and not a.is_unspecified) for a in addresses):
            return False, "Private or non-public IP address is not allowed"
        return True, ""
    except Exception:
        return False, "Invalid URL"

def verify_single_backlink(url, timeout=VERIFY_TIMEOUT, max_redirects=VERIFY_MAX_REDIRECTS):
    started = time.perf_counter()
    checked_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    current = normalize_url(url)
    result = {
        "Backlink Status": "Unknown", "HTTP Status Code": "", "Final URL": "",
        "Last Checked": checked_at, "Response Time (ms)": "", "Verification Note": "",
    }
    if not current:
        result["Verification Note"] = "Invalid URL"
        return result
    try:
        redirects = 0
        method = "HEAD"
        while True:
            allowed, reason = _verification_url_is_public(current)
            if not allowed:
                result["Backlink Status"] = "Blocked"
                result["Verification Note"] = reason
                break
            try:
                response = SESSION.request(method, current, timeout=timeout, allow_redirects=False, stream=True)
            except requests.RequestException as exc:
                if method == "HEAD":
                    method = "GET"
                    continue
                result["Backlink Status"] = "Unknown"
                result["Verification Note"] = f"Request failed: {str(exc)[:160]}"
                break
            code = int(response.status_code)
            result["HTTP Status Code"] = code
            location = response.headers.get("Location", "")
            if code in (301, 302, 303, 307, 308) and location:
                response.close()
                if redirects >= max_redirects:
                    result["Backlink Status"] = "Redirect Limit"
                    result["Verification Note"] = f"More than {max_redirects} redirects"
                    break
                next_url = normalize_url(urljoin(current, location))
                if not next_url:
                    result["Backlink Status"] = "Unknown"
                    result["Verification Note"] = "Invalid redirect destination"
                    break
                current = next_url
                redirects += 1
                result["Backlink Status"] = "Redirect"
                continue
            if method == "HEAD" and code in (400, 403, 405, 501):
                response.close()
                if code in (405, 501):
                    method = "GET"
                    continue
                if code == 403:
                    result["Backlink Status"] = "Blocked / Uncertain"
                    result["Verification Note"] = "HTTP 403; server denied verification"
                    break
                result["Backlink Status"] = "Uncertain"
                result["Verification Note"] = f"HTTP {code}; target restricts automated checks"
                break
            response.close()
            if 200 <= code < 300:
                result["Backlink Status"] = "Redirect" if redirects else "Live"
                if redirects:
                    result["Verification Note"] = f"Resolved after {redirects} redirect(s)"
            elif code == 429:
                result["Backlink Status"] = "Blocked / Uncertain"
                result["Verification Note"] = "HTTP 429 rate limited"
            elif 400 <= code < 500:
                result["Backlink Status"] = "Broken"
                result["Verification Note"] = f"HTTP {code}"
            elif code >= 500:
                result["Backlink Status"] = "Server Error / Uncertain"
                result["Verification Note"] = f"HTTP {code}"
            else:
                result["Backlink Status"] = "Unknown"
                result["Verification Note"] = f"Unexpected HTTP {code}"
            break
        result["Final URL"] = current
    except Exception as exc:
        result["Backlink Status"] = "Unknown"
        result["Verification Note"] = str(exc)[:180]
        result["Final URL"] = current or ""
    finally:
        result["Response Time (ms)"] = round((time.perf_counter() - started) * 1000, 1)
    return result

def verify_backlink_dataframe(df, workers=VERIFY_WORKERS_DEFAULT):
    if df is None or df.empty or "Backlink URL" not in df.columns:
        return df.copy() if isinstance(df, pd.DataFrame) else pd.DataFrame()
    urls = list(dict.fromkeys(str(u).strip() for u in df["Backlink URL"].fillna("") if str(u).strip()))
    verified = {}
    with ThreadPoolExecutor(max_workers=max(1, min(int(workers), 16))) as pool:
        futures = {pool.submit(verify_single_backlink, u): u for u in urls}
        for future in as_completed(futures):
            url = futures[future]
            try:
                verified[url] = future.result()
            except Exception as exc:
                verified[url] = {
                    "Backlink Status": "Unknown", "HTTP Status Code": "", "Final URL": "",
                    "Last Checked": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "Response Time (ms)": "", "Verification Note": str(exc)[:180],
                }
    out = df.copy()
    for col in ["Backlink Status", "HTTP Status Code", "Final URL", "Last Checked", "Response Time (ms)", "Verification Note"]:
        out[col] = out["Backlink URL"].map(lambda u: verified.get(str(u).strip(), {}).get(col, ""))
    return out

BACKLINK_COLUMNS = [
    "Backlink URL", "Anchor Text", "Source Article URL", "Type",
    "Target Domain", "Root Domain", "Article Title", "Context",
]

# =========================================================
# 11. UNIQUE BACKLINK DOMAIN FINDER ENGINE
# =========================================================
def parse_raw_url_list(raw_lines):
    urls = []
    for line in raw_lines:
        cleaned = str(line or "").strip().strip('"').strip("'")
        if not cleaned:
            continue
        if cleaned.lower() in ("url", "backlink url", "website", "website url"):
            continue
        normalized = ensure_url(cleaned)
        if normalized:
            urls.append(normalized)
    return list(dict.fromkeys(urls))

def group_urls_by_root_domain(url_items):
    normalized_items = []
    for item in url_items:
        if isinstance(item, dict):
            raw_url = item.get("Backlink URL") or item.get("URL") or ""
            anchor = item.get("Anchor Text", "")
            source = item.get("Source Article URL", "")
            link_type = item.get("Type", "")
        else:
            raw_url, anchor, source, link_type = str(item), "", "", ""
        norm = ensure_url(raw_url)
        if not norm:
            continue
        host = get_host(norm)
        root_domain = get_root_domain(norm)
        if not root_domain:
            continue
        normalized_items.append(
            {
                "Original URL": norm, "Host": host, "Root Domain": root_domain,
                "Anchor Text": anchor, "Source Article URL": source, "Type": link_type,
            }
        )
    grouped_map = {}
    for entry in normalized_items:
        grouped_map.setdefault(entry["Root Domain"], []).append(entry)
    unique_rows, duplicate_rows, all_grouped_rows = [], [], []
    for rd, entries in grouped_map.items():
        first = entries[0]
        hosts_seen = list(dict.fromkeys(e["Host"] for e in entries if e["Host"]))
        pages_seen = list(dict.fromkeys(e["Original URL"] for e in entries))
        unique_rows.append(
            {
                "Root Domain": rd,
                "Representative URL": first["Original URL"],
                "Matched URLs Count": len(entries),
                "Distinct Page URLs": len(pages_seen),
                "Subdomains / Hosts": ", ".join(hosts_seen),
                "All Matched URLs": " | ".join(pages_seen),
                "Status": "Unique (Kept)",
            }
        )
        for idx, entry in enumerate(entries, start=1):
            is_first = idx == 1
            all_grouped_rows.append(
                {
                    "Root Domain": rd, "Group Order": idx,
                    "Backlink URL": entry["Original URL"], "Host": entry["Host"],
                    "Grouping Status": "Primary Kept" if is_first else "Same Root Domain (Grouped)",
                    "Anchor Text": entry["Anchor Text"],
                    "Source Article URL": entry["Source Article URL"], "Type": entry["Type"],
                }
            )
            if not is_first:
                duplicate_rows.append(
                    {
                        "Root Domain": rd, "Primary Kept URL": first["Original URL"],
                        "Duplicate / Same-Domain URL": entry["Original URL"], "Host": entry["Host"],
                        "Anchor Text": entry["Anchor Text"],
                        "Source Article URL": entry["Source Article URL"], "Type": entry["Type"],
                    }
                )
    summary = {
        "total_urls": len(normalized_items),
        "unique_domains": len(unique_rows),
        "duplicate_domain_urls": len(duplicate_rows),
    }
    return pd.DataFrame(unique_rows), pd.DataFrame(duplicate_rows), pd.DataFrame(all_grouped_rows), summary

# =========================================================
# 11B. KEYWORD RESEARCH ENGINE
# =========================================================
def classify_keyword_intent(kw: str) -> str:
    low = (kw or "").lower().strip()
    if any(w in low for w in ("buy", "price", "pricing", "cheap", "discount", "coupon", "deal", "order", "hire", "service", "agency")):
        return "Transactional"
    if any(w in low for w in ("best", "top", "vs", "versus", "review", "reviews", "comparison", "compare", "alternative", "alternatives")):
        return "Commercial"
    if any(w in low for w in ("login", "sign in", "dashboard", "official", "website", "portal")):
        return "Navigational"
    if any(w in low for w in ("how", "what", "why", "guide", "tutorial", "tips", "examples", "meaning", "checklist")):
        return "Informational"
    return "Informational"

def fetch_autocomplete_keywords(seed: str, delay=0.2) -> list:
    seed_clean = clean_text(seed)
    if not seed_clean:
        return []
    ideas = []
    seen = {seed_clean.lower()}
    prefixes = ["", "how to ", "best ", "what is ", "vs "]
    suffixes = ["", " for seo", " tools", " guide", " checklist"]
    queries = []
    for p in prefixes:
        q = f"{p}{seed_clean}".strip()
        if q not in queries:
            queries.append(q)
    for s in suffixes:
        q = f"{seed_clean}{s}".strip()
        if q not in queries:
            queries.append(q)
    for q in queries[:8]:
        time.sleep(max(0.05, float(delay)))
        try:
            resp = SESSION.get(
                "https://suggestqueries.google.com/complete/search",
                params={"client": "firefox", "q": q},
                timeout=10,
            )
            if resp.status_code == 200:
                data = resp.json()
                suggestions = data[1] if isinstance(data, list) and len(data) > 1 else []
                for item in suggestions:
                    s_text = clean_text(item).lower()
                    if s_text and s_text not in seen and len(s_text) <= 90:
                        seen.add(s_text)
                        ideas.append((s_text, q))
        except Exception:
            continue
    return ideas

def extract_onpage_keywords(url: str, delay=DEFAULT_DELAY, use_browser=False, top_n=25):
    norm = ensure_url(url)
    if not norm:
        return [], "Invalid URL", {}
    soup, resp, err = smart_fetch_soup(norm, delay, use_browser)
    if not soup:
        return [], err or "Could not load URL", {}
    title = clean_text(soup.title.get_text(" ", strip=True)) if soup.title else ""
    meta_desc_tag = soup.find("meta", attrs={"name": re.compile(r"^description$", re.I)})
    meta_desc = clean_text(meta_desc_tag.get("content", "")) if meta_desc_tag else ""
    meta_kw_tag = soup.find("meta", attrs={"name": re.compile(r"^keywords$", re.I)})
    meta_kw = clean_text(meta_kw_tag.get("content", "")) if meta_kw_tag else ""
    h1_list = [clean_text(h.get_text(" ", strip=True)) for h in soup.find_all("h1")]
    h2_list = [clean_text(h.get_text(" ", strip=True)) for h in soup.find_all("h2")]
    body = find_article_body(soup)
    body_copy = BeautifulSoup(str(body), "html.parser") if body else soup
    clean_body(body_copy)
    body_text = clean_text(body_copy.get_text(" ", strip=True))
    tokens = [
        w.lower() for w in re.findall(r"[a-zA-Z]{2,}", body_text)
        if w.lower() not in STOP_WORDS and len(w) > 2
    ]
    total_words = max(1, len(tokens))
    unigrams = Counter(tokens)
    bigrams = Counter()
    trigrams = Counter()
    for i in range(len(tokens) - 1):
        bg = f"{tokens[i]} {tokens[i+1]}"
        bigrams[bg] += 1
        if i + 2 < len(tokens):
            tg = f"{tokens[i]} {tokens[i+1]} {tokens[i+2]}"
            trigrams[tg] += 1
    combined_scores = {}
    for phrase, cnt in unigrams.items():
        if cnt >= 2:
            combined_scores[phrase] = ("1-Word", cnt)
    for phrase, cnt in bigrams.items():
        if cnt >= 2:
            combined_scores[phrase] = ("2-Word (Long-Tail)", cnt * 1.6)
    for phrase, cnt in trigrams.items():
        if cnt >= 2:
            combined_scores[phrase] = ("3-Word (Long-Tail)", cnt * 2.2)
    ranked = sorted(combined_scores.items(), key=lambda x: x[1][1], reverse=True)[:top_n]
    title_low = title.lower()
    h1_low = " | ".join(h1_list).lower()
    rows = []
    for kw, (ngram_type, score) in ranked:
        raw_count = unigrams.get(kw, bigrams.get(kw, trigrams.get(kw, 1)))
        density = round((raw_count / total_words) * 100, 2)
        rows.append({
            "Keyword / Phrase": kw,
            "Type": ngram_type,
            "Count": raw_count,
            "Density %": density,
            "In Title": "Yes" if kw in title_low else "No",
            "In H1": "Yes" if kw in h1_low else "No",
            "Intent": classify_keyword_intent(kw),
            "Opportunity Score": round(min(100.0, score * 6.5), 1),
            "Source URL": norm,
        })
    meta_summary = {
        "url": norm,
        "title": title,
        "meta_description": meta_desc,
        "meta_keywords": meta_kw,
        "h1_count": len(h1_list),
        "h2_count": len(h2_list),
        "word_count": len(re.findall(r"\b\w+\b", body_text)),
    }
    return rows, None, meta_summary

# =========================================================
# 11C. COMPETITOR ANALYSIS ENGINE
# =========================================================
def audit_single_site_seo(url: str, delay=DEFAULT_DELAY, use_browser=False) -> dict:
    norm = ensure_url(url)
    root_dom = get_root_domain(norm) if norm else ""
    record = {
        "URL": norm or str(url),
        "Root Domain": root_dom,
        "HTTP Status": "Error",
        "Load Time (ms)": 0.0,
        "Title": "",
        "Title Length": 0,
        "Meta Description": "Missing",
        "H1 Count": 0,
        "H2 Count": 0,
        "Word Count": 0,
        "Internal Links": 0,
        "External Outbound Links": 0,
        "Schema / JSON-LD": "No",
        "Canonical Tag": "No",
        "Robots.txt": "No",
        "Sitemap.xml": "No",
        "Top Keywords": "",
        "SEO Health Score": 0,
        "Error": "",
    }
    if not norm:
        record["Error"] = "Invalid URL"
        return record
    started = time.perf_counter()
    soup, resp, err = smart_fetch_soup(norm, delay, use_browser)
    elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
    record["Load Time (ms)"] = elapsed_ms
    if not soup:
        record["Error"] = err or "Failed to fetch"
        return record
    status_code = resp.status_code if resp else 200
    record["HTTP Status"] = str(status_code)
    title = clean_text(soup.title.get_text(" ", strip=True)) if soup.title else ""
    record["Title"] = title[:120]
    record["Title Length"] = len(title)
    meta_desc = soup.find("meta", attrs={"name": re.compile(r"^description$", re.I)})
    desc_text = clean_text(meta_desc.get("content", "")) if meta_desc else ""
    record["Meta Description"] = f"Present ({len(desc_text)} chars)" if desc_text else "Missing"
    h1s = soup.find_all("h1")
    h2s = soup.find_all("h2")
    record["H1 Count"] = len(h1s)
    record["H2 Count"] = len(h2s)
    canonical = soup.find("link", attrs={"rel": lambda v: v and "canonical" in [x.lower() for x in (v if isinstance(v, list) else [v])]})
    record["Canonical Tag"] = "Yes" if canonical and canonical.get("href") else "No"
    schemas = soup.find_all("script", attrs={"type": re.compile(r"ld\+json", re.I)})
    record["Schema / JSON-LD"] = f"Yes ({len(schemas)})" if schemas else "No"
    body = find_article_body(soup)
    body_copy = BeautifulSoup(str(body), "html.parser") if body else soup
    clean_body(body_copy)
    body_text = clean_text(body_copy.get_text(" ", strip=True))
    words = re.findall(r"\b\w+\b", body_text)
    record["Word Count"] = len(words)
    tokens = [w.lower() for w in re.findall(r"[a-zA-Z]{3,}", body_text) if w.lower() not in STOP_WORDS]
    top_kws = [w for w, _ in Counter(tokens).most_common(6)]
    record["Top Keywords"] = ", ".join(top_kws)
    int_links, ext_links = 0, 0
    for a in soup.find_all("a", href=True):
        full = normalize_url(urljoin(norm, a["href"]))
        if not full or is_asset(full):
            continue
        if same_domain(full, norm):
            int_links += 1
        else:
            ext_links += 1
    record["Internal Links"] = int_links
    record["External Outbound Links"] = ext_links
    parsed = urlparse(norm)
    base_root = f"{parsed.scheme}://{parsed.netloc}"
    try:
        r_rob = _fast_session().get(base_root + "/robots.txt", timeout=(4, 5))
        if r_rob.status_code == 200 and len(r_rob.text.strip()) > 10:
            record["Robots.txt"] = "Yes"
    except Exception:
        pass
    try:
        r_map = _fast_session().get(base_root + "/sitemap.xml", timeout=(4, 5))
        if r_map.status_code == 200 and ("urlset" in r_map.text.lower() or "sitemapindex" in r_map.text.lower()):
            record["Sitemap.xml"] = "Yes"
    except Exception:
        pass
    score = 0
    if 200 <= status_code < 300:
        score += 15
    if 20 <= len(title) <= 65:
        score += 15
    elif title:
        score += 8
    if 70 <= len(desc_text) <= 165:
        score += 15
    elif desc_text:
        score += 8
    if len(h1s) == 1:
        score += 10
    elif len(h1s) > 1:
        score += 5
    if len(words) >= 800:
        score += 15
    elif len(words) >= 300:
        score += 8
    if record["Canonical Tag"] == "Yes":
        score += 10
    if schemas:
        score += 10
    if record["Robots.txt"] == "Yes":
        score += 5
    if record["Sitemap.xml"] == "Yes":
        score += 5
    record["SEO Health Score"] = min(100, score)
    return record

def analyze_competitor_backlink_gap(your_domain: str, competitor_domains: list, backlink_df: pd.DataFrame):
    your_root = get_root_domain(your_domain)
    comp_roots = [get_root_domain(c) for c in competitor_domains if get_root_domain(c)]
    if backlink_df is None or backlink_df.empty:
        return pd.DataFrame(), pd.DataFrame(), {"gap_domains": 0, "shared_domains": 0, "total_scanned_links": 0}
    df = backlink_df.copy()
    df["Source Root"] = df["Source Article URL"].map(get_root_domain)
    df["Target Root"] = df["Root Domain"].map(get_root_domain)
    your_referrers = set(df.loc[df["Target Root"] == your_root, "Source Root"].dropna())
    comp_referrers_map = {}
    for cr in comp_roots:
        sub = df[df["Target Root"] == cr]
        for _, row in sub.iterrows():
            sr = row["Source Root"]
            if not sr:
                continue
            comp_referrers_map.setdefault(sr, []).append({
                "Competitor": cr,
                "Source Article URL": row["Source Article URL"],
                "Anchor Text": row.get("Anchor Text", ""),
                "Type": row.get("Type", ""),
            })
    gap_rows = []
    shared_count = 0
    for sr, hits in comp_referrers_map.items():
        if sr in your_referrers:
            shared_count += 1
            continue
        comps_linked = sorted({h["Competitor"] for h in hits})
        sample_urls = list(dict.fromkeys(h["Source Article URL"] for h in hits))[:5]
        anchors = list(dict.fromkeys(h["Anchor Text"] for h in hits if h["Anchor Text"]))[:5]
        dofollow_cnt = sum(1 for h in hits if h["Type"] == "DoFollow")
        gap_rows.append({
            "Referring Domain (Opportunity)": sr,
            "Competitors Linked Count": len(comps_linked),
            "Competitors Linked": ", ".join(comps_linked),
            "Total Links Found": len(hits),
            "DoFollow Links": dofollow_cnt,
            "Sample Anchors": " | ".join(anchors),
            "Outreach Target URLs": " | ".join(sample_urls),
            "Gap Status": "Missing on Your Site",
        })
    gap_df = pd.DataFrame(gap_rows)
    if not gap_df.empty:
        gap_df = gap_df.sort_values(["Competitors Linked Count", "DoFollow Links"], ascending=False).reset_index(drop=True)
    anchor_rows = []
    for tr in [your_root] + comp_roots:
        if not tr:
            continue
        sub = df[df["Target Root"] == tr]
        if sub.empty:
            continue
        top_anchors = sub["Anchor Text"].fillna("").value_counts().head(5).to_dict()
        anchor_rows.append({
            "Domain": tr,
            "Role": "Your Site" if tr == your_root else "Competitor",
            "Total Backlinks in Dataset": len(sub),
            "Unique Referring Domains": sub["Source Root"].nunique(),
            "DoFollow %": f"{round(100 * (sub['Type'] == 'DoFollow').mean(), 1)}%",
            "Top Anchors": " | ".join(f"{k} ({v})" for k, v in top_anchors.items() if k),
        })
    anchor_df = pd.DataFrame(anchor_rows)
    summary = {
        "gap_domains": len(gap_df),
        "shared_domains": shared_count,
        "total_scanned_links": len(df),
    }
    return gap_df, anchor_df, summary

# =========================================================
# 11D. PROFESSIONAL TOXIC BACKLINK AUDIT & DA/PA ENGINE (V18.0)
# =========================================================
TOXIC_SPAM_KEYWORDS = {
    "casino", "viagra", "cialis", "poker", "gambling", "betting", "payday",
    "loan", "crypto-pump", "porn", "xxx", "escort", "hack", "warez", "crack",
    "replica", "cheap-watches", "buy-followers", "adult", "slots", "roulette",
    "torrent", "mp3-download", "free-download", "search-news", "search-images",
}
TOXIC_SUSPICIOUS_TLDS = {
    ".xyz", ".top", ".click", ".loan", ".work", ".gq", ".ml", ".tk", ".cf",
    ".buzz", ".pw", ".icu", ".info", ".cyou", ".monster", ".rest",
}
SPAM_QUERY_PATTERNS = re.compile(
    r"/(?:info|news|images|search|web|find|query)/search\?q=|[?&](?:q|query|s|search|keyword)=.*(?:download|free|apk|pdf|form|news|images)",
    re.IGNORECASE,
)
AUTHORITY_DOMAINS_V17 = {
    "wikipedia.org", "forbes.com", "amazon.com", "youtube.com", "reddit.com",
    "medium.com", "nytimes.com", "hubspot.com", "ahrefs.com", "semrush.com",
    "moz.com", "searchengineland.com", "searchenginejournal.com", "backlinko.com",
    "linkedin.com", "quora.com", "github.com", "microsoft.com", "apple.com",
}

def _audit_single_toxic_link_v18(entry: dict, domain_counts: Counter, target_domain: str = "") -> dict:
    url = entry["url"]
    parsed = urlparse(url)
    host = get_host(url)
    root_dom = get_root_domain(url)
    anchor_in = clean_text(entry.get("anchor", ""))
    link_type_in = clean_text(entry.get("link_type", ""))
    title_in = clean_text(entry.get("title", ""))

    soup, err = fast_fetch_soup(url, use_browser=False)
    live_status = "Live" if soup else f"Unreachable ({err or 'Dead'})"
    page_title = title_in
    detected_anchor = anchor_in
    detected_link_type = link_type_in or "Unknown"
    ext_links_count = 0
    int_links_count = 0
    has_schema = False
    has_canonical = False
    has_meta_desc = False
    word_count = 0

    if soup:
        if soup.title and soup.title.string:
            page_title = clean_text(soup.title.get_text(" ", strip=True))[:140]
        elif soup.find("h1"):
            page_title = clean_text(soup.find("h1").get_text(" ", strip=True))[:140]

        has_schema = bool(soup.find("script", attrs={"type": re.compile(r"ld\+json", re.I)}))
        has_canonical = bool(soup.find("link", attrs={"rel": lambda v: v and "canonical" in str(v).lower()}))
        has_meta_desc = bool(soup.find("meta", attrs={"name": re.compile(r"^description$", re.I)}))

        body_txt = clean_text(soup.get_text(" ", strip=True))
        word_count = len(re.findall(r"\b\w+\b", body_txt))

        target_root = get_root_domain(target_domain) if target_domain else ""
        matched_target_anchor = None

        for a in soup.find_all("a", href=True):
            href_raw = str(a.get("href") or "").strip()
            full_href = normalize_url(urljoin(url, href_raw))
            if not full_href:
                continue
            if same_domain(full_href, url):
                int_links_count += 1
            else:
                ext_links_count += 1
                a_root = get_root_domain(full_href)
                if target_root and a_root == target_root and matched_target_anchor is None:
                    txt = clean_text(a.get_text(" ", strip=True))
                    rel = a.get("rel") or []
                    rel_tokens = {str(t).lower() for t in rel} if isinstance(rel, list) else set(str(rel).lower().split())
                    ltype = "NoFollow" if rel_tokens & {"nofollow", "sponsored", "ugc"} else "DoFollow"
                    matched_target_anchor = (txt if txt else "[no anchor text]", ltype)

        if matched_target_anchor:
            detected_anchor = matched_target_anchor[0]
            detected_link_type = matched_target_anchor[1]
        elif not detected_anchor:
            detected_anchor = "[no anchor text]"

        if detected_link_type == "Unknown":
            detected_link_type = "NoFollow" if ext_links_count > 60 else "DoFollow"
    else:
        if not detected_anchor:
            detected_anchor = "[no anchor text]"
        if detected_link_type == "Unknown":
            detected_link_type = "NoFollow"

    spam_score = 0
    reasons = []
    combined_check = f"{url} {page_title} {detected_anchor}".lower()

    if SPAM_QUERY_PATTERNS.search(url):
        spam_score += 55
        reasons.append("Search-query scraper/spam URL pattern")

    domain_base = root_dom.split(".")[0] if root_dom else ""
    digit_ratio = (sum(c.isdigit() for c in domain_base) / max(1, len(domain_base)))
    if domain_base.isdigit() or digit_ratio >= 0.6:
        spam_score += 45
        reasons.append("Numeric/auto-generated spam domain")
    elif sum(c.isdigit() for c in root_dom) >= 4:
        spam_score += 20
        reasons.append("Heavy digits in domain")

    if any(root_dom.endswith(tld) for tld in TOXIC_SUSPICIOUS_TLDS):
        spam_score += 25
        reasons.append("High-risk TLD")

    matched_spam = [kw for kw in TOXIC_SPAM_KEYWORDS if kw in combined_check]
    if matched_spam:
        spam_score += 35
        reasons.append(f"Spam terms ({', '.join(matched_spam[:3])})")

    if detected_anchor == "[no anchor text]":
        spam_score += 12
        reasons.append("No anchor text")

    if soup:
        if ext_links_count > 100 and ext_links_count > int_links_count * 2:
            spam_score += 25
            reasons.append(f"Link farm ratio ({ext_links_count} ext links)")
        if word_count < 120:
            spam_score += 15
            reasons.append("Thin/empty page content")
        if not has_meta_desc and not has_schema and not has_canonical:
            spam_score += 10
            reasons.append("Missing basic SEO tags")
    else:
        spam_score += 20
        reasons.append("Dead / unreachable link")

    if domain_counts[root_dom] >= 4:
        spam_score += 15
        reasons.append(f"Sitewide flood ({domain_counts[root_dom]} links)")
    if root_dom.count("-") >= 3:
        spam_score += 15
        reasons.append("Excessive hyphens")
    if len(host.split(".")) >= 4:
        spam_score += 12
        reasons.append("Deep subdomain")
    if parsed.scheme == "http":
        spam_score += 8
        reasons.append("Insecure HTTP")

    spam_score = min(100, max(1, spam_score))

    if root_dom in AUTHORITY_DOMAINS_V17:
        da = 88
        pa = 68
    else:
        da_base = 12
        if parsed.scheme == "https":
            da_base += 6
        if root_dom.endswith((".com", ".org", ".net", ".edu", ".gov", ".co.uk", ".io")):
            da_base += 8
        if has_schema:
            da_base += 7
        if has_canonical:
            da_base += 5
        if has_meta_desc:
            da_base += 4
        if int_links_count >= 25:
            da_base += 8
        elif int_links_count >= 10:
            da_base += 4
        da_penalty = int(spam_score * 0.28)
        da = max(1, min(95, da_base - da_penalty))

        pa_base = max(1, da - 3)
        if word_count >= 1000:
            pa_base += 6
        elif word_count >= 400:
            pa_base += 3
        if parsed.path in ("", "/"):
            pa_base += 4
        if parsed.query:
            pa_base -= 4
        pa = max(1, min(95, pa_base))

    if spam_score >= 60:
        risk_status = "🔴 High Risk (Toxic)"
    elif spam_score >= 30:
        risk_status = "🟡 Medium Risk (Review)"
    else:
        risk_status = "🟢 Safe"

    return {
        "URL": url,
        "Title": page_title or "(No Title)",
        "Anchor Text": detected_anchor,
        "Spam Score": f"{spam_score}%",
        "Spam Score Num": spam_score,
        "DA": da,
        "PA": pa,
        "Link Type": detected_link_type,
        "Root Domain": root_dom,
        "Live Status": live_status,
        "Risk Status": risk_status,
        "Flags": ", ".join(reasons) if reasons else "Clean profile",
    }

def analyze_toxic_backlinks_v18(url_items: list, target_domain: str = "", workers: int = 12) -> pd.DataFrame:
    normalized = []
    for item in url_items:
        if isinstance(item, dict):
            raw = item.get("Backlink URL") or item.get("URL") or ""
            anchor = item.get("Anchor Text", "")
            src = item.get("Source Article URL", "")
            ltype = item.get("Type") or item.get("Link Type") or ""
            title = item.get("Title") or item.get("Article Title") or ""
        else:
            raw, anchor, src, ltype, title = str(item), "", "", "", ""
        norm = ensure_url(raw)
        if not norm:
            continue
        normalized.append({"url": norm, "anchor": anchor, "source": src, "link_type": ltype, "title": title})

    if not normalized:
        return pd.DataFrame()

    domain_counts = Counter(get_root_domain(x["url"]) for x in normalized if get_root_domain(x["url"]))
    records = []
    with ThreadPoolExecutor(max_workers=max(1, min(int(workers), 16))) as pool:
        futures = [pool.submit(_audit_single_toxic_link_v18, entry, domain_counts, target_domain) for entry in normalized]
        for fut in as_completed(futures):
            try:
                records.append(fut.result())
            except Exception:
                pass

    if not records:
        return pd.DataFrame()
    df = pd.DataFrame(records).sort_values(by="Spam Score Num", ascending=False).reset_index(drop=True)
    return df

def build_disavow_file_v17(df_toxic: pd.DataFrame, threshold: int = 60) -> str:
    if df_toxic is None or df_toxic.empty:
        return "# No toxic domains flagged."
    score_col = "Spam Score Num" if "Spam Score Num" in df_toxic.columns else "Spam Score"
    toxic_domains = sorted(df_toxic.loc[df_toxic[score_col] >= threshold, "Root Domain"].dropna().unique())
    lines = [
        f"# Google Disavow File generated by SEO Smart Crawler V{VERSION}",
        f"# Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"# Threshold Spam Score >= {threshold} ({len(toxic_domains)} domains)",
        "",
    ]
    for d in toxic_domains:
        lines.append(f"domain:{d}")
    return "\n".join(lines)

# =========================================================
# 11E. CONTENT GAP ANALYSIS ENGINE
# =========================================================
def _extract_topic_tokens_v17(soup: BeautifulSoup) -> tuple[Counter, list]:
    headings = []
    chunks = []
    if soup.title and soup.title.string:
        chunks.append(soup.title.string)
    for tag in soup.find_all(["h1", "h2", "h3"]):
        txt = clean_text(tag.get_text(" ", strip=True))
        if txt:
            headings.append(txt)
            chunks.append(txt)
    body = find_article_body(soup)
    body_copy = BeautifulSoup(str(body), "html.parser") if body else soup
    clean_body(body_copy)
    chunks.append(clean_text(body_copy.get_text(" ", strip=True)))
    text = " ".join(chunks).lower()
    words = [w for w in re.findall(r"\b[a-z]{4,}\b", text) if w not in STOP_WORDS]
    bigrams = [f"{words[i]} {words[i+1]}" for i in range(len(words) - 1)]
    counts = Counter(words)
    for bg, cnt in Counter(bigrams).items():
        if cnt >= 2:
            counts[bg] = cnt
    return counts, headings

def run_content_gap_v17(your_url: str, comp_urls: list, delay=DEFAULT_DELAY, use_browser=False):
    norm_your = ensure_url(your_url)
    if not norm_your:
        return None, None, "Invalid URL for your page."
    your_soup, _, err = smart_fetch_soup(norm_your, delay, use_browser)
    if not your_soup:
        return None, None, f"Could not load your URL: {err}"
    your_counts, your_headings = _extract_topic_tokens_v17(your_soup)
    comp_total = Counter()
    comp_coverage = Counter()
    comp_headings_rows = []
    valid_comps = 0
    for c_raw in comp_urls:
        c_norm = ensure_url(c_raw)
        if not c_norm:
            continue
        c_soup, _, c_err = smart_fetch_soup(c_norm, delay, use_browser)
        if not c_soup:
            continue
        valid_comps += 1
        c_counts, c_heads = _extract_topic_tokens_v17(c_soup)
        comp_total.update(c_counts)
        for tok in c_counts:
            comp_coverage[tok] += 1
        for h in c_heads[:25]:
            comp_headings_rows.append({"Competitor URL": c_norm, "Heading / Subtopic": h})
    if valid_comps == 0:
        return None, None, "Could not fetch any competitor URLs."
    gap_rows = []
    for topic, total_freq in comp_total.most_common(220):
        your_freq = your_counts.get(topic, 0)
        if your_freq == 0 and total_freq >= 2:
            priority = "🔥 High Priority Gap" if comp_coverage[topic] > 1 else "⚡ Topic Opportunity"
            gap_rows.append({
                "Missing Topic / Keyword": topic,
                "Type": "2-Word Phrase" if " " in topic else "Topic Keyword",
                "Competitor Mentions": total_freq,
                "Competitors Covering": f"{comp_coverage[topic]}/{valid_comps}",
                "Your Mentions": your_freq,
                "Priority": priority,
            })
    gap_df = pd.DataFrame(gap_rows)
    headings_df = pd.DataFrame(comp_headings_rows)
    return gap_df, headings_df, None

# =========================================================
# 11F. SERP HISTORY TRACKER & KEYWORD DIFFICULTY
# =========================================================
def _fetch_ddg_serp_v17(keyword: str, delay=DEFAULT_DELAY):
    time.sleep(max(0.2, float(delay)))
    query = requests.utils.quote(clean_text(keyword))
    url = f"https://html.duckduckgo.com/html/?q={query}"
    soup, _, err = fetch_soup(url, delay=0.1, timeout=14)
    if not soup:
        return [], err or "Could not fetch SERP results."
    items = []
    for body in soup.find_all("div", class_="result__body")[:30]:
        a_title = body.find("a", class_="result__a")
        a_url = body.find("a", class_="result__url")
        title = clean_text(a_title.get_text(" ", strip=True)) if a_title else ""
        raw_u = clean_text(a_url.get_text(" ", strip=True)) if a_url else ""
        if not raw_u and a_title and a_title.get("href"):
            raw_u = a_title["href"]
        if title or raw_u:
            items.append({"title": title, "url": raw_u})
    return items, None

def track_serp_position_v17(keyword: str, target_domain: str, delay=DEFAULT_DELAY):
    target_root = get_root_domain(target_domain)
    if not target_root:
        return None, "Please enter a valid target domain."
    results, err = _fetch_ddg_serp_v17(keyword, delay=delay)
    if err:
        return None, err
    if not results:
        return None, "No organic SERP results returned (rate limit or empty query)."
    rank = None
    matched_url = "Not in Top 30"
    matched_title = ""
    for idx, res in enumerate(results, start=1):
        res_root = get_root_domain(res["url"])
        if res_root == target_root or target_root in res["url"].lower():
            rank = idx
            matched_url = res["url"]
            matched_title = res["title"]
            break
    entry = {
        "Timestamp": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "Keyword": clean_text(keyword),
        "Target Domain": target_root,
        "Position": rank if rank is not None else 100,
        "Rank Label": f"#{rank}" if rank is not None else "Not in Top 30",
        "Matched URL": matched_url,
        "SERP Title": matched_title[:100],
    }
    return entry, None

def score_keyword_difficulty_v17(keyword: str, delay=DEFAULT_DELAY):
    clean_kw = clean_text(keyword)
    results, err = _fetch_ddg_serp_v17(clean_kw, delay=delay)
    if err:
        return None, err
    top10 = results[:10]
    if not top10:
        return None, "Could not parse Top 10 SERP competitors."
    kw_tokens = [t for t in re.findall(r"[a-z0-9]+", clean_kw.lower()) if t not in STOP_WORDS]
    exact_title_matches = 0
    root_home_count = 0
    high_auth_hits = 0
    comp_rows = []
    for idx, item in enumerate(top10, start=1):
        title = item["title"]
        raw_u = item["url"]
        root_dom = get_root_domain(raw_u) or raw_u.split("/")[0].lower()
        title_low = title.lower()
        exact_match = bool(kw_tokens) and all(t in title_low for t in kw_tokens)
        if exact_match:
            exact_title_matches += 1
        stripped_path = raw_u.split("://")[-1].strip("/")
        if "/" not in stripped_path:
            root_home_count += 1
        if root_dom in AUTHORITY_DOMAINS_V17:
            high_auth_hits += 1
        comp_rows.append({
            "Rank": idx,
            "Root Domain": root_dom,
            "SERP URL": raw_u,
            "Page Title": title[:85],
            "Exact Kw in Title": "Yes" if exact_match else "No",
            "Authority Domain": "Yes" if root_dom in AUTHORITY_DOMAINS_V17 else "No",
        })
    short_kw_penalty = max(0, (4 - max(1, len(kw_tokens))) * 7)
    kd_score = min(100, (exact_title_matches * 5) + (high_auth_hits * 11) + (root_home_count * 6) + short_kw_penalty)
    if kd_score >= 70:
        verdict = "🔴 Very Hard (High Authority & Links Needed)"
    elif kd_score >= 40:
        verdict = "🟡 Medium (Strong Content + Targeted Backlinks)"
    else:
        verdict = "🟢 Easy (Low Competition / Quick Win)"
    return {
        "keyword": clean_kw,
        "kd_score": kd_score,
        "verdict": verdict,
        "exact_matches": exact_title_matches,
        "high_auth_hits": high_auth_hits,
        "comp_df": pd.DataFrame(comp_rows),
    }, None

# =========================================================
# 12. FILE PARSER & DISTINCT EXPORT HELPERS
# =========================================================
ILLEGAL_XL = re.compile(r"[\000-\010\013\014\016-\037]")

def parse_uploaded_urls(uploaded_file):
    raw = uploaded_file.getvalue()
    file_name = (uploaded_file.name or "").lower()
    if file_name.endswith(".csv"):
        try:
            df = pd.read_csv(io.BytesIO(raw), dtype=str, encoding="utf-8-sig")
            url_col = next((c for c in df.columns if "url" in c.lower()), df.columns[0])
            values = df[url_col].dropna().astype(str).tolist()
        except Exception:
            values = raw.decode("utf-8", errors="ignore").splitlines()
    else:
        values = raw.decode("utf-8", errors="ignore").splitlines()
    return parse_raw_url_list(values)

def dataframe_to_excel(df: pd.DataFrame, sheet_name="Results") -> bytes:
    df = df.copy()
    for col in df.select_dtypes(include="object").columns:
        df[col] = df[col].map(lambda v: ILLEGAL_XL.sub("", v) if isinstance(v, str) else v)
    output = io.BytesIO()
    clean_sheet = (sheet_name or "Results")[:31]
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name=clean_sheet)
        ws = writer.sheets[clean_sheet]
        ws.freeze_panes = "A2"
        if not df.empty and len(df.columns) > 0:
            ws.auto_filter.ref = ws.dimensions
        for col_cells in ws.columns:
            max_len = max((len(str(cell.value or "")) for cell in col_cells), default=12)
            ws.column_dimensions[col_cells[0].column_letter].width = min(max(max_len + 3, 14), 55)
    return output.getvalue()

def dataframe_to_txt(df: pd.DataFrame, title: str) -> bytes:
    lines = [title, "=" * len(title), "Generated: " + datetime.now().strftime("%Y-%m-%d %H:%M:%S"), ""]
    if df.empty:
        lines.append("No results.")
    else:
        lines.extend(df.fillna("").astype(str).to_string(index=False).splitlines())
    return "\n".join(lines).encode("utf-8")

# =========================================================
# 13. SIMPLIFIED 1-CLICK EMAIL REPORT SENDER
# =========================================================
def send_report_email(recipient, subject, body, attachment_bytes, attachment_filename,
                      smtp_host, smtp_port, smtp_user, smtp_password):
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = smtp_user
    message["To"] = recipient
    message.set_content(body)
    message.add_attachment(
        attachment_bytes,
        maintype="application",
        subtype="vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename=attachment_filename,
    )
    with smtplib.SMTP(smtp_host, int(smtp_port), timeout=30) as server:
        server.starttls()
        server.login(smtp_user, smtp_password)
        server.send_message(message)

# =========================================================
# 14. EMAIL ENGINE V21 (slow, deep, multi-page)
# =========================================================
# Ye engine har site ke Homepage, Contact, Terms, Privacy, About, Support
# aur Advertise pages ko ek ek karke (delay ke saath) scan karta hai.
# Emails teen groups mein jaati hain:
#   1. Same Domain   -> website ke apne domain ki emails (info@site.com)
#   2. Gmail / Free  -> gmail, yahoo, outlook, hotmail etc.
#   3. Other Domain  -> kisi aur domain ki emails
# =========================================================
V21_TIMEOUT = (10, 25)
V21_MAX_SITEMAP_URLS = 40
V21_CORE_KINDS = ["Contact Us", "Terms of Service", "Privacy Policy", "About", "Support", "Advertise / Partner"]
V21_KIND_PRIORITY = {
    "Contact Us": 0, "Terms of Service": 1, "Privacy Policy": 2,
    "About": 3, "Support": 4, "Advertise / Partner": 5, "Other": 9,
}
V21_KIND_PATTERNS = [
    ("Contact Us", r"contact|get-in-touch|get in touch|reach-us|reach us"),
    ("Terms of Service", r"terms|conditions|\btos\b|legal|impressum|imprint|disclaimer"),
    ("Privacy Policy", r"privacy|gdpr|cookie"),
    ("About", r"about|who-we-are|who we are|our-story|our story|our-team|\bteam\b|company"),
    ("Support", r"support|help"),
    ("Advertise / Partner", r"advertis|write-for-us|write for us|guest|partner|press|media|contribute|sponsor"),
]
V21_FALLBACK_PATHS = {
    "Contact Us": ["/contact-us", "/contact", "/contactus", "/get-in-touch", "/reach-us"],
    "Terms of Service": ["/terms-of-service", "/terms-and-conditions", "/terms", "/terms-conditions", "/legal", "/impressum"],
    "Privacy Policy": ["/privacy-policy", "/privacy", "/privacy-notice"],
    "About": ["/about-us", "/about", "/aboutus"],
    "Support": ["/support", "/help"],
    "Advertise / Partner": ["/advertise", "/write-for-us", "/partners", "/contribute"],
}

V21_ROLE_CAT = {}

def _v21_reg(cat, words):
    for w in words:
        V21_ROLE_CAT[w] = cat

_v21_reg("Info", ["info", "information", "hello", "hi", "hey", "contact", "contactus", "enquiry",
                  "enquiries", "inquiry", "inquiries", "office", "general", "reach", "connect",
                  "newsroom", "mail", "team"])
_v21_reg("Admin", ["admin", "administrator", "administration", "webadmin", "sysadmin", "webmaster",
                   "management", "manager", "owner", "ceo", "founder", "director"])
_v21_reg("Sales", ["sales", "sale", "business", "bizdev", "biz", "deals", "pricing", "orders",
                   "quotes", "shop", "store"])
_v21_reg("Marketing", ["marketing", "mktg", "ads", "advertising", "advertise", "partnerships", "partner",
                       "partners", "collab", "collaborations", "media", "press", "pr", "brand", "promo",
                       "promotions", "sponsor", "sponsorship", "writeforus", "guestpost", "guest",
                       "editorial", "editor", "content", "blog", "news", "writers", "contributors",
                       "submissions"])
_v21_reg("Support", ["support", "help", "helpdesk", "customercare", "customerservice", "care", "service"])

V21_CAT_RANK = {"Info": 0, "Admin": 1, "Sales": 2, "Names": 3, "Marketing": 4, "Other": 5, "Support": 6}

V21_BLOCKED_LOCAL = {
    "noreply", "no-reply", "donotreply", "do-not-reply", "mailer-daemon", "postmaster", "bounce",
    "unsubscribe", "privacy", "terms", "tos", "legal", "gdpr", "dmca", "copyright", "abuse",
    "security", "billing", "invoice", "invoices", "cookie", "cookies", "password", "reset",
    "subscribe", "subscription", "membership", "donations", "donate", "giving", "moderation",
    "example", "test", "user", "username", "your", "email", "name",
}
V21_BAD_DOMAINS = {
    "example.com", "example.org", "example.net", "domain.com", "email.com", "test.com",
    "yourdomain.com", "yoursite.com", "sentry.io", "wixpress.com", "godaddy.com",
    "cloudflare.com", "w3.org", "schema.org", "localhost", "mysite.com", "sampledomain.com",
    "jquery.com", "bootstrapcdn.com", "fontawesome.com",
}
V21_BAD_TLDS = {
    "png", "jpg", "jpeg", "gif", "webp", "svg", "css", "js", "woff", "woff2", "ttf",
    "ico", "pdf", "php", "html", "htm", "xml", "json", "map",
}

_V21_OBF_AT = re.compile(r"\s*[\[\(\{<]\s*(?:at|@)\s*[\]\)\}>]\s*", re.I)
_V21_OBF_DOT = re.compile(r"\s*[\[\(\{<]\s*(?:dot|\.)\s*[\]\)\}>]\s*", re.I)
_V21_WORD_AT = re.compile(r"(?<=[a-z0-9._-])\s+at\s+(?=[a-z0-9-]+(?:\s+dot\s+|\.)[a-z]{2,})", re.I)
_V21_WORD_DOT = re.compile(r"(?<=[a-z0-9-])\s+dot\s+(?=[a-z]{2,12}\b)", re.I)
_V21_AT_SPACES = re.compile(r"(?<=[a-z0-9])\s*@\s*(?=[a-z0-9])", re.I)

def v21_normalize(text):
    t = unicodedata.normalize("NFKC", str(text or ""))
    t = unescape(t)
    t = re.sub(r"\\u0040|%40", "@", t, flags=re.I)
    t = re.sub(r"\\u002e|%2e", ".", t, flags=re.I)
    t = re.sub(r"[\"']\s*\+\s*[\"']", "", t)
    t = _V21_OBF_AT.sub("@", t)
    t = _V21_OBF_DOT.sub(".", t)
    t = _V21_WORD_AT.sub("@", t)
    t = _V21_WORD_DOT.sub(".", t)
    t = _V21_AT_SPACES.sub("@", t)
    return t

def v21_kind(text):
    s = (text or "").lower()
    for kind, pat in V21_KIND_PATTERNS:
        if re.search(pat, s):
            return kind
    return "Other"

def v21_is_valid(email):
    if not email or len(email) > 254 or email.count("@") != 1:
        return False
    if not EMAIL_FORMAT_REGEX.fullmatch(email):
        return False
    local, domain = email.split("@")
    if len(local) < 2 or len(local) > 64:
        return False
    base = re.split(r"[._+\-]", local)[0]
    if local in V21_BLOCKED_LOCAL or base in V21_BLOCKED_LOCAL:
        return False
    tld = domain.rsplit(".", 1)[-1]
    if not tld.isalpha() or not (2 <= len(tld) <= 12) or tld in V21_BAD_TLDS:
        return False
    if get_root_domain(domain) in V21_BAD_DOMAINS:
        return False
    if re.fullmatch(r"[0-9a-f]{20,}", local):
        return False
    return True

_V21_MX_CACHE = {}

def v21_domain_deliverable(domain):
    """Free-mail aur same-site domains ko check nahi karte. Baaki domains ka MX check (dnspython ho to)."""
    root = get_root_domain(domain)
    if root in FREE_MAIL_DOMAINS or _dns_resolver is None:
        return True
    if root in _V21_MX_CACHE:
        return _V21_MX_CACHE[root]
    ok = True
    try:
        _dns_resolver.resolve(root, "MX", lifetime=4)
    except Exception:
        try:
            _dns_resolver.resolve(root, "A", lifetime=4)
        except Exception as exc:
            if type(exc).__name__ == "NXDOMAIN":
                ok = False
    _V21_MX_CACHE[root] = ok
    return ok

def _v21_find(text):
    out = {}
    if not text:
        return out
    text = str(text)
    plain = {m.strip(".,;:()[]{}<>\"'").lower() for m in EMAIL_REGEX.findall(text)}
    for m in EMAIL_REGEX.findall(v21_normalize(text)):
        em = m.strip(".,;:()[]{}<>\"'").lower()
        if v21_is_valid(em):
            out[em] = em not in plain
    return out

def v21_extract(soup, raw_html=""):
    """Returns {email: method}."""
    found = {}
    if soup is None:
        return found

    def add(text, method):
        for em, obf in _v21_find(text).items():
            found.setdefault(em, method + (" (obfuscated)" if obf else ""))

    add(soup.get_text(" ", strip=True), "Visible text")
    add(soup.get_text("", strip=False), "Split-tag text")
    for a in soup.find_all(["a", "area"], href=True):
        href = a["href"].strip()
        low = href.lower()
        if low.startswith("mailto:"):
            add(unquote(href[7:].split("?", 1)[0]), "mailto link")
        elif "/cdn-cgi/l/email-protection" in low and "#" in href:
            em = decode_cfemail(href.split("#", 1)[1]).lower()
            if v21_is_valid(em):
                found.setdefault(em, "Cloudflare encoded")
        elif "@" in href or "%40" in low:
            add(unquote(href), "link href")
    for tag in soup.find_all(attrs={"data-cfemail": True}):
        em = decode_cfemail(tag["data-cfemail"]).lower()
        if v21_is_valid(em):
            found.setdefault(em, "Cloudflare encoded")
    for tag in soup.find_all(True):
        for attr, val in tag.attrs.items():
            for v in (val if isinstance(val, list) else [val]):
                if isinstance(v, str) and ("@" in v or re.search(r"\[at\]|\(at\)| at | dot |%40|&#|&commat", v, re.I)):
                    add(v, f"Attribute ({attr})")
    for s in soup.find_all("script"):
        txt = s.string or s.get_text("")
        if txt and ("@" in txt or "\\u0040" in txt or "%40" in txt or re.search(r"\b(at|dot)\b", txt, re.I)):
            add(txt, "Script / JSON-LD")
    for c in soup.find_all(string=lambda t: isinstance(t, Comment)):
        add(str(c), "HTML comment")
    if raw_html:
        add(raw_html, "Raw HTML")
    return found

def v21_confidence(method):
    base = method.replace(" (obfuscated)", "")
    if base in ("Visible text", "mailto link", "Cloudflare encoded"):
        level = 0
    elif base in ("Split-tag text", "Script / JSON-LD", "link href") or base.startswith("Attribute"):
        level = 1
    else:
        level = 2
    if "(obfuscated)" in method:
        level = min(2, level + 1)
    return ["High", "Medium", "Low"][level]

def v21_classify(email, site_root):
    """Returns (role_category, group). group = Same Domain / Gmail / Free Mail / Other Domain."""
    local, domain = email.split("@", 1)
    dom_root = get_root_domain(domain)
    token = local.split("+", 1)[0]
    parts = [p for p in re.split(r"[._\-]", token) if p]
    first = re.sub(r"[^a-z]", "", parts[0]) if parts else ""
    joined = re.sub(r"[^a-z]", "", token)
    cat = V21_ROLE_CAT.get(first) or V21_ROLE_CAT.get(joined)
    if not cat and re.fullmatch(r"[a-z]{2,20}(?:[._\-][a-z]{1,20})?\d{0,3}", token):
        cat = "Names"
    if not cat:
        cat = "Other"
    if dom_root == site_root:
        group = "Same Domain"
    elif dom_root in FREE_MAIL_DOMAINS:
        group = "Gmail / Free Mail"
    else:
        group = "Other Domain"
    return cat, group

def _v21_fetch(url, delay, use_browser=False):
    """Returns (soup, final_url, error). Har request se pehle delay, aur 403/429/503 par ek retry."""
    last_err = "Unknown error"
    for attempt in (1, 2):
        if delay and delay > 0:
            time.sleep(float(delay))
        try:
            r = SESSION.get(url, timeout=V21_TIMEOUT, allow_redirects=True)
            code = r.status_code
            if code in (403, 429, 503) and attempt == 1:
                time.sleep(4.0)
                continue
            if code >= 400:
                return None, None, f"HTTP {code}"
            ct = r.headers.get("Content-Type", "").lower()
            if ct and not any(t in ct for t in ("html", "xml", "text")):
                return None, None, "Non-HTML content"
            if _looks_like_challenge(r.text):
                if use_browser:
                    bs = browser_fetch_soup(url)
                    if bs is not None:
                        return bs, r.url, None
                return None, None, "Bot/Cloudflare challenge"
            return BeautifulSoup(r.content, "html.parser"), r.url, None
        except requests.RequestException as exc:
            last_err = str(exc)[:160]
            time.sleep(2.0)
    return None, None, last_err

def _v21_sitemap_urls(root, delay, use_browser):
    soup, _, _ = _v21_fetch(root + "/sitemap.xml", delay, use_browser)
    if soup is None:
        return []
    out = []
    for loc in soup.find_all("loc"):
        u = normalize_url(clean_text(loc.get_text()))
        if u and same_domain(u, root) and not is_asset(u) and v21_kind(urlparse(u).path) != "Other":
            if u not in out:
                out.append(u)
        if len(out) >= V21_MAX_SITEMAP_URLS:
            break
    return out

def v21_scan_site(website, delay=1.0, use_browser=False, max_pages=25, use_contact_pages=True):
    scan = {
        "emails": {}, "pages": [], "page_log": [], "errors": [], "title": "",
        "is_live": False, "socials": set(), "phones": set(),
        "is_vendor": False, "vendor_reason": "", "kinds": set(), "root_domain": "",
    }
    norm = ensure_url(website)
    if not norm:
        scan["errors"].append("Invalid URL")
        return scan
    host = get_host(norm)

    # 1) Homepage: https -> https www -> http (pehla jo kaam kare)
    home_soup, final_url, err = None, None, "Not tried"
    for cand in (f"https://{host}/", f"https://www.{host}/", f"http://{host}/"):
        home_soup, final_url, err = _v21_fetch(cand, delay, use_browser)
        if home_soup is not None:
            break
    if home_soup is None:
        scan["errors"].append(f"Homepage: {err}")
        scan["page_log"].append(f"Homepage | {norm} | FAILED ({err})")
        return scan

    parsed = urlparse(final_url)
    root = f"{parsed.scheme}://{parsed.netloc}"
    scan["root_domain"] = get_root_domain(final_url)
    scan["is_live"] = True
    visited = set()
    queued = set()
    queue = []  # (priority, depth, kind, url)

    def add_queue(u, kind, depth):
        if u in visited or u in queued:
            return
        queued.add(u)
        queue.append((V21_KIND_PRIORITY.get(kind, 9), depth, kind, u))

    def absorb(url, soup, kind):
        found = v21_extract(soup, str(soup)[:800000])
        new_count = 0
        for em, method in found.items():
            if em not in scan["emails"]:
                scan["emails"][em] = {"page": url, "kind": kind, "method": method}
                new_count += 1
        scan["pages"].append(f"{kind}: {url}")
        scan["kinds"].add(kind)
        scan["page_log"].append(f"{kind} | {url} | {len(found)} email(s) ({new_count} new) | OK")
        if not scan["title"] and soup.title:
            scan["title"] = clean_text(soup.title.get_text())[:150]
        scan["socials"].update(_extract_socials(soup))
        scan["phones"].update(_extract_phones(soup))
        is_v, reason = detect_vendor_site(soup, "")
        if is_v:
            scan["is_vendor"] = True
            if reason and reason not in scan["vendor_reason"]:
                scan["vendor_reason"] = (scan["vendor_reason"] + "; " + reason).strip("; ")

    def collect_links(page_url, soup, depth):
        if depth >= 2:
            return
        for a in soup.find_all("a", href=True):
            u = normalize_url(urljoin(page_url, a["href"]))
            if not u or is_asset(u) or not same_domain(u, root):
                continue
            kind = v21_kind(clean_text(a.get_text(" ", strip=True)) + " " + urlparse(u).path)
            if kind != "Other":
                add_queue(u, kind, depth + 1)

    home_key = normalize_url(final_url) or final_url
    visited.add(home_key)
    absorb(final_url, home_soup, "Homepage")

    if not use_contact_pages:
        return scan

    collect_links(final_url, home_soup, 0)

    # 2) Sitemap se Contact / Terms / Privacy / About URLs
    for u in _v21_sitemap_urls(root, delay, use_browser):
        add_queue(u, v21_kind(urlparse(u).path), 1)

    # 3) Queue ko priority ke hisaab se scan karo
    while queue and len(visited) < max_pages:
        queue.sort(key=lambda x: (x[0], x[1]))
        _, depth, kind, u = queue.pop(0)
        key = normalize_url(u) or u
        if key in visited:
            continue
        visited.add(key)
        s, fu, e = _v21_fetch(u, delay, use_browser)
        if s is None:
            scan["page_log"].append(f"{kind} | {u} | - | FAILED ({e})")
            continue
        final_key = normalize_url(fu) or u
        if final_key != key:
            if final_key in visited:
                continue
            visited.add(final_key)
        absorb(fu or u, s, kind)
        collect_links(fu or u, s, depth)

    # 4) Jo core pages abhi tak nahi mile, unke fallback paths try karo
    for kind in V21_CORE_KINDS:
        if kind in scan["kinds"] or len(visited) >= max_pages:
            continue
        for p in V21_FALLBACK_PATHS.get(kind, []):
            u = normalize_url(root + p)
            if not u or u in visited:
                continue
            visited.add(u)
            s, fu, e = _v21_fetch(u, delay, use_browser)
            if s is None:
                scan["page_log"].append(f"{kind} (fallback) | {u} | - | FAILED ({e})")
                continue
            absorb(fu or u, s, kind)
            break

    return scan



# =========================================================
# 14A. EMAIL ENGINE V22 — isolated sessions, smart discovery, parallel pages
# =========================================================
VERSION = "22.0"
V22_TIMEOUT = (8, 22)
V22_PAGE_WORKERS = 5
V22_MAX_SITEMAP_URLS = 120
V22_CORE_KINDS = [
    "Contact Us", "Terms of Service", "Privacy Policy", "About", "FAQ",
    "Advertise / Partner",
]
V22_KIND_PRIORITY = {
    "Contact Us": 0, "Terms of Service": 1, "Privacy Policy": 2,
    "About": 3, "FAQ": 4, "Advertise / Partner": 5, "Our Team": 6,
    "Careers": 7, "Advertiser Information": 8, "Business Inquiries": 9,
    "Editorial": 10,
}
V22_KIND_PATTERNS = [
    ("Contact Us", r"contact|get-in-touch|get in touch|reach-us|reach us"),
    ("Terms of Service", r"terms|conditions|\btos\b|legal|impressum|imprint|disclaimer"),
    ("Privacy Policy", r"privacy|gdpr"),
    ("FAQ", r"\bfaq\b|frequently-asked-questions|frequently asked questions"),
    ("Advertiser Information", r"advertiser information|advertising information|media kit|media-kit"),
    ("Business Inquiries", r"business inquiries|business enquiry|business inquiry|business contact|partnership inquiry"),
    ("Advertise / Partner", r"advertis|write-for-us|write for us|guest post|guest-post|partner|contribute|sponsor"),
    ("Our Team", r"our-team|our team|team|staff|leadership"),
    ("Careers", r"career|careers|jobs|join-our-team|work-with-us"),
    ("Editorial", r"editorial|editor|contributors|submissions"),
]
V22_FALLBACK_PATHS = {
    "Contact Us": ["/contact-us", "/contact", "/contactus", "/get-in-touch", "/reach-us"],
    "Terms of Service": ["/terms-and-conditions", "/terms-of-service", "/terms", "/legal"],
    "Privacy Policy": ["/privacy-policy", "/privacy", "/privacy-notice"],
    "About": ["/about-us", "/about", "/aboutus"],
    "FAQ": ["/faq", "/faqs", "/frequently-asked-questions"],
    "Advertise / Partner": ["/advertise", "/advertise-with-us", "/write-for-us", "/partners"],
}
V22_SKIP_WORDS = (
    "login", "log-in", "register", "sign-up", "signup", "cart", "checkout",
    "search", "our-services", "services", "media", "press",
    "support", "help", "helpdesk", "pagination",
)

def v22_kind(text):
    value = (text or "").lower()
    if any(re.search(rf"(?<![a-z]){re.escape(word)}(?![a-z])", value) for word in V22_SKIP_WORDS):
        return "Other"
    for kind, pattern in V22_KIND_PATTERNS:
        if re.search(pattern, value):
            return kind
    return "Other"

def _v22_new_session(proxy_url=""):
    sess = requests.Session()
    sess.headers.update({
        "User-Agent": SESSION.headers.get("User-Agent", "Mozilla/5.0"),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    })
    if proxy_url:
        sess.proxies.update({"http": proxy_url, "https": proxy_url})
    # Site-level retry policy runs in scan_email_site_with_retry.
    adapter = HTTPAdapter(max_retries=0, pool_connections=8, pool_maxsize=8)
    sess.mount("http://", adapter)
    sess.mount("https://", adapter)
    return sess

def _v22_browser_soup(url, proxy_url="", timeout_ms=25000):
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            opts = {"headless": True}
            if proxy_url:
                pp = urlparse(proxy_url)
                cfg = {"server": f"{pp.scheme}://{pp.hostname}:{pp.port}"}
                if pp.username:
                    cfg["username"] = unquote(pp.username)
                if pp.password:
                    cfg["password"] = unquote(pp.password)
                opts["proxy"] = cfg
            browser = p.chromium.launch(**opts)
            page = browser.new_page()
            page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
            try:
                page.wait_for_load_state("networkidle", timeout=min(5000, timeout_ms))
            except Exception:
                pass
            html = page.content()
            browser.close()
        if _looks_like_challenge(html):
            return None
        return BeautifulSoup(html, "html.parser")
    except Exception:
        return None

def _looks_javascript_rendered(soup):
    if soup is None:
        return False
    text_length = len(soup.get_text(" ", strip=True))
    has_app_mount = bool(soup.select_one("#root, #app, #__next, [data-reactroot], [ng-app]"))
    return text_length < 160 and (has_app_mount or len(soup.find_all("script")) >= 5)


def _v22_fetch(url, delay=0, proxy_url="", use_browser=False):
    """Fetch one page without retrying server denials or bypassing challenges."""
    last_error = "Unknown error"
    if delay and delay > 0:
        time.sleep(float(delay))
    try:
        with _v22_new_session(proxy_url) as sess:
            response = sess.get(url, timeout=V22_TIMEOUT, allow_redirects=True)
            code = response.status_code
            if code >= 400:
                return None, response.url, f"HTTP {code}"
            content_type = response.headers.get("Content-Type", "").lower()
            if content_type and not any(x in content_type for x in ("html", "xml", "text")):
                return None, response.url, "Unsupported content type"
            html = response.text
            final_url = response.url
            if _looks_like_challenge(html):
                return None, final_url, "Bot/Cloudflare challenge"
            soup = BeautifulSoup(response.content, "html.parser")
            if use_browser and _looks_javascript_rendered(soup):
                browser_soup = _v22_browser_soup(final_url, proxy_url=proxy_url)
                if browser_soup is not None:
                    return browser_soup, final_url, None
            return soup, final_url, None
    except requests.RequestException as exc:
        last_error = str(exc)[:180]
    if use_browser and not re.search(r"\bHTTP\s+(?:401|403|404|410|429)\b|challenge", last_error, re.I):
        browser_soup = _v22_browser_soup(url, proxy_url=proxy_url)
        if browser_soup is not None:
            return browser_soup, url, None
    return None, None, last_error

def _v22_sitemap_candidates(root, delay, proxy_url, use_browser):
    """Read robots.txt sitemap declarations, then standard sitemap.xml; follow index files."""
    candidates, seen_maps, page_urls = [], set(), set()
    robots_url = urljoin(root + "/", "robots.txt")
    robots_soup, robots_final, _ = _v22_fetch(robots_url, 0, proxy_url, False)
    if robots_soup:
        robots_text = robots_soup.get_text("\n", strip=True)
        for line in robots_text.splitlines():
            if line.lower().startswith("sitemap:"):
                sm = normalize_url(line.split(":", 1)[1].strip())
                if sm and same_domain(sm, root):
                    candidates.append(sm)
    standard = normalize_url(root.rstrip("/") + "/sitemap.xml")
    if standard:
        candidates.append(standard)

    # A bounded sitemap index walk prevents crawling arbitrary sitemap archives.
    while candidates and len(seen_maps) < 12 and len(page_urls) < V22_MAX_SITEMAP_URLS:
        sitemap_url = candidates.pop(0)
        if sitemap_url in seen_maps:
            continue
        seen_maps.add(sitemap_url)
        soup, _, err = _v22_fetch(sitemap_url, 0, proxy_url, use_browser)
        if not soup:
            continue
        for loc in soup.find_all("loc"):
            value = normalize_url(clean_text(loc.get_text()))
            if not value or not same_domain(value, root) or is_asset(value):
                continue
            path = urlparse(value).path.lower()
            if "sitemap" in path and len(seen_maps) < 12:
                if value not in seen_maps:
                    candidates.append(value)
                continue
            kind = v22_kind(path)
            if kind != "Other":
                page_urls.add(value)
            if len(page_urls) >= V22_MAX_SITEMAP_URLS:
                break
    return list(page_urls)

def v22_scan_site(website, delay=1.0, use_browser=False, max_pages=25,
                  use_contact_pages=True, proxy_url="", progress_cb=None,
                  cancel_event=None, priority_pages=None):
    scan = {
        "emails": {}, "pages": [], "page_log": [], "errors": [], "title": "",
        "is_live": False, "socials": set(), "phones": set(),
        "is_vendor": False, "vendor_reason": "", "kinds": set(), "root_domain": "",
    }
    say = progress_cb or (lambda *args, **kwargs: None)
    is_cancelled = lambda: bool(cancel_event and cancel_event.is_set())
    norm = ensure_url(website)
    if not norm:
        scan["errors"].append("Invalid URL")
        return scan

    host = get_host(norm)
    home_soup, final_url, err = None, None, "Not tried"
    # Try normalized host variants until the homepage succeeds; successful homepage is parsed once.
    for candidate in (f"https://{host}/", f"https://www.{host}/", f"http://{host}/"):
        if is_cancelled():
            scan["errors"].append("Skipped by user")
            return scan
        home_soup, final_url, err = _v22_fetch(candidate, delay, proxy_url, use_browser)
        if home_soup is not None:
            break
    if home_soup is None:
        scan["errors"].append(f"Homepage: {err}")
        scan["page_log"].append(f"Homepage | {norm} | FAILED ({err})")
        return scan

    parsed = urlparse(final_url or norm)
    root = f"{parsed.scheme}://{parsed.netloc}"
    scan["root_domain"] = get_root_domain(final_url or norm)
    scan["is_live"] = True
    visited = {normalize_url(final_url or norm) or (final_url or norm)}

    def absorb(page_url, soup, kind):
        found = v21_extract(soup, str(soup)[:800000])
        new_count = 0
        for email, method in found.items():
            if email not in scan["emails"]:
                scan["emails"][email] = {"page": page_url, "kind": kind, "method": method}
                new_count += 1
        scan["pages"].append(f"{kind}: {page_url}")
        scan["kinds"].add(kind)
        scan["page_log"].append(f"{kind} | {page_url} | {len(found)} email(s) ({new_count} new) | OK")
        if not scan["title"] and soup.title:
            scan["title"] = clean_text(soup.title.get_text())[:150]
        scan["socials"].update(_extract_socials(soup))
        scan["phones"].update(_extract_phones(soup))
        vendor, reason = detect_vendor_site(soup, "")
        if vendor:
            scan["is_vendor"] = True
            if reason and reason not in scan["vendor_reason"]:
                scan["vendor_reason"] = (scan["vendor_reason"] + "; " + reason).strip("; ")

    absorb(final_url or norm, home_soup, "Homepage")
    if not use_contact_pages or is_cancelled():
        return scan

    discovered = {}
    def add_candidate(url, anchor_text=""):
        clean = normalize_url(url)
        if not clean or not same_domain(clean, root) or is_asset(clean):
            return
        combined = f"{anchor_text} {urlparse(clean).path}"
        kind = v22_kind(combined)
        if kind != "Other" and clean not in visited:
            discovered.setdefault(clean, kind)

    # One pass over homepage anchors; anchor text and URL are both considered.
    for anchor in home_soup.find_all("a", href=True):
        label = clean_text(anchor.get_text(" ", strip=True)) + " " + clean_text(anchor.get("aria-label", ""))
        add_candidate(urljoin(final_url or norm, anchor["href"]), label)

    # Sitemap discovery is bounded and filtered to approved categories only.
    for sitemap_url in _v22_sitemap_candidates(root, delay, proxy_url, use_browser):
        add_candidate(sitemap_url)

    # Add only the agreed core fallback paths when a category has no discovered URL.
    found_kinds = set(discovered.values())
    for kind in V22_CORE_KINDS:
        if kind in found_kinds:
            continue
        for path in V22_FALLBACK_PATHS.get(kind, []):
            candidate = normalize_url(root.rstrip("/") + path)
            if candidate and candidate not in visited and candidate not in discovered:
                discovered[candidate] = kind
                break

    priority_kind_names = {
        "contact": "Contact Us",
        "about": "About",
        "faq": "FAQ",
    }
    preferred_kinds = [
        priority_kind_names.get(str(name).strip().lower())
        for name in (priority_pages or [])
    ]
    preferred_kinds = [kind for kind in preferred_kinds if kind]
    priority_order = {kind: index for index, kind in enumerate(preferred_kinds)}
    ordered = sorted(
        discovered.items(),
        key=lambda item: (
            0 if item[1] in priority_order else 1,
            priority_order.get(item[1], V22_KIND_PRIORITY.get(item[1], 99)),
            item[0],
        ),
    )
    ordered = ordered[:max(0, int(max_pages) - len(visited))]
    say("queue", {"pending": len(ordered), "completed": 1, "current_url": final_url or norm})

    # Parallel page fetches; extraction is absorbed as soon as each response arrives.
    max_workers = max(1, min(V22_PAGE_WORKERS, len(ordered) or 1))
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = {}
        for url, kind in ordered:
            if is_cancelled():
                break
            futures[pool.submit(_v22_fetch, url, delay, proxy_url, use_browser)] = (url, kind)
        completed = 1
        for future in as_completed(futures):
            url, kind = futures[future]
            if is_cancelled():
                scan["page_log"].append(f"{kind} | {url} | - | SKIPPED")
                continue
            try:
                soup, final_page_url, page_error = future.result()
            except Exception as exc:
                soup, final_page_url, page_error = None, None, str(exc)[:180]
            completed += 1
            if soup is None:
                scan["page_log"].append(f"{kind} | {url} | - | FAILED ({page_error})")
                scan["errors"].append(f"{kind}: {url} — {page_error}")
            else:
                final_page_url = final_page_url or url
                final_key = normalize_url(final_page_url) or final_page_url
                if final_key not in visited:
                    visited.add(final_key)
                    absorb(final_page_url, soup, kind)
            say("page", {
                "completed": completed, "pending": max(0, len(ordered) + 1 - completed),
                "current_url": url, "emails_found": len(scan["emails"]),
            })
    if is_cancelled():
        scan["errors"].append("Skipped by user; partial results preserved")
    return scan

# V22 keeps the public scanner name used by the existing UI and other tools.
def v21_scan_site(website, delay=1.0, use_browser=False, max_pages=25,
                  use_contact_pages=True, proxy_url="", progress_cb=None,
                  cancel_event=None, priority_pages=None, keep_tlds=None,
                  skip_patterns=None):
    return scan_email_site_with_retry(
        website, delay=delay, use_browser=use_browser, max_pages=max_pages,
        use_contact_pages=use_contact_pages, proxy_url=proxy_url,
        progress_cb=progress_cb, cancel_event=cancel_event,
        priority_pages=priority_pages, keep_tlds=keep_tlds,
        skip_patterns=skip_patterns,
    )


def v21_build_record(website, scan, extra=None):
    site_root = scan.get("root_domain") or get_root_domain(website)
    is_live = bool(scan.get("is_live"))
    is_vendor = bool(scan.get("is_vendor"))

    rows = []
    for em, meta in scan["emails"].items():
        if not v21_domain_deliverable(em.split("@", 1)[1]):
            continue
        cat, group = v21_classify(em, site_root)
        rows.append({
            "email": em, "cat": cat, "group": group, "rank": V21_CAT_RANK.get(cat, 5),
            "meta": meta, "conf": v21_confidence(meta["method"]),
        })

    group_order = {"Same Domain": 0, "Gmail / Free Mail": 1, "Other Domain": 2}
    conf_rank = {"High": 0, "Medium": 1, "Low": 2}
    rows.sort(key=lambda r: (group_order[r["group"]], r["rank"], conf_rank[r["conf"]], r["email"]))

    def bucket(group=None, cat=None):
        return [
            r["email"] for r in rows
            if (group is None or r["group"] == group) and (cat is None or r["cat"] == cat)
        ]

    same_all = bucket("Same Domain")
    free_all = bucket("Gmail / Free Mail")
    other_all = bucket("Other Domain")
    best = rows[0] if rows else None
    hidden_count = sum(1 for r in rows if "(obfuscated)" in r["meta"]["method"])

    same_cats = {r["cat"] for r in rows if r["group"] == "Same Domain"}
    if is_vendor:
        quality = "Vendor Site"
    elif same_cats & {"Info", "Admin", "Sales", "Names", "Marketing"}:
        quality = "A • Same Domain Priority"
    elif "Other" in same_cats:
        quality = "B • Same Domain Outreach Role"
    elif "Support" in same_cats:
        quality = "C • Same Domain Support"
    elif free_all:
        quality = "D • Gmail / Free Mail"
    elif other_all:
        quality = "E • Other Domain"
    else:
        quality = "—"

    if not is_live:
        status_label = "Dead Site"
    elif rows:
        status_label = "Found (Vendor Site)" if is_vendor else "Found"
    else:
        status_label = "No public email found"

    kinds = sorted(scan.get("kinds", set()))
    rec = {
        "Website": website,
        "Root Domain": site_root,
        "Site Status": "Live" if is_live else "Dead",
        "Site Type": "Vendor / Guest-Post Site" if is_vendor else "Genuine Site",
        "Quality": quality,
        "Status": status_label,
        "Best Email": best["email"] if best else "",
        "Best Email Group": best["group"] if best else "",
        "Best Email Type": best["cat"] if best else "",
        "Best Email Found On": best["meta"]["page"] if best else "",
        "Best Email Method": best["meta"]["method"] if best else "",
        "Best Email Confidence": best["conf"] if best else "",
        "Info Emails (Same Domain)": ", ".join(bucket("Same Domain", "Info")),
        "Admin Emails (Same Domain)": ", ".join(bucket("Same Domain", "Admin")),
        "Sales Emails (Same Domain)": ", ".join(bucket("Same Domain", "Sales")),
        "Names Emails (Same Domain)": ", ".join(bucket("Same Domain", "Names")),
        "Marketing Emails (Same Domain)": ", ".join(bucket("Same Domain", "Marketing")),
        "Other Role Emails (Same Domain)": ", ".join(bucket("Same Domain", "Other")),
        "Support Emails (Same Domain)": ", ".join(bucket("Same Domain", "Support")),
        "Same Domain Emails (All)": ", ".join(same_all),
        # Preserve the exact page where each same-domain email was first discovered.
        "Same Domain Email Sources": json.dumps({
            r["email"]: r["meta"].get("page", "")
            for r in rows if r["group"] == "Same Domain"
        }, ensure_ascii=False),
        "Gmail / Free Mail Emails": ", ".join(free_all),
        "Other Domain Emails": ", ".join(other_all),
        "Email Count": len(rows),
        "Same Domain Count": len(same_all),
        "Free Mail Count": len(free_all),
        "Other Domain Count": len(other_all),
        "Hidden / Obfuscated Count": hidden_count,
        "Pages Scanned": len(scan.get("pages", [])),
        "Pages Covered": ", ".join(kinds),
        "Page Log": " || ".join(scan.get("page_log", [])),
        "Vendor Signals": scan.get("vendor_reason", ""),
        "Site Title": scan.get("title", ""),
        "Phones": ", ".join(sorted(scan.get("phones", [])))[:300],
        "Social Profiles": " | ".join(sorted(scan.get("socials", [])))[:800],
        "Errors": " | ".join(scan.get("errors", [])[:5]),
        "Scanned At": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
    if extra:
        rec.update(extra)
    return rec

def v21_self_test():
    """Offline check: python mein is function ko call karke output dekhein."""
    html = """<footer>Write: info [at] acme-shop.com</footer>
    <a href="mailto:Sales@acme-shop.com?subject=hi">x</a>
    <script>var m = "support" + "@" + "acme-shop.com";</script>
    <a href="mailto:contact@gmail.com">g</a>
    <!-- marketing(at)acme-shop(dot)com -->"""
    soup = BeautifulSoup(html, "html.parser")
    print(v21_extract(soup, html))

def decode_cfemail(encoded):
    try:
        key = int(encoded[:2], 16)
        return "".join(chr(int(encoded[i:i + 2], 16) ^ key) for i in range(2, len(encoded), 2))
    except Exception:
        return ""

def _extract_socials(soup):
    socials = set()
    for a in soup.find_all("a", href=True):
        h = a["href"]
        host = get_host(h) if h.startswith("http") else ""
        if host and any(host == d or host.endswith("." + d) for d in SOCIAL_DOMAINS):
            if not any(s in h.lower() for s in SHARE_URL_PATTERNS):
                socials.add(h.split("?")[0])
    return socials

def _extract_phones(soup):
    phones = set()
    for a in soup.find_all("a", href=True):
        if a["href"].lower().startswith("tel:"):
            phones.add(a["href"][4:].strip())
    return phones

def detect_vendor_site(soup, raw_html: str = "") -> tuple[bool, str]:
    if not soup:
        return False, ""
    signals = []
    nav_and_links_text = []
    for a in soup.find_all("a", href=True):
        txt = clean_text(a.get_text(" ", strip=True)).lower()
        href = str(a.get("href") or "").lower()
        if txt:
            nav_and_links_text.append(txt)
        combined = f"{txt} {href}"
        for phrase in VENDOR_GUEST_POST_PHRASES:
            if phrase in combined and phrase not in signals:
                signals.append(phrase)

    body_sample = clean_text(soup.get_text(" ", strip=True))[:15000].lower()
    for phrase in ("guest post", "sponsored post", "write for us", "link insertion", "buy backlinks", "paid post"):
        if phrase in body_sample and phrase not in signals:
            signals.append(phrase)

    nav_blob = " | ".join(nav_and_links_text[:120])
    matched_niches = []
    for niche_name, keywords in MULTI_NICHE_CLUSTERS.items():
        if any(re.search(rf"\b{re.escape(kw)}\b", nav_blob) for kw in keywords):
            matched_niches.append(niche_name)

    if len(matched_niches) >= 4:
        signals.append(f"Multi-niche mix ({len(matched_niches)} niches: {', '.join(matched_niches[:5])})")

    is_vendor = bool(signals)
    return is_vendor, "; ".join(signals[:4])

# =========================================================
# 15. FAST (TOXIC AUDIT) HELPERS — ye purane tools use karte hain
# =========================================================
FAST_TIMEOUT = (4, 7)
FAST_MAX_BYTES = 1_500_000

def _create_fast_session():
    s = requests.Session()
    s.headers.update(SESSION.headers)
    ad = HTTPAdapter(max_retries=Retry(total=1, connect=1, backoff_factor=0.2), pool_connections=80, pool_maxsize=80)
    s.mount("http://", ad)
    s.mount("https://", ad)
    return s

_FAST_LOCAL = threading.local()

def _fast_session():
    if not hasattr(_FAST_LOCAL, "s"):
        _FAST_LOCAL.s = _create_fast_session()
    return _FAST_LOCAL.s

def fast_fetch_soup(url, use_browser=False):
    try:
        r = _fast_session().get(url, timeout=FAST_TIMEOUT, allow_redirects=True, stream=True)
        if r.status_code >= 400:
            r.close()
            if use_browser and r.status_code in (403, 429, 503):
                bs = browser_fetch_soup(url)
                return (bs, None) if bs else (None, f"HTTP {r.status_code}")
            return None, f"HTTP {r.status_code}"
        ct = r.headers.get("Content-Type", "").lower()
        if ct and not any(t in ct for t in ("html", "xml", "text")):
            r.close()
            return None, "Unsupported content type"
        buf, size = [], 0
        for chunk in r.iter_content(65536):
            buf.append(chunk)
            size += len(chunk)
            if size >= FAST_MAX_BYTES:
                break
        r.close()
        html = b"".join(buf).decode(r.encoding or "utf-8", errors="replace")
        if _looks_like_challenge(html):
            if use_browser:
                bs = browser_fetch_soup(url)
                if bs:
                    return bs, None
            return None, "Bot/Cloudflare challenge page detected"
        try:
            return BeautifulSoup(html, "lxml"), None
        except Exception:
            return BeautifulSoup(html, "html.parser"), None
    except requests.exceptions.Timeout:
        return None, "Timeout"
    except Exception as exc:
        return None, str(exc)[:120]

# =========================================================
# 16. SCAN HISTORY DATABASE (UI-independent part)
# =========================================================
def init_history_db():
    os.makedirs(os.path.dirname(os.path.abspath(HISTORY_DB)), exist_ok=True)
    with sqlite3.connect(HISTORY_DB) as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS scan_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            tool TEXT NOT NULL,
            target TEXT NOT NULL,
            primary_count INTEGER DEFAULT 0,
            secondary_count INTEGER DEFAULT 0,
            status TEXT DEFAULT 'Completed',
            details TEXT DEFAULT '{}'
        )""")
        conn.commit()

def load_persistent_history(limit=1000):
    try:
        with sqlite3.connect(HISTORY_DB) as conn:
            rows = conn.execute(
                "SELECT timestamp, tool, target, primary_count, secondary_count, status, id "
                "FROM scan_history ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [
            {"Timestamp": r[0], "Tool": r[1], "Target / Input": r[2],
             "Primary Metric": r[3], "Secondary Metric": r[4], "Status": r[5], "ID": r[6]}
            for r in rows
        ]
    except Exception:
        return []

# =========================================================
# 16B. DOMAIN FILTER ENGINE (Include / Exclude • TLD • Junk)
# =========================================================
COMMON_TLD_CHOICES = [
    ".com", ".net", ".org", ".edu", ".gov", ".pk", ".co.uk", ".in",
    ".io", ".info", ".biz", ".co", ".us", ".ae",
]
SHARE_LINK_DOMAINS = {
    "bit.ly", "goo.gl", "t.co", "ow.ly", "tinyurl.com", "buff.ly", "lnkd.in",
    "wa.me", "addthis.com", "sharethis.com", "addtoany.com", "is.gd", "rebrand.ly",
}
PLATFORM_DOMAINS = {
    "google.com", "apple.com", "microsoft.com", "amazon.com", "wordpress.com",
    "wordpress.org", "wp.com", "blogspot.com", "wixsite.com", "medium.com",
    "github.com", "cloudflare.com", "w3.org", "schema.org", "gravatar.com",
    "wikipedia.org", "archive.org",
}
WA_DOCS_DOMAINS = {
    "whatsapp.com", "api.whatsapp.com", "chat.whatsapp.com", "web.whatsapp.com", "wa.me", "wa.link",
    "docs.google.com", "drive.google.com", "sheets.google.com", "slides.google.com", "forms.gle",
    "forms.google.com", "dropbox.com", "1drv.ms", "onedrive.live.com", "docdroid.net", "scribd.com",
    "slideshare.net", "notion.so", "notion.site", "docs.microsoft.com", "office.com",
}
WA_DOCS_GROUP = "WhatsApp & Docs / file-sharing links"
JUNK_DOMAIN_GROUPS = {
    WA_DOCS_GROUP: WA_DOCS_DOMAINS,
    "Social media": SOCIAL_DOMAINS,
    "Free mail (gmail, yahoo, outlook...)": FREE_MAIL_DOMAINS,
    "Share links & URL shorteners": SHARE_LINK_DOMAINS,
    "Big platforms / infra": PLATFORM_DOMAINS,
}

def _df_host(value) -> str:
    """Host from a URL, bare domain or email address ('' if not found)."""
    text = str(value or "").strip().lower()
    if not text or text in ("nan", "none"):
        return ""
    if "@" in text and "://" not in text:
        text = text.rsplit("@", 1)[1]
    return get_host(text)

def _host_in_set(host: str, domain_set) -> bool:
    """True if host or any parent domain of it is in domain_set (subdomains included)."""
    if not host or not domain_set:
        return False
    parts = host.split(".")
    return any(".".join(parts[i:]) in domain_set for i in range(len(parts) - 1))

def parse_domain_list(raw) -> set:
    """'example.com, https://www.foo.com/x, *.bar.com' -> {'example.com','foo.com','bar.com'}"""
    out = set()
    for tok in re.split(r"[\s,;|]+", str(raw or "")):
        tok = tok.strip().strip("'\"").lstrip("*.")
        if not tok:
            continue
        host = _df_host(tok)
        if host and "." in host:
            out.add(host)
    return out

def parse_tld_list(items) -> set:
    """['.com', 'pk', '*.co.uk'] -> {'com','pk','co.uk'}"""
    out = set()
    for item in items:
        for tok in re.split(r"[\s,;|]+", str(item or "")):
            tok = tok.strip().lower().lstrip("*.").strip(".")
            if tok and re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)*", tok):
                out.add(tok)
    return out

def domain_filter_check(value, cfg):
    """Return (keep: bool, reason: str).
    Priority: My blacklist > Exclude list > Junk groups > TLD rule > Include list."""
    if not cfg or not cfg.get("active"):
        return True, ""
    raw = str(value or "")
    host = _df_host(raw)
    if not host:
        # A domain we cannot read can never satisfy a whitelist.
        return (False, "No readable domain") if cfg.get("include") else (True, "")
    if cfg.get("blacklist") and _host_in_set(host, cfg["blacklist"]):
        return False, "My blacklist"
    if cfg.get("exclude") and _host_in_set(host, cfg["exclude"]):
        return False, "Excluded domain"
    for group in cfg.get("junk", []):
        if _host_in_set(host, JUNK_DOMAIN_GROUPS.get(group, set())):
            return False, f"Junk: {group}"
        if group.startswith("Share links") and "://" in raw:
            low = raw.lower()
            if any(p in low for p in SHARE_URL_PATTERNS):
                return False, f"Junk: {group}"
    tlds, mode = cfg.get("tlds", set()), cfg.get("tld_mode", "off")
    if mode == "exclude":
        # Protected TLDs (.com / .pk by default) are never removed by the TLD rule.
        tlds = tlds - cfg.get("protect_tlds", set())
    if tlds and mode != "off":
        matched = any(host.endswith("." + t) for t in tlds)
        if mode == "only" and not matched:
            return False, "TLD not allowed"
        if mode == "exclude" and matched:
            return False, "TLD blocked"
    if cfg.get("include") and not _host_in_set(host, cfg["include"]):
        return False, "Not in include list"
    return True, ""

def filter_urls_by_domain(urls, cfg):
    """Filter a list of URLs. Returns (kept_urls, skipped=[(url, reason), ...])."""
    kept, skipped = [], []
    for u in urls:
        ok, why = domain_filter_check(u, cfg)
        if ok:
            kept.append(u)
        else:
            skipped.append((u, why))
    return kept, skipped

def apply_domain_filter_df(df, cfg, columns):
    """Filter a DataFrame row-wise using the first non-empty column from `columns`.
    Returns (filtered_df, Counter_of_removal_reasons)."""
    reasons = Counter()
    if df is None or df.empty or not cfg or not cfg.get("active"):
        return df, reasons
    cols = [c for c in columns if c in df.columns]
    if not cols:
        return df, reasons
    keep = []
    for row in df[cols].astype(str).itertuples(index=False):
        value = next((v for v in row if v.strip() not in ("", "nan", "None")), "")
        ok, why = domain_filter_check(value, cfg)
        keep.append(ok)
        if not ok:
            reasons[why] += 1
    return df[keep], reasons

def format_filter_reasons(reasons) -> str:
    return " • ".join(f"{k}: {v}" for k, v in reasons.most_common())



# =========================================================
# 23. CRAWL DATABASE — purana (old) aur naya (new) data alag, status + timestamp ke sath
# =========================================================
# Ye poora section Streamlit se independent hai (GitHub Actions mein bhi chalta hai).
#
# Har record ka `status` hota hai:
#   "new"  -> is record ko LATEST run mein pehli dafa dekha gaya
#   "old"  -> pichhle runs mein pehle se maujood tha
# Har naye run ke shuru mein purane "new" records automatically "old" ho jaate hain.
# Har table mein first_seen / last_seen (UTC) aur first_run_id / last_run_id hain.
# Convenience views bhi bante hain: backlinks_new / backlinks_old, domains_new / ...
# =========================================================
from contextlib import closing, contextmanager
from datetime import timezone

STATUS_NEW = "new"
STATUS_OLD = "old"
CRAWL_TABLES = ("articles", "backlinks", "domains", "site_scans", "emails")


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def set_db_path(path):
    """Is process ka database file badlo (CLI --db / tests)."""
    global HISTORY_DB
    if path:
        HISTORY_DB = os.path.abspath(path)
    return HISTORY_DB


def db_connect(db_path=None):
    path = os.path.abspath(db_path or HISTORY_DB)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    conn = sqlite3.connect(path, timeout=60)
    conn.row_factory = sqlite3.Row
    return conn


@contextmanager
def db_session(db_path=None):
    conn = db_connect(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


_CRAWL_SCHEMA = """
CREATE TABLE IF NOT EXISTS scan_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    tool TEXT NOT NULL,
    target TEXT NOT NULL,
    primary_count INTEGER DEFAULT 0,
    secondary_count INTEGER DEFAULT 0,
    status TEXT DEFAULT 'Completed',
    details TEXT DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS crawl_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    trigger_type TEXT DEFAULT 'manual',
    batch_id TEXT DEFAULT '',
    status TEXT DEFAULT 'running',
    articles_found INTEGER DEFAULT 0,
    articles_new INTEGER DEFAULT 0,
    backlinks_found INTEGER DEFAULT 0,
    backlinks_new INTEGER DEFAULT 0,
    domains_new INTEGER DEFAULT 0,
    unique_domains INTEGER DEFAULT 0,
    sites_scanned INTEGER DEFAULT 0,
    emails_found INTEGER DEFAULT 0,
    emails_new INTEGER DEFAULT 0,
    db_size_mb REAL DEFAULT 0,
    notes TEXT DEFAULT '',
    config_json TEXT DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS articles (
    article_url TEXT PRIMARY KEY,
    category_url TEXT DEFAULT '',
    title TEXT DEFAULT '',
    page_no INTEGER DEFAULT 0,
    crawl_status TEXT DEFAULT 'pending',
    crawl_error TEXT DEFAULT '',
    last_crawled TEXT,
    first_seen TEXT NOT NULL,
    last_seen TEXT NOT NULL,
    first_run_id INTEGER,
    last_run_id INTEGER,
    status TEXT NOT NULL DEFAULT 'new'
);
CREATE TABLE IF NOT EXISTS backlinks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    backlink_url TEXT NOT NULL,
    anchor_text TEXT DEFAULT '',
    source_article_url TEXT DEFAULT '',
    link_type TEXT DEFAULT '',
    target_domain TEXT DEFAULT '',
    root_domain TEXT DEFAULT '',
    article_title TEXT DEFAULT '',
    context TEXT DEFAULT '',
    first_seen TEXT NOT NULL,
    last_seen TEXT NOT NULL,
    first_run_id INTEGER,
    last_run_id INTEGER,
    status TEXT NOT NULL DEFAULT 'new',
    UNIQUE (backlink_url, anchor_text, source_article_url, link_type)
);
CREATE TABLE IF NOT EXISTS domains (
    root_domain TEXT PRIMARY KEY,
    representative_url TEXT DEFAULT '',
    matched_urls_count INTEGER DEFAULT 0,
    filter_status TEXT DEFAULT 'kept',
    filter_reason TEXT DEFAULT '',
    first_seen TEXT NOT NULL,
    last_seen TEXT NOT NULL,
    first_run_id INTEGER,
    last_run_id INTEGER,
    status TEXT NOT NULL DEFAULT 'new'
);
CREATE TABLE IF NOT EXISTS site_scans (
    root_domain TEXT PRIMARY KEY,
    website TEXT DEFAULT '',
    site_status TEXT DEFAULT '',
    site_type TEXT DEFAULT '',
    quality TEXT DEFAULT '',
    email_count INTEGER DEFAULT 0,
    record_json TEXT DEFAULT '{}',
    first_seen TEXT NOT NULL,
    last_seen TEXT NOT NULL,
    first_run_id INTEGER,
    last_run_id INTEGER,
    status TEXT NOT NULL DEFAULT 'new'
);
CREATE TABLE IF NOT EXISTS emails (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    root_domain TEXT NOT NULL,
    website TEXT DEFAULT '',
    email TEXT NOT NULL,
    email_group TEXT DEFAULT '',
    email_type TEXT DEFAULT '',
    confidence TEXT DEFAULT '',
    method TEXT DEFAULT '',
    found_on TEXT DEFAULT '',
    verification_status TEXT NOT NULL DEFAULT 'Pending',
    verification_note TEXT DEFAULT '',
    first_seen TEXT NOT NULL,
    last_seen TEXT NOT NULL,
    first_run_id INTEGER,
    last_run_id INTEGER,
    status TEXT NOT NULL DEFAULT 'new',
    UNIQUE (root_domain, email)
);
CREATE INDEX IF NOT EXISTS idx_backlinks_root ON backlinks(root_domain);
CREATE INDEX IF NOT EXISTS idx_backlinks_status ON backlinks(status);
CREATE INDEX IF NOT EXISTS idx_emails_status ON emails(status);
CREATE INDEX IF NOT EXISTS idx_domains_status ON domains(status);
"""


def init_crawler_db(db_path=None):
    """Saari tables + new/old views + persistent crawl queue banata hai."""
    with db_session(db_path) as c:
        c.executescript(_CRAWL_SCHEMA)
        c.execute("""
            CREATE TABLE IF NOT EXISTS crawl_queue (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                url TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Pending',
                job_type TEXT NOT NULL DEFAULT 'category',
                extract_emails TEXT NOT NULL DEFAULT 'Auto',
                page_from INTEGER DEFAULT 1,
                page_to INTEGER DEFAULT 3,
                max_pages INTEGER DEFAULT 25,
                priority_pages TEXT DEFAULT '["Home","About","Contact","FAQ"]',
                request_delay REAL DEFAULT NULL,
                use_browser INTEGER DEFAULT NULL,
                articles_found INTEGER DEFAULT 0,
                backlinks_found INTEGER DEFAULT 0,
                unique_domains INTEGER DEFAULT 0,
                emails_found INTEGER DEFAULT 0,
                emails_filtered INTEGER DEFAULT 0,
                error_note TEXT DEFAULT '',
                batch_id TEXT DEFAULT '',
                added_at TEXT NOT NULL,
                started_at TEXT DEFAULT '',
                finished_at TEXT DEFAULT ''
            )
        """)
        email_columns = {row["name"] for row in c.execute("PRAGMA table_info(emails)").fetchall()}
        if "verification_status" not in email_columns:
            c.execute("ALTER TABLE emails ADD COLUMN verification_status TEXT NOT NULL DEFAULT 'Pending'")
        if "verification_note" not in email_columns:
            c.execute("ALTER TABLE emails ADD COLUMN verification_note TEXT DEFAULT ''")
        queue_columns = {row["name"] for row in c.execute("PRAGMA table_info(crawl_queue)").fetchall()}
        if "emails_filtered" not in queue_columns:
            c.execute("ALTER TABLE crawl_queue ADD COLUMN emails_filtered INTEGER DEFAULT 0")
        if "batch_id" not in queue_columns:
            c.execute("ALTER TABLE crawl_queue ADD COLUMN batch_id TEXT DEFAULT ''")
        if "max_pages" not in queue_columns:
            c.execute("ALTER TABLE crawl_queue ADD COLUMN max_pages INTEGER DEFAULT 25")
        if "priority_pages" not in queue_columns:
            c.execute("ALTER TABLE crawl_queue ADD COLUMN priority_pages TEXT DEFAULT '[\"Home\",\"About\",\"Contact\",\"FAQ\"]'")
        if "request_delay" not in queue_columns:
            c.execute("ALTER TABLE crawl_queue ADD COLUMN request_delay REAL DEFAULT NULL")
        if "use_browser" not in queue_columns:
            c.execute("ALTER TABLE crawl_queue ADD COLUMN use_browser INTEGER DEFAULT NULL")
        run_columns = {row["name"] for row in c.execute("PRAGMA table_info(crawl_runs)").fetchall()}
        if "unique_domains" not in run_columns:
            c.execute("ALTER TABLE crawl_runs ADD COLUMN unique_domains INTEGER DEFAULT 0")
        if "batch_id" not in run_columns:
            c.execute("ALTER TABLE crawl_runs ADD COLUMN batch_id TEXT DEFAULT ''")
        c.execute("CREATE INDEX IF NOT EXISTS idx_crawl_queue_status ON crawl_queue(status, id)")
        for table in CRAWL_TABLES:
            c.execute(f"CREATE VIEW IF NOT EXISTS {table}_new AS SELECT * FROM {table} WHERE status = 'new'")
            c.execute(f"CREATE VIEW IF NOT EXISTS {table}_old AS SELECT * FROM {table} WHERE status = 'old'")


def enqueue_urls(
    urls, job_type="category", extract_emails="Auto", page_from=1, page_to=3,
    max_pages=DEFAULT_EMAIL_MAX_PAGES, priority_pages=None, request_delay=None,
    use_browser=None, db_path=None,
):
    """URLs ko existing SQLite database ki persistent queue mein Pending status se add karta hai."""
    init_crawler_db(db_path)
    raw_urls = urls.splitlines() if isinstance(urls, str) else list(urls or [])
    normalized, seen = [], set()
    for raw in raw_urls:
        url = ensure_url(raw)
        if url and url not in seen:
            normalized.append(url)
            seen.add(url)
    if job_type not in (
        "category", "site_emails", "backlinks_only", "emails_only", "email_filter",
        "combined", "unique_domains",
    ):
        raise ValueError("Unsupported crawl queue job_type")
    email_mode = str(extract_emails or "Auto").strip().title()
    if email_mode not in ("Auto", "Manual"):
        email_mode = "Auto"
    p_from = max(1, int(page_from or 1))
    p_to = max(p_from, int(page_to or p_from))
    site_max_pages = max(1, min(500, int(max_pages or DEFAULT_EMAIL_MAX_PAGES)))
    allowed_priorities = {"Home", "About", "Contact", "FAQ"}
    selected_priorities = [
        item for item in (priority_pages or ["Home", "About", "Contact", "FAQ"])
        if item in allowed_priorities
    ]
    priorities_json = json.dumps(list(dict.fromkeys(selected_priorities)))
    queue_delay = None if request_delay is None else max(0.0, min(30.0, float(request_delay)))
    queue_browser = None if use_browser is None else int(bool(use_browser))
    now, ids = utc_now(), []
    with db_session(db_path) as conn:
        for url in normalized:
            cur = conn.execute(
                """INSERT INTO crawl_queue
                   (url,status,job_type,extract_emails,page_from,page_to,max_pages,priority_pages,
                    request_delay,use_browser,added_at)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                (url, "Pending", job_type, email_mode, p_from, p_to,
                 site_max_pages, priorities_json, queue_delay, queue_browser, now),
            )
            ids.append(int(cur.lastrowid))
    return ids


def load_queue_df(db_path=None):
    """Queue ko dashboard ke liye DataFrame mein return karta hai."""
    init_crawler_db(db_path)
    with db_session(db_path) as conn:
        rows = conn.execute("SELECT * FROM crawl_queue ORDER BY id DESC").fetchall()
    return pd.DataFrame([dict(row) for row in rows])


def assign_pending_queue_batch(batch_id, db_path=None) -> int:
    """Tag all pending queue entries with the workflow batch that will process them."""
    if not str(batch_id or "").strip():
        raise ValueError("Queue batch ID cannot be empty")
    with db_session(db_path) as conn:
        cur = conn.execute(
            "UPDATE crawl_queue SET batch_id=? WHERE status='Pending'",
            (str(batch_id).strip(),),
        )
        return cur.rowcount


def delete_crawl_queue_items(statuses, db_path=None) -> int:
    """Delete only completed/failed queue history; active and pending jobs are protected."""
    allowed = {"Completed", "Failed"}
    selected = sorted(set(statuses or []))
    if not selected:
        return 0
    if not set(selected).issubset(allowed):
        raise ValueError("Only Completed and Failed queue items can be deleted")
    placeholders = ",".join("?" for _ in selected)
    with db_session(db_path) as conn:
        cur = conn.execute(
            f"DELETE FROM crawl_queue WHERE status IN ({placeholders})",
            selected,
        )
        return cur.rowcount


def update_queue_item(queue_id, status=None, stats=None, error_note=None, db_path=None):
    """Queue status, counts aur timestamps update karta hai."""
    stats = stats or {}
    now, fields, values = utc_now(), [], []
    if status is not None:
        fields.append("status=?")
        values.append(str(status))
        if status == "Running":
            fields.append("started_at=?")
            values.append(now)
        if status in ("Completed", "Failed"):
            fields.append("finished_at=?")
            values.append(now)
    for col, stat_key in (
        ("articles_found", "articles_found"),
        ("backlinks_found", "backlinks_found"),
        ("unique_domains", "unique_domains"),
        ("emails_found", "emails_found"),
        ("emails_filtered", "emails_filtered"),
    ):
        if stat_key in stats:
            fields.append(f"{col}=?")
            values.append(int(stats.get(stat_key) or 0))
    if error_note is not None:
        fields.append("error_note=?")
        values.append(str(error_note)[:2000])
    if fields:
        values.append(int(queue_id))
        with db_session(db_path) as conn:
            conn.execute(f"UPDATE crawl_queue SET {', '.join(fields)} WHERE id=?", values)


def filter_emails_for_urls(urls, db_path=None, log=None):
    """Verify stored emails for the supplied sites and persist each result."""
    init_crawler_db(db_path)
    roots = sorted({
        get_root_domain(ensure_url(url) or url)
        for url in (urls.splitlines() if isinstance(urls, str) else list(urls or []))
        if get_root_domain(ensure_url(url) or url)
    })
    if not roots:
        return {"emails_found": 0, "emails_filtered": 0}
    placeholders = ",".join("?" for _ in roots)
    with db_session(db_path) as conn:
        rows = conn.execute(
            f"SELECT id, email FROM emails WHERE root_domain IN ({placeholders})",
            roots,
        ).fetchall()
    result_rows = []
    for row in rows:
        email = str(row["email"] or "").strip().lower()
        valid_format = v21_is_valid(email)
        deliverable = valid_format and v21_domain_deliverable(email.rsplit("@", 1)[-1])
        status = "Verified" if deliverable else "Filtered"
        note = "Valid address and mail domain" if deliverable else (
            "Invalid email format" if not valid_format else "Mail domain has no usable DNS record"
        )
        result_rows.append((status, note, int(row["id"])))
    if result_rows:
        with db_session(db_path) as conn:
            conn.executemany(
                "UPDATE emails SET verification_status=?, verification_note=? WHERE id=?",
                result_rows,
            )
    verified = sum(status == "Verified" for status, _, _ in result_rows)
    if log:
        log(f"[Email filter] {verified}/{len(result_rows)} stored emails verified")
    return {"emails_found": len(result_rows), "emails_filtered": verified}


def process_pending_queue(db_path=None, trigger="queue", log=None, config=None):
    """Pending URLs ko serially process karta hai aur har item ka status SQLite mein save karta hai."""
    log = log or (lambda message: print(message, flush=True))
    set_db_path(db_path)
    init_crawler_db(db_path)
    queue_config = merge_crawl_config(config)
    configured_browser = bool(queue_config.get("queue_use_browser", queue_config["use_browser"]))
    with db_session(db_path) as conn:
        pending = [dict(row) for row in conn.execute(
            "SELECT * FROM crawl_queue WHERE status='Pending' ORDER BY id ASC"
        ).fetchall()]
    summary = {"processed": 0, "completed": 0, "failed": 0}
    for item in pending:
        qid = item["id"]
        update_queue_item(qid, status="Running", error_note="", db_path=db_path)
        log(f"[Queue #{qid}] Running {item['job_type']}: {item['url']}")

        def item_log(message):
            log(message)
            if "[Emails]" in str(message) and "retrying this site" in str(message):
                update_queue_item(
                    qid, status="Retrying", error_note=str(message), db_path=db_path,
                )

        try:
            job_type = item["job_type"]
            queue_use_browser = (
                configured_browser if item.get("use_browser") is None
                else bool(item["use_browser"])
            )
            queue_delay = (
                float(queue_config["delay"]) if item.get("request_delay") is None
                else float(item["request_delay"])
            )
            priority_pages = json.loads(
                item.get("priority_pages") or '["Home","About","Contact","FAQ"]'
            )
            if job_type in ("category", "backlinks_only", "combined"):
                cfg = merge_crawl_config({
                    "category_jobs": [{
                        "url": item["url"],
                        "page_from": int(item.get("page_from") or 1),
                        "page_to": int(item.get("page_to") or 3),
                    }],
                    "extra_site_urls": [],
                    # The manual Backlink Finder scans every selected article on every run.
                    "rescan_known_articles": True,
                    "use_browser": queue_use_browser,
                    "delay": queue_delay,
                    "email_delay": queue_delay,
                    "extract_emails": (
                        job_type == "combined"
                        or (job_type == "category" and str(item.get("extract_emails", "Auto")).lower() == "auto")
                    ),
                    "email_max_pages": int(item.get("max_pages") or DEFAULT_EMAIL_MAX_PAGES),
                    "email_priority_pages": priority_pages,
                })
                stats = run_crawl(
                    cfg, trigger=f"{trigger}:{job_type}", db_path=db_path,
                    log=item_log, batch_id=str(item.get("batch_id") or ""),
                )
                if job_type == "combined" and stats.get("run_id"):
                    with db_session(db_path) as conn:
                        roots = [
                            row["root_domain"] for row in conn.execute(
                                "SELECT root_domain FROM domains WHERE last_run_id=? AND filter_status='kept'",
                                (stats["run_id"],),
                            ).fetchall()
                        ]
                    filtered = filter_emails_for_urls(roots, db_path=db_path, log=item_log)
                    stats.update(filtered)
            elif job_type in ("site_emails", "emails_only"):
                # site_emails job ka maqsad hi email extraction hai, is liye scan enabled rahega.
                cfg = merge_crawl_config({
                    "category_jobs": [],
                    "extra_site_urls": [item["url"]],
                    "extract_emails": True,
                    "max_sites_per_run": 1,
                    "use_browser": queue_use_browser,
                    "delay": queue_delay,
                    "email_delay": queue_delay,
                    "email_max_pages": int(item.get("max_pages") or DEFAULT_EMAIL_MAX_PAGES),
                    "email_priority_pages": priority_pages,
                })
                stats = run_crawl(
                    cfg, trigger=f"{trigger}:{job_type}", db_path=db_path,
                    log=item_log, batch_id=str(item.get("batch_id") or ""),
                )
                stats.update(filter_emails_for_urls([item["url"]], db_path=db_path, log=item_log))
            elif job_type == "unique_domains":
                cfg = merge_crawl_config({
                    "category_jobs": [],
                    "extra_site_urls": [item["url"]],
                    "extract_emails": False,
                    "max_sites_per_run": 1,
                    "use_browser": queue_use_browser,
                    "delay": queue_delay,
                })
                stats = run_crawl(
                    cfg, trigger=f"{trigger}:{job_type}", db_path=db_path,
                    log=item_log, batch_id=str(item.get("batch_id") or ""),
                )
            elif job_type == "email_filter":
                stats = filter_emails_for_urls([item["url"]], db_path=db_path, log=log)
            else:
                raise ValueError(f"Unsupported crawl queue job_type: {job_type}")
            final_status = "Failed" if stats.get("status") == "failed" else "Completed"
            note = " | ".join(stats.get("notes", []) or [])
            if (
                final_status == "Completed"
                and job_type in ("category", "backlinks_only", "combined")
                and stats.get("articles_found", 0) > 0
                and stats.get("backlinks_found", 0) == 0
            ):
                note = "Articles found but no backlinks extracted. Review article crawl errors or site access restrictions."
            update_queue_item(qid, status=final_status, stats=stats, error_note=note, db_path=db_path)
            summary["completed" if final_status == "Completed" else "failed"] += 1
            summary["processed"] += 1
            log(f"[Queue #{qid}] {final_status}")
        except Exception as exc:
            update_queue_item(qid, status="Failed", error_note=str(exc), db_path=db_path)
            summary["failed"] += 1
            summary["processed"] += 1
            log(f"[Queue #{qid}] Failed: {exc}")
    log(f"[Queue] Finished: {json.dumps(summary)}")
    return summary


def record_scan_history_db(tool_name, target_summary, primary_count, secondary_count, status="Completed", details=None):
    """Sirf database mein scan history likhta hai (UI wala record_scan_history isi ko call karta hai)."""
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        with sqlite3.connect(HISTORY_DB) as conn:
            conn.execute(
                "INSERT INTO scan_history(timestamp, tool, target, primary_count, secondary_count, status, details) "
                "VALUES(?,?,?,?,?,?,?)",
                (stamp, tool_name, str(target_summary)[:500], int(primary_count), int(secondary_count),
                 status, json.dumps(details or {})),
            )
            conn.commit()
    except Exception:
        pass
    return stamp


# ---------- run lifecycle ----------
def begin_crawl_run(trigger="manual", config=None, db_path=None, batch_id="") -> int:
    """Naya run shuru: pichhle run ke 'new' records ab 'old' ho jaate hain."""
    with db_session(db_path) as c:
        for table in CRAWL_TABLES:
            c.execute(f"UPDATE {table} SET status = 'old' WHERE status = 'new'")
        cur = c.execute(
            "INSERT INTO crawl_runs(started_at, trigger_type, batch_id, status, config_json) VALUES(?,?,?,?,?)",
            (utc_now(), str(trigger), str(batch_id or ""), "running", json.dumps(config or {}, default=str)),
        )
        return cur.lastrowid


def finish_crawl_run(run_id, status, stats=None, notes="", db_path=None):
    stats = stats or {}
    size_mb = round(os.path.getsize(os.path.abspath(db_path or HISTORY_DB)) / 1048576, 3) \
        if os.path.exists(os.path.abspath(db_path or HISTORY_DB)) else 0
    with db_session(db_path) as c:
        c.execute(
            "UPDATE crawl_runs SET finished_at=?, status=?, articles_found=?, articles_new=?, backlinks_found=?, "
            "backlinks_new=?, domains_new=?, unique_domains=?, sites_scanned=?, emails_found=?, emails_new=?, "
            "db_size_mb=?, notes=? "
            "WHERE id=?",
            (utc_now(), status, stats.get("articles_found", 0), stats.get("articles_new", 0),
             stats.get("backlinks_found", 0), stats.get("backlinks_new", 0), stats.get("domains_new", 0),
             stats.get("unique_domains", 0), stats.get("sites_scanned", 0), stats.get("emails_found", 0),
             stats.get("emails_new", 0),
             size_mb, str(notes)[:4000], run_id),
        )


# ---------- writers (upsert: pehli dafa = new, dobara dikha = sirf last_seen update) ----------
def save_articles(run_id, rows, category_url="", db_path=None) -> int:
    now, new = utc_now(), 0
    with db_session(db_path) as c:
        for r in rows:
            url = r.get("Article URL")
            if not url:
                continue
            cur = c.execute(
                "INSERT OR IGNORE INTO articles(article_url, category_url, title, page_no, first_seen, last_seen, "
                "first_run_id, last_run_id, status) VALUES(?,?,?,?,?,?,?,?,?)",
                (url, category_url, r.get("Title", ""), int(r.get("Page") or 0), now, now, run_id, run_id, STATUS_NEW),
            )
            if cur.rowcount > 0:
                new += 1
            else:
                c.execute(
                    "UPDATE articles SET last_seen=?, last_run_id=?, title=CASE WHEN ?<>'' THEN ? ELSE title END "
                    "WHERE article_url=?",
                    (now, run_id, r.get("Title", ""), r.get("Title", ""), url),
                )
    return new


def mark_article_result(article_url, error=None, db_path=None):
    with db_session(db_path) as c:
        c.execute(
            "UPDATE articles SET crawl_status=?, crawl_error=?, last_crawled=? WHERE article_url=?",
            ("error" if error else "ok", str(error or "")[:300], utc_now(), article_url),
        )


def known_crawled_articles(db_path=None) -> set:
    df = _read_df("SELECT article_url FROM articles WHERE crawl_status = 'ok'", db_path=db_path)
    return set(df["article_url"]) if not df.empty else set()


def save_backlinks(run_id, records, db_path=None) -> int:
    now, new = utc_now(), 0
    with db_session(db_path) as c:
        for r in records:
            key = (r.get("Backlink URL", ""), r.get("Anchor Text", ""), r.get("Source Article URL", ""), r.get("Type", ""))
            if not key[0]:
                continue
            cur = c.execute(
                "INSERT OR IGNORE INTO backlinks(backlink_url, anchor_text, source_article_url, link_type, "
                "target_domain, root_domain, article_title, context, first_seen, last_seen, first_run_id, "
                "last_run_id, status) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                key + (r.get("Target Domain", ""), r.get("Root Domain", ""), r.get("Article Title", ""),
                       r.get("Context", ""), now, now, run_id, run_id, STATUS_NEW),
            )
            if cur.rowcount > 0:
                new += 1
            else:
                c.execute(
                    "UPDATE backlinks SET last_seen=?, last_run_id=? WHERE backlink_url=? AND anchor_text=? "
                    "AND source_article_url=? AND link_type=?",
                    (now, run_id) + key,
                )
    return new


def save_domains(run_id, rows, db_path=None) -> int:
    """rows: dict(root_domain, representative_url, matched_urls_count, filter_status, filter_reason)."""
    now, new = utc_now(), 0
    with db_session(db_path) as c:
        for r in rows:
            rd = r.get("root_domain")
            if not rd:
                continue
            cur = c.execute(
                "INSERT OR IGNORE INTO domains(root_domain, representative_url, matched_urls_count, filter_status, "
                "filter_reason, first_seen, last_seen, first_run_id, last_run_id, status) VALUES(?,?,?,?,?,?,?,?,?,?)",
                (rd, r.get("representative_url", ""), int(r.get("matched_urls_count", 0)),
                 r.get("filter_status", "kept"), r.get("filter_reason", ""), now, now, run_id, run_id, STATUS_NEW),
            )
            if cur.rowcount > 0:
                new += 1
            else:
                c.execute(
                    "UPDATE domains SET last_seen=?, last_run_id=?, matched_urls_count=matched_urls_count+?, "
                    "filter_status=?, filter_reason=? WHERE root_domain=?",
                    (now, run_id, int(r.get("matched_urls_count", 0)), r.get("filter_status", "kept"),
                     r.get("filter_reason", ""), rd),
                )
    return new


def save_site_scan(run_id, website, record, scan, db_path=None):
    """Ek site ka poora scan (v21_build_record + v21_scan_site) save karo. Returns (emails_in_scan, new_emails)."""
    now = utc_now()
    site_root = record.get("Root Domain") or scan.get("root_domain") or get_root_domain(website)
    if not site_root:
        return 0, 0
    emails_total, emails_new = 0, 0
    with db_session(db_path) as c:
        exists = c.execute("SELECT 1 FROM site_scans WHERE root_domain=?", (site_root,)).fetchone()
        payload = json.dumps(record, ensure_ascii=False, default=str)
        if exists:
            c.execute(
                "UPDATE site_scans SET website=?, site_status=?, site_type=?, quality=?, email_count=?, "
                "record_json=?, last_seen=?, last_run_id=? WHERE root_domain=?",
                (website, record.get("Site Status", ""), record.get("Site Type", ""), record.get("Quality", ""),
                 int(record.get("Email Count", 0)), payload, now, run_id, site_root),
            )
        else:
            c.execute(
                "INSERT INTO site_scans(root_domain, website, site_status, site_type, quality, email_count, "
                "record_json, first_seen, last_seen, first_run_id, last_run_id, status) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                (site_root, website, record.get("Site Status", ""), record.get("Site Type", ""),
                 record.get("Quality", ""), int(record.get("Email Count", 0)), payload, now, now, run_id, run_id,
                 STATUS_NEW),
            )
        # Email-level rows — wohi helper functions jo v21_build_record use karta hai.
        for em, meta in (scan.get("emails") or {}).items():
            try:
                if not v21_domain_deliverable(em.split("@", 1)[1]):
                    continue
                cat, group = v21_classify(em, site_root)
                conf = v21_confidence(meta["method"])
            except Exception:
                continue
            emails_total += 1
            cur = c.execute(
                "INSERT OR IGNORE INTO emails(root_domain, website, email, email_group, email_type, confidence, "
                "method, found_on, first_seen, last_seen, first_run_id, last_run_id, status) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (site_root, website, em, group, cat, conf, meta.get("method", ""), meta.get("page", ""),
                 now, now, run_id, run_id, STATUS_NEW),
            )
            if cur.rowcount > 0:
                emails_new += 1
            else:
                c.execute(
                    "UPDATE emails SET last_seen=?, last_run_id=?, website=? WHERE root_domain=? AND email=?",
                    (now, run_id, website, site_root, em),
                )
    return emails_total, emails_new


def recently_scanned_domains(max_age_days, db_path=None) -> set:
    if not max_age_days or max_age_days <= 0:
        return set()
    cutoff = (datetime.now(timezone.utc) - pd.Timedelta(days=float(max_age_days))).strftime("%Y-%m-%d %H:%M:%S")
    df = _read_df("SELECT root_domain FROM site_scans WHERE last_seen >= ?", (cutoff,), db_path)
    return set(df["root_domain"]) if not df.empty else set()


# ---------- readers (UI aur reports ke liye) ----------
def _read_df(sql, params=(), db_path=None) -> pd.DataFrame:
    path = os.path.abspath(db_path or HISTORY_DB)
    if not os.path.exists(path):
        return pd.DataFrame()
    try:
        with closing(db_connect(path)) as conn:
            return pd.read_sql_query(sql, conn, params=params)
    except Exception:
        return pd.DataFrame()


def _where_status(status):
    return ("WHERE status = ?", (status,)) if status in (STATUS_NEW, STATUS_OLD) else ("", ())


def load_runs_df(limit=200, db_path=None) -> pd.DataFrame:
    return _read_df(
        "SELECT id AS \"Run ID\", started_at AS \"Started (UTC)\", finished_at AS \"Finished (UTC)\", "
        "trigger_type AS \"Trigger\", batch_id AS \"Workflow Batch\", status AS \"Status\", "
        "articles_found AS \"Articles Found\", "
        "articles_new AS \"Articles New\", backlinks_found AS \"Backlinks Found\", backlinks_new AS \"Backlinks New\", "
        "domains_new AS \"Domains New\", unique_domains AS \"Unique Domains\", "
        "sites_scanned AS \"Sites Scanned\", emails_found AS \"Emails Found\", "
        "emails_new AS \"Emails New\", db_size_mb AS \"DB Size (MB)\", notes AS \"Notes\" "
        "FROM crawl_runs ORDER BY id DESC LIMIT ?", (int(limit),), db_path)


def load_articles_df(status=None, db_path=None) -> pd.DataFrame:
    w, p = _where_status(status)
    return _read_df(
        "SELECT article_url AS \"Article URL\", title AS \"Title\", category_url AS \"Category URL\", "
        "page_no AS \"Page\", crawl_status AS \"Crawl Status\", crawl_error AS \"Crawl Error\", "
        "status AS \"Record Status\", first_seen AS \"First Seen\", last_seen AS \"Last Seen\" "
        f"FROM articles {w} ORDER BY first_seen DESC", p, db_path)


def load_backlinks_df(status=None, db_path=None) -> pd.DataFrame:
    """Columns wahi jo Backlink Finder ke BACKLINK_COLUMNS hain + Record Status / First Seen / Last Seen."""
    w, p = _where_status(status)
    return _read_df(
        "SELECT backlink_url AS \"Backlink URL\", anchor_text AS \"Anchor Text\", "
        "source_article_url AS \"Source Article URL\", link_type AS \"Type\", target_domain AS \"Target Domain\", "
        "root_domain AS \"Root Domain\", article_title AS \"Article Title\", context AS \"Context\", "
        "status AS \"Record Status\", first_seen AS \"First Seen\", last_seen AS \"Last Seen\" "
        f"FROM backlinks {w} ORDER BY first_seen DESC, id DESC", p, db_path)


def load_domains_df(status=None, db_path=None) -> pd.DataFrame:
    w, p = _where_status(status)
    return _read_df(
        "SELECT root_domain AS \"Root Domain\", representative_url AS \"Representative URL\", "
        "matched_urls_count AS \"Matched URLs Count\", filter_status AS \"Filter Status\", "
        "filter_reason AS \"Filter Reason\", status AS \"Record Status\", first_seen AS \"First Seen\", "
        f"last_seen AS \"Last Seen\" FROM domains {w} ORDER BY first_seen DESC", p, db_path)


def load_emails_df(status=None, db_path=None) -> pd.DataFrame:
    w, p = _where_status(status)
    return _read_df(
        "SELECT email AS \"Email\", root_domain AS \"Root Domain\", website AS \"Website\", "
        "email_group AS \"Group\", email_type AS \"Type\", confidence AS \"Confidence\", method AS \"Method\", "
        "found_on AS \"Found On\", status AS \"Record Status\", first_seen AS \"First Seen\", "
        f"last_seen AS \"Last Seen\" FROM emails {w} ORDER BY first_seen DESC, id DESC", p, db_path)


def load_site_records_df(status=None, db_path=None) -> pd.DataFrame:
    """Email Extraction page ke email_df jaisi hi shape (v21_build_record ke columns) + DB status columns."""
    w, p = _where_status(status)
    raw = _read_df(f"SELECT record_json, status, first_seen, last_seen FROM site_scans {w} ORDER BY first_seen DESC", p, db_path)
    if raw.empty:
        return pd.DataFrame()
    rows = []
    for _, r in raw.iterrows():
        try:
            rec = json.loads(r["record_json"])
        except Exception:
            continue
        rec["Record Status"] = r["status"]
        rec["First Seen"] = r["first_seen"]
        rec["Last Scanned"] = r["last_seen"]
        rows.append(rec)
    return pd.DataFrame(rows)


def db_counts(db_path=None) -> dict:
    out = {t: {"total": 0, "new": 0, "old": 0} for t in CRAWL_TABLES}
    out["runs"] = 0
    out["last_run"] = {}
    path = os.path.abspath(db_path or HISTORY_DB)
    if not os.path.exists(path):
        return out
    try:
        with closing(db_connect(path)) as conn:
            for t in CRAWL_TABLES:
                row = conn.execute(
                    f"SELECT COUNT(*), COALESCE(SUM(status='new'),0), COALESCE(SUM(status='old'),0) FROM {t}"
                ).fetchone()
                out[t] = {"total": int(row[0]), "new": int(row[1]), "old": int(row[2])}
            out["runs"] = int(conn.execute("SELECT COUNT(*) FROM crawl_runs").fetchone()[0])
            last = conn.execute("SELECT * FROM crawl_runs ORDER BY id DESC LIMIT 1").fetchone()
            out["last_run"] = dict(last) if last else {}
    except Exception:
        pass
    return out


def safe_storage_threshold(value=None, fallback=80.0) -> float:
    """Empty ya invalid threshold ko safe default 80 MB par normalize karta hai."""
    try:
        parsed = float(str(value).strip())
        if parsed > 0:
            return parsed
    except (TypeError, ValueError):
        pass
    return float(fallback)


def storage_report(db_path=None, threshold_mb=80.0) -> dict:
    """Database ka size aur kya threshold cross hua (doosri repo par switch ka faisla)."""
    path = os.path.abspath(db_path or HISTORY_DB)
    size_mb = round(os.path.getsize(path) / 1048576, 3) if os.path.exists(path) else 0.0
    threshold_mb = safe_storage_threshold(threshold_mb)
    return {
        "db_path": path,
        "size_mb": size_mb,
        "threshold_mb": threshold_mb,
        "percent_used": round(100 * size_mb / threshold_mb, 1) if threshold_mb else 0.0,
        "over_threshold": bool(threshold_mb and size_mb >= threshold_mb),
    }


# =========================================================
# 24. HEADLESS CRAWL RUNNER (GitHub Actions / cron) — UI ke bina
# =========================================================
# Wahi purane functions use hote hain: detect_total_pages, collect_articles, extract_backlinks,
# group_urls_by_root_domain, domain_filter_check, v21_scan_site, v21_build_record.
# =========================================================
DEFAULT_CRAWL_CONFIG = {
    # [{"name": "Tech", "url": "https://site.com/category/tech/", "page_from": 1, "page_to": 3}, ...]
    "category_jobs": [],
    "extra_site_urls": [],            # seedha email-scan ke liye websites (optional)
    "max_pages_per_category": 3,      # page_to na diya ho to pehle itne pages (naya content upar hota hai)
    "article_limit": 300,
    "delay": DEFAULT_DELAY,
    "use_browser": False,             # Playwright fallback
    "queue_use_browser": False,       # Queue-only JS fallback; manual/scheduled settings stay independent
    "backlink_workers": 6,
    "rescan_known_articles": False,   # False = jo articles pehle crawl ho chuke unhein skip karo
    "extract_emails": True,
    "email_delay": DEFAULT_DELAY,
    "email_max_pages": DEFAULT_EMAIL_MAX_PAGES,
    "email_priority_pages": ["Home", "About", "Contact", "FAQ"],
    "email_keep_tlds": [".com", ".org", ".net", ".edu"],
    "email_skip_patterns": ["no-reply", "abuse", "privacy", "spamtrap"],
    "email_workers": 3,
    "email_deep_scan": True,
    "rescan_sites_after_days": 30,    # 0 = har run mein dobara scan
    "max_sites_per_run": 300,
    "max_runtime_minutes": 300,
    "domain_filter": {
        "include": [], "exclude": [], "tlds": [], "tld_mode": "off",   # off | only | exclude
        "junk_groups": "all",         # "all" ya group names ki list
        "use_saved_blacklist": True, "blacklist": [], "protect_com_pk": True,
    },
}


def merge_crawl_config(user_cfg=None) -> dict:
    cfg = json.loads(json.dumps(DEFAULT_CRAWL_CONFIG))
    user_cfg = user_cfg or {}
    for key, value in user_cfg.items():
        if key == "domain_filter" and isinstance(value, dict):
            cfg["domain_filter"].update(value)
        else:
            cfg[key] = value
    return cfg


def load_crawl_config(path) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return merge_crawl_config(json.load(f))


def build_domain_filter_cfg(spec=None) -> dict:
    """JSON spec -> wahi cfg dict jo render_domain_filter_panel banata hai (domain_filter_check isi ko lega)."""
    spec = spec or {}
    include = parse_domain_list(" ".join(spec.get("include", [])))
    exclude = parse_domain_list(" ".join(spec.get("exclude", [])))
    tlds = parse_tld_list(spec.get("tlds", []))
    tld_mode = spec.get("tld_mode", "off")
    if tld_mode not in ("off", "only", "exclude"):
        tld_mode = "off"
    junk = spec.get("junk_groups", "all")
    junk = list(JUNK_DOMAIN_GROUPS) if junk == "all" else [g for g in junk if g in JUNK_DOMAIN_GROUPS]
    blacklist = set(parse_domain_list(" ".join(spec.get("blacklist", []))))
    if spec.get("use_saved_blacklist", True):
        blacklist |= set(load_domain_blacklist())
    protect = {"com", "pk"} if spec.get("protect_com_pk", True) else set()
    return {
        "include": include, "exclude": exclude, "tlds": tlds, "tld_mode": tld_mode,
        "junk": junk, "blacklist": blacklist, "protect_tlds": protect,
        "active": bool(blacklist or include or exclude or junk or (tlds and tld_mode != "off")),
    }


def _email_scan_error_is_retryable(scan) -> bool:
    errors = scan.get("errors", []) if isinstance(scan, dict) else []
    if not errors:
        return False
    retryable = re.compile(
        r"\bHTTP\s+(?:403|429|5\d\d)\b|challenge|forbidden|rate.?limit|"
        r"timed?\s*out|timeout|connection|temporar|name resolution|dns",
        re.I,
    )
    return any(retryable.search(str(error)) for error in errors)


def _filter_email_scan_results(scan, keep_tlds=None, skip_patterns=None):
    emails = scan.get("emails", {})
    allowed_tlds = {
        str(value).strip().lower().lstrip(".")
        for value in (keep_tlds or [])
        if str(value).strip()
    }
    excluded_patterns = [
        str(value).strip().lower()
        for value in (skip_patterns or [])
        if str(value).strip()
    ]
    scan["emails"] = {
        email: metadata
        for email, metadata in emails.items()
        if (
            (not allowed_tlds or email.rsplit(".", 1)[-1].lower() in allowed_tlds)
            and not any(pattern in email.lower() for pattern in excluded_patterns)
        )
    }
    return scan


def scan_email_site_with_retry(
    website,
    delay=1.0,
    use_browser=False,
    max_pages=25,
    use_contact_pages=True,
    proxy_url="",
    log=None,
    progress_cb=None,
    cancel_event=None,
    priority_pages=None,
    keep_tlds=None,
    skip_patterns=None,
):
    """Retry one blocked or transiently failed site once after a 5–10s pause."""
    log = log or (lambda message: None)
    scan_args = {
        "delay": delay,
        "use_browser": use_browser,
        "max_pages": max_pages,
        "use_contact_pages": use_contact_pages,
        "proxy_url": proxy_url,
        "progress_cb": progress_cb,
        "cancel_event": cancel_event,
        "priority_pages": priority_pages,
    }
    scan = v22_scan_site(
        website, **scan_args,
    )
    if _email_scan_error_is_retryable(scan):
        wait_seconds = random.uniform(5, 10)
        log(f"[Emails] blocked/transient failure for {website}; retrying this site in {wait_seconds:.1f}s")
        time.sleep(wait_seconds)
        scan = v22_scan_site(website, **scan_args)
    return _filter_email_scan_results(scan, keep_tlds, skip_patterns)


def run_crawl(config=None, trigger="manual", db_path=None, log=None, batch_id="") -> dict:
    """Poora pipeline: categories -> articles -> backlinks -> unique domains (+filter) -> email scan -> DB."""
    log = log or (lambda msg: print(msg, flush=True))
    cfg = merge_crawl_config(config)
    if db_path:
        set_db_path(db_path)
    init_crawler_db()
    started = time.time()
    max_secs = float(cfg["max_runtime_minutes"]) * 60.0
    time_left = lambda: max_secs - (time.time() - started)
    delay, use_browser = float(cfg["delay"]), bool(cfg["use_browser"])
    proxy_url = os.environ.get("CRAWLER_PROXY_URL", "").strip()

    run_id = begin_crawl_run(trigger, cfg, batch_id=batch_id)
    stats = {"run_id": run_id, "articles_found": 0, "articles_new": 0, "backlinks_found": 0, "backlinks_new": 0,
             "domains_new": 0, "unique_domains": 0, "sites_scanned": 0, "emails_found": 0, "emails_new": 0}
    notes, status = [], "completed"
    log(f"=== Crawl run #{run_id} started (trigger={trigger}) ===")

    try:
        # ---- A. Categories -> article list ----
        to_crawl, seen_articles = [], set()
        category_jobs_failed = 0
        known = known_crawled_articles() if not cfg["rescan_known_articles"] else set()
        for job in cfg["category_jobs"]:
            if time_left() <= 0:
                status = "partial"; notes.append("Time limit reached before all categories were read"); break
            url = ensure_url(job.get("url") if isinstance(job, dict) else job)
            if not url:
                category_jobs_failed += 1
                notes.append(f"Invalid category URL: {job}"); continue
            log(f"[Category] {url}")
            info, err = detect_total_pages(url, delay, use_browser, hard_cap=1000, chain_cap=1000, progress_cb=log)
            if not info:
                category_jobs_failed += 1
                notes.append(f"{url}: {err}"); log(f"  failed: {err}"); continue
            p_from = max(1, int(job.get("page_from", 1))) if isinstance(job, dict) else 1
            p_to = job.get("page_to") if isinstance(job, dict) else None
            p_to = min(info["total"], int(p_to)) if p_to else min(info["total"], int(cfg["max_pages_per_category"]))
            if p_to < p_from:
                notes.append(f"{url}: nothing to scan (pages {p_from}-{p_to})"); continue
            rows, errors, scanned = collect_articles(info, p_from, p_to, int(cfg["article_limit"]), delay, use_browser, None)
            notes.extend(errors[:3])
            stats["articles_found"] += len(rows)
            stats["articles_new"] += save_articles(run_id, rows, info["first_url"])
            for r in rows:
                if r["Article URL"] in seen_articles or r["Article URL"] in known:
                    continue
                seen_articles.add(r["Article URL"])
                to_crawl.append(r["Article URL"])
            log(f"  pages {p_from}-{p_to}: {len(rows)} articles ({scanned} page(s) read)")
        if cfg["category_jobs"] and category_jobs_failed == len(cfg["category_jobs"]):
            status = "failed"
        record_scan_history_db("Backlink Finder", f"auto: {len(cfg['category_jobs'])} categories",
                               stats["articles_found"], 0,
                               status="Failed" if status == "failed" else "Completed",
                               details={"run_id": run_id, "trigger": trigger, "stage": "articles"})

        # ---- B. Articles -> backlinks ----
        run_backlinks = []
        if to_crawl:
            log(f"[Backlinks] extracting from {len(to_crawl)} article(s)")
            workers = 1 if use_browser else max(1, int(cfg["backlink_workers"]))
            pool = ThreadPoolExecutor(max_workers=workers)
            futures = {pool.submit(extract_backlinks, a, delay, use_browser): a for a in to_crawl}
            try:
                for i, fut in enumerate(as_completed(futures), start=1):
                    article = futures[fut]
                    try:
                        links, error = fut.result()
                    except Exception as exc:
                        links, error = [], str(exc)[:200]
                    mark_article_result(article, error)
                    if links:
                        run_backlinks.extend(links)
                        stats["backlinks_new"] += save_backlinks(run_id, links)
                    if i % 10 == 0 or i == len(futures):
                        log(f"  {i}/{len(futures)} articles • {len(run_backlinks)} backlinks")
                    if time_left() <= 0:
                        status = "partial"; notes.append("Time limit reached during backlink extraction")
                        for f in futures:
                            f.cancel()
                        break
            finally:
                pool.shutdown(wait=True, cancel_futures=True)
            stats["backlinks_found"] = len(run_backlinks)
            record_scan_history_db("Backlink Finder", f"auto: {len(to_crawl)} articles", len(to_crawl),
                                   len(run_backlinks), details={"run_id": run_id, "trigger": trigger})

        # ---- C. Unique domains + filter ----
        dfcfg = build_domain_filter_cfg(cfg["domain_filter"])
        url_items = list(run_backlinks) + [u for u in parse_raw_url_list(cfg["extra_site_urls"])]
        site_targets, backlink_map = [], {}
        if url_items:
            unique_df, _dup, _all, summary = group_urls_by_root_domain(url_items)
            stats["unique_domains"] = int(summary.get("unique_domains", len(unique_df)))
            domain_rows = []
            bl_df = pd.DataFrame(run_backlinks) if run_backlinks else pd.DataFrame()
            for _, row in unique_df.iterrows():
                rd, rep = row["Root Domain"], row["Representative URL"]
                ok, why = domain_filter_check(rep, dfcfg)
                domain_rows.append({"root_domain": rd, "representative_url": rep,
                                    "matched_urls_count": int(row["Matched URLs Count"]),
                                    "filter_status": "kept" if ok else "removed",
                                    "filter_reason": "Passed all rules" if ok else why})
                if ok:
                    site_targets.append((rd, rep))
                    if not bl_df.empty:
                        grp = bl_df[bl_df["Root Domain"] == rd]
                        if not grp.empty:
                            backlink_map[rep] = {
                                "Backlink URL(s)": " | ".join(grp["Backlink URL"].unique()[:20]),
                                "Backlink Count": len(grp),
                                "Source Article URL": " | ".join(grp["Source Article URL"].unique()[:5]),
                            }
            stats["domains_new"] = save_domains(run_id, domain_rows)
            log(f"[Domains] {summary['unique_domains']} unique • {len(site_targets)} kept after filter • {stats['domains_new']} new")

        # ---- D. Email extraction ----
        if cfg["extract_emails"] and site_targets and status != "partial":
            skip = recently_scanned_domains(cfg["rescan_sites_after_days"])
            sites = [rep for rd, rep in site_targets if rd not in skip][: int(cfg["max_sites_per_run"])]
            log(f"[Emails] scanning {len(sites)} site(s) ({len(site_targets) - len(sites)} skipped: recent/limit)")
            email_delay = max(float(cfg["email_delay"]), 0.15)
            n_workers = 1 if use_browser else max(1, int(cfg["email_workers"]))

            def _job(site):
                scan = scan_email_site_with_retry(
                    site, delay=email_delay, use_browser=use_browser,
                    max_pages=int(cfg["email_max_pages"]),
                    use_contact_pages=bool(cfg["email_deep_scan"]),
                    proxy_url=proxy_url, log=log,
                    priority_pages=cfg["email_priority_pages"],
                    keep_tlds=cfg["email_keep_tlds"],
                    skip_patterns=cfg["email_skip_patterns"],
                )
                return site, scan, v21_build_record(site, scan, backlink_map.get(site))

            chunk = max(1, n_workers * 3)
            for start in range(0, len(sites), chunk):
                if time_left() <= 0:
                    status = "partial"; notes.append("Time limit reached during email scan"); break
                with ThreadPoolExecutor(max_workers=n_workers) as ex:
                    futs = {ex.submit(_job, s): s for s in sites[start:start + chunk]}
                    for fut in as_completed(futs):
                        site = futs[fut]
                        try:
                            site, scan, rec = fut.result()
                        except Exception as exc:
                            scan = {"emails": {}, "errors": [str(exc)[:150]], "pages": [], "page_log": [],
                                    "socials": set(), "phones": set(), "title": "", "is_live": False, "kinds": set()}
                            rec = v21_build_record(site, scan, backlink_map.get(site))
                        total, new = save_site_scan(run_id, site, rec, scan)
                        stats["sites_scanned"] += 1
                        stats["emails_found"] += total
                        stats["emails_new"] += new
                log(f"  {min(start + chunk, len(sites))}/{len(sites)} sites • {stats['emails_found']} emails ({stats['emails_new']} new)")
            record_scan_history_db("Email Extraction", f"auto: {stats['sites_scanned']} websites",
                                   stats["emails_found"], stats["sites_scanned"],
                                   details={"run_id": run_id, "trigger": trigger})
    except Exception as exc:  # run fail hone par bhi jo data save ho chuka hai wo mehfooz rahe
        status = "failed"
        notes.append("".join(traceback.format_exception_only(type(exc), exc)).strip()[:500])
        log(f"!! run failed: {exc}")
    finally:
        finish_crawl_run(run_id, status, stats, " | ".join(n for n in notes if n))
    stats.update({"status": status, "seconds": round(time.time() - started, 1), "notes": notes})
    log(f"=== Run #{run_id} {status} in {stats['seconds']}s: {json.dumps({k: v for k, v in stats.items() if k != 'notes'})} ===")
    return stats


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="SEO Smart Crawler — headless runner (no Streamlit needed)")
    ap.add_argument("--config", default="crawl_config.json", help="JSON config (default: crawl_config.json)")
    ap.add_argument("--db", default=os.environ.get("CRAWLER_DB_PATH"), help="SQLite database path")
    ap.add_argument("--trigger", default="manual", help="schedule | workflow_dispatch | manual")
    ap.add_argument("--max-runtime", type=float, help="Override max_runtime_minutes")
    ap.add_argument("--run-queue", action="store_true", help="SQLite crawl_queue ke Pending URLs serially process karo")
    args = ap.parse_args(argv)
    set_db_path(args.db)

    if args.run_queue:
        queue_cfg = load_crawl_config(args.config) if os.path.exists(args.config) else merge_crawl_config({})
        queue_summary = process_pending_queue(db_path=args.db, trigger=args.trigger, config=queue_cfg)
        print(json.dumps(queue_summary, indent=2))
        return 1 if queue_summary.get("failed", 0) else 0

    cfg = load_crawl_config(args.config) if os.path.exists(args.config) else merge_crawl_config({})
    if not os.path.exists(args.config):
        print(f"Config file '{args.config}' nahi mili — default config use ho raha hai (koi category job nahi).")
    if args.max_runtime:
        cfg["max_runtime_minutes"] = args.max_runtime
    stats = run_crawl(cfg, trigger=args.trigger)
    return 1 if stats["status"] == "failed" else 0


if __name__ == "__main__":
    raise SystemExit(main())
