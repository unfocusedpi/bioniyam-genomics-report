"""
BioNiyam — Genomics & Biotech Intelligence Report Generator
Dynamically fetches news for a user-specified date range via DuckDuckGo Search.
Outputs a styled PDF: report_YYYYMMDD_YYYYMMDD_Biotech_news.pdf

Usage:
    py -3 generate_report_pdf.py
    → Prompts for start date and end date, fetches live news, builds PDF.
"""

import os
import sys
import time
import textwrap
from datetime import datetime, timedelta

# Force UTF-8 output on Windows so box-drawing chars print cleanly
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
try:
    from ddgs import DDGS          # new package name (ddgs)
except ImportError:
    from duckduckgo_search import DDGS  # fallback to old name
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_JUSTIFY
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, PageBreak, KeepTogether
)

# ─────────────────────────────────────────────────────────────────────────────
# BRAND PALETTE — BioNiyam
# ─────────────────────────────────────────────────────────────────────────────
DARK_NAVY   = colors.HexColor("#0D1B2A")
BRAND_GREEN = colors.HexColor("#00A878")   # BioNiyam brand accent
ACCENT_BLUE = colors.HexColor("#1A73E8")
TEAL        = colors.HexColor("#00897B")
LIGHT_GRAY  = colors.HexColor("#F5F7FA")
MID_GRAY    = colors.HexColor("#CBD5E0")
TEXT_DARK   = colors.HexColor("#1A202C")
TEXT_MID    = colors.HexColor("#4A5568")
WARN_AMBER  = colors.HexColor("#F6AD55")
WHITE       = colors.white
FUNDING_BG  = colors.HexColor("#F0FFF4")
FUNDING_BDR = colors.HexColor("#276749")


# ─────────────────────────────────────────────────────────────────────────────
# DATE INPUT
# ─────────────────────────────────────────────────────────────────────────────
def prompt_dates():
    print("\n" + "═"*55)
    print("   BioNiyam — Genomics & Biotech Report Generator")
    print("═"*55)

    def parse_date(label):
        while True:
            raw = input(f"  Enter {label} date (YYYY-MM-DD): ").strip()
            try:
                return datetime.strptime(raw, "%Y-%m-%d")
            except ValueError:
                print(f"  ✗  Invalid format. Use YYYY-MM-DD (e.g. 2026-01-19)")

    start = parse_date("START")
    end   = parse_date("END  ")
    if end < start:
        print("  ✗  End date cannot be before start date. Swapping.")
        start, end = end, start
    print(f"\n  Reporting period: {start.strftime('%b %d, %Y')} → {end.strftime('%b %d, %Y')}")
    print("  Fetching live news…\n")
    return start, end


# ─────────────────────────────────────────────────────────────────────────────
# WEB SEARCH  (DuckDuckGo — no API key needed)
# ─────────────────────────────────────────────────────────────────────────────

# Domains known to return non-English or irrelevant content
_BLOCKED_DOMAINS = {
    "zhihu.com", "baidu.com", "weibo.com", "qq.com", "163.com",
    "sina.com.cn", "sohu.com", "csdn.net", "bilibili.com",
    "naver.com", "daum.net", "yahoo.co.jp",
}

def _is_english(text: str) -> bool:
    """Rough check — reject if more than 10% of chars are non-ASCII."""
    if not text:
        return True
    non_ascii = sum(1 for c in text if ord(c) > 127)
    return (non_ascii / len(text)) < 0.10

def _clean(text: str) -> str:
    """Strip non-ASCII characters that ReportLab's built-in fonts can't render."""
    return "".join(c if ord(c) < 128 else " " for c in text).strip()

def _blocked(url: str) -> bool:
    """Return True if the URL belongs to a blocked domain."""
    for domain in _BLOCKED_DOMAINS:
        if domain in url:
            return True
    return False

def ddg_search(query: str, max_results: int = 8, timelimit: str = "m") -> list[dict]:
    """
    Returns a list of dicts: {title, url, body} — English results only.
    timelimit: 'd'=day, 'w'=week, 'm'=month, 'y'=year
    """
    results = []
    try:
        with DDGS() as ddgs:
            for r in ddgs.text(
                query,
                max_results=max_results,
                timelimit=timelimit,
                region="us-en",        # English / US results
            ):
                url   = r.get("href", "")
                title = r.get("title", "")
                body  = r.get("body", "")

                # Skip blocked domains and non-English content
                if _blocked(url):
                    continue
                if not _is_english(title) or not _is_english(body):
                    continue

                results.append({
                    "title": _clean(title),
                    "url":   url,
                    "body":  _clean(body),
                })
    except Exception as e:
        print(f"  ! Search error for '{query[:40]}': {e}")
    time.sleep(0.8)   # polite delay between requests
    return results


def pick(results: list[dict], n: int = 3) -> list[dict]:
    """Return top-n non-empty results."""
    return [r for r in results if r.get("title") and r.get("url")][:n]


def timelimit_for_range(start: datetime, end: datetime) -> str:
    days = (end - start).days
    if days <= 1:  return "d"
    if days <= 7:  return "w"
    if days <= 31: return "m"
    return "y"


def fetch_all_sections(start: datetime, end: datetime) -> dict:
    """Run all search queries and return structured data for the report."""
    tl   = timelimit_for_range(start, end)
    sstr = start.strftime("%B %Y")
    estr = end.strftime("%B %Y")
    period = f"{sstr}" if sstr == estr else f"{sstr}–{estr}"

    print("  [1/8] CRISPR & Gene Editing…")
    crispr = pick(ddg_search(f"CRISPR gene editing breakthrough research {period}", 8, tl), 4)

    print("  [2/8] Gene Therapy…")
    therapy = pick(ddg_search(f"gene therapy clinical milestone FDA approval {period}", 8, tl), 4)

    print("  [3/8] AI × Genomics…")
    ai_genomics = pick(ddg_search(f"AI artificial intelligence genomics sequencing breakthrough {period}", 8, tl), 4)

    print("  [4/8] Liquid Biopsy & Cancer…")
    liquid = pick(ddg_search(f"liquid biopsy cancer genomics ctDNA detection {period}", 8, tl), 4)

    print("  [5/8] Rare Disease & Sequencing…")
    rare = pick(ddg_search(f"rare disease genomics sequencing nanopore diagnosis {period}", 8, tl), 3)

    print("  [6/8] Precision Oncology & FDA…")
    fda = pick(ddg_search(f"FDA precision oncology genomics approval biomarker {period}", 8, tl), 4)

    print("  [7/8] Population & Comparative Genomics…")
    pop = pick(ddg_search(f"pangenome population genomics diversity sequencing {period}", 8, tl), 3)

    print("  [8/8] Startup Funding (genomics / biotech)…")
    funding = pick(ddg_search(
        f"genomics biotech startup raised funding million Series seed {period}", 10, tl
    ), 6)
    # extra pass for more funding leads
    funding += pick(ddg_search(
        f"gene editing CRISPR precision medicine startup venture capital investment {period}", 8, tl
    ), 4)
    # deduplicate by URL
    seen_urls = set()
    unique_funding = []
    for f in funding:
        if f["url"] not in seen_urls:
            seen_urls.add(f["url"])
            unique_funding.append(f)
    funding = unique_funding[:8]

    print(f"\n  Done. Building PDF…")
    return {
        "crispr":       crispr,
        "therapy":      therapy,
        "ai_genomics":  ai_genomics,
        "liquid":       liquid,
        "rare":         rare,
        "fda":          fda,
        "pop":          pop,
        "funding":      funding,
    }


# ─────────────────────────────────────────────────────────────────────────────
# STYLES
# ─────────────────────────────────────────────────────────────────────────────
def build_styles() -> dict:
    S = lambda name, **kw: ParagraphStyle(name, **kw)
    return {
        "cover_title": S("cover_title", fontName="Helvetica-Bold",   fontSize=30, leading=38, textColor=WHITE,       alignment=TA_CENTER),
        "cover_sub":   S("cover_sub",   fontName="Helvetica",        fontSize=13, leading=20, textColor=colors.HexColor("#A0AEC0"), alignment=TA_CENTER),
        "cover_date":  S("cover_date",  fontName="Helvetica-Bold",   fontSize=11, leading=16, textColor=WARN_AMBER,   alignment=TA_CENTER),
        "cover_brand": S("cover_brand", fontName="Helvetica-Bold",   fontSize=10, leading=14, textColor=BRAND_GREEN,  alignment=TA_CENTER),
        "sec_num":     S("sec_num",     fontName="Helvetica-Bold",   fontSize=9,  leading=12, textColor=BRAND_GREEN,  spaceAfter=2),
        "sec_title":   S("sec_title",   fontName="Helvetica-Bold",   fontSize=16, leading=22, textColor=DARK_NAVY,    spaceAfter=6),
        "subsec":      S("subsec",      fontName="Helvetica-Bold",   fontSize=12, leading=17, textColor=TEAL,         spaceBefore=10, spaceAfter=4),
        "body":        S("body",        fontName="Helvetica",        fontSize=10, leading=16, textColor=TEXT_DARK,    alignment=TA_JUSTIFY, spaceAfter=6),
        "body_mid":    S("body_mid",    fontName="Helvetica",        fontSize=9,  leading=14, textColor=TEXT_MID,     spaceAfter=4),
        "bullet":      S("bullet",      fontName="Helvetica",        fontSize=10, leading=15, textColor=TEXT_DARK,    leftIndent=14, spaceAfter=3),
        "source_link": S("source_link", fontName="Helvetica",        fontSize=8,  leading=12, textColor=ACCENT_BLUE,  spaceAfter=3),
        "footer":      S("footer",      fontName="Helvetica",        fontSize=8,  leading=11, textColor=TEXT_MID,     alignment=TA_CENTER),
        "callout":     S("callout",     fontName="Helvetica",        fontSize=10.5, leading=17, textColor=TEXT_DARK,  alignment=TA_JUSTIFY, leftIndent=10, rightIndent=10),
        "toc_title":   S("toc_title",   fontName="Helvetica-Bold",   fontSize=13, leading=20, textColor=DARK_NAVY,    spaceAfter=8),
        "toc_item":    S("toc_item",    fontName="Helvetica",        fontSize=10, leading=18, textColor=TEXT_DARK,    leftIndent=8),
        "funding_co":  S("funding_co",  fontName="Helvetica-Bold",   fontSize=11, leading=15, textColor=FUNDING_BDR,  spaceAfter=3),
        "no_result":   S("no_result",   fontName="Helvetica",        fontSize=10, leading=15, textColor=TEXT_MID,     alignment=TA_CENTER),
    }


# ─────────────────────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────────────────────
def sp(h=8):
    return Spacer(1, h)

def hr(color=MID_GRAY, thick=0.5, sb=6, sa=6):
    return HRFlowable(width="100%", thickness=thick, color=color, spaceBefore=sb, spaceAfter=sa)

def callout(text, styles, bg=colors.HexColor("#EBF4FF"), border=ACCENT_BLUE):
    t = Table([[Paragraph(text, styles["callout"])]], colWidths=[16.4*cm])
    t.setStyle(TableStyle([
        ("BACKGROUND",   (0,0),(-1,-1), bg),
        ("LEFTPADDING",  (0,0),(-1,-1), 14),
        ("RIGHTPADDING", (0,0),(-1,-1), 14),
        ("TOPPADDING",   (0,0),(-1,-1), 10),
        ("BOTTOMPADDING",(0,0),(-1,-1), 10),
        ("LINEBEFORE",   (0,0),(-1,-1), 3, border),
    ]))
    return t

def sec_hdr(num, title, styles):
    return KeepTogether([
        sp(14),
        Paragraph(f"SECTION {num:02d}", styles["sec_num"]),
        Paragraph(title, styles["sec_title"]),
        HRFlowable(width="100%", thickness=2, color=BRAND_GREEN, spaceAfter=10, spaceBefore=2),
    ])

def result_block(item: dict, styles) -> list:
    """Render one search result as title + body snippet + source link."""
    title = _clean(item.get("title", "Untitled"))
    raw   = _clean(item.get("body", ""))
    body  = (raw[:420].rsplit(" ", 1)[0] + "...") if len(raw) > 420 else raw
    url   = item.get("url",   "")
    elems = [
        Paragraph(f"&#9654; {title}", styles["subsec"]),
        Paragraph(body, styles["body"]),
        Paragraph(url, styles["source_link"]),
        sp(4),
    ]
    return elems

def no_results_msg(styles):
    return [callout(
        "No results were found for this date range. Try widening your search window.",
        styles, bg=colors.HexColor("#FFFFF0"), border=WARN_AMBER
    ), sp(8)]


# ─────────────────────────────────────────────────────────────────────────────
# COVER PAGE
# ─────────────────────────────────────────────────────────────────────────────
def cover_page(styles, start: datetime, end: datetime) -> list:
    period = f"{start.strftime('%b %d, %Y')}  →  {end.strftime('%b %d, %Y')}"
    gen    = datetime.now().strftime("%B %d, %Y")

    def dark_band(content_rows, pad_top=20, pad_bot=20):
        t = Table(content_rows, colWidths=[17.4*cm])
        t.setStyle(TableStyle([
            ("BACKGROUND",   (0,0),(-1,-1), DARK_NAVY),
            ("TOPPADDING",   (0,0),(-1,-1), pad_top),
            ("BOTTOMPADDING",(0,0),(-1,-1), pad_bot),
            ("LEFTPADDING",  (0,0),(-1,-1), 20),
            ("RIGHTPADDING", (0,0),(-1,-1), 20),
        ]))
        return t

    elems = []

    # Brand line
    brand = Table([[Paragraph("BioNiyam", ParagraphStyle("bn", fontName="Helvetica-Bold", fontSize=11, textColor=BRAND_GREEN, alignment=TA_CENTER))]], colWidths=[17.4*cm])
    brand.setStyle(TableStyle([
        ("BACKGROUND",   (0,0),(-1,-1), colors.HexColor("#061018")),
        ("TOPPADDING",   (0,0),(-1,-1), 8),
        ("BOTTOMPADDING",(0,0),(-1,-1), 8),
    ]))
    elems.append(brand)

    elems.append(dark_band([[Paragraph("GENOMICS &amp; BIOTECH", styles["cover_title"])]], pad_top=38, pad_bot=4))
    elems.append(dark_band([[Paragraph("Intelligence Report &mdash; Monthly Advances", styles["cover_sub"])]], pad_top=4, pad_bot=36))

    stripe = Table([[""]], colWidths=[17.4*cm], rowHeights=[5])
    stripe.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1), BRAND_GREEN)]))
    elems.append(stripe)

    elems.append(sp(28))

    # Date badges
    for label, val in [("Reporting Period", period), ("Generated", gen)]:
        badge = Table([[
            Paragraph(f"<font color='#A0AEC0'>{label}:</font>  <b>{val}</b>",
                      ParagraphStyle("bd", fontName="Helvetica", fontSize=11, textColor=WHITE, alignment=TA_CENTER, leading=16))
        ]], colWidths=[17.4*cm])
        badge.setStyle(TableStyle([
            ("BACKGROUND",   (0,0),(-1,-1), colors.HexColor("#1A2740")),
            ("TOPPADDING",   (0,0),(-1,-1), 10),
            ("BOTTOMPADDING",(0,0),(-1,-1), 10),
        ]))
        elems.append(badge)
        elems.append(sp(3))

    elems.append(sp(36))

    # Stats
    stats = [("9+", "Sections"), ("Live", "Web Search"), ("BioNiyam", "Publisher"), ("PDF", "Format")]
    stat_data = [[
        Paragraph(
            f"<b><font size=20 color='#{BRAND_GREEN.hexval()[2:]}'>{v}</font></b><br/>"
            f"<font size=8 color='#4A5568'>{l}</font>",
            ParagraphStyle("ss", alignment=TA_CENTER, leading=22)
        ) for v, l in stats
    ]]
    stat_t = Table(stat_data, colWidths=[4.35*cm]*4)
    stat_t.setStyle(TableStyle([
        ("BACKGROUND",   (0,0),(-1,-1), LIGHT_GRAY),
        ("TOPPADDING",   (0,0),(-1,-1), 14),
        ("BOTTOMPADDING",(0,0),(-1,-1), 14),
        ("ALIGN",        (0,0),(-1,-1), "CENTER"),
        ("LINEAFTER",    (0,0),(-2,-1), 0.5, MID_GRAY),
    ]))
    elems.append(stat_t)

    elems.append(sp(55))
    elems.append(Paragraph(
        "Published by <b>BioNiyam</b>  |  AI-assisted live research  |  For informational purposes only",
        styles["footer"]
    ))
    elems.append(PageBreak())
    return elems


# ─────────────────────────────────────────────────────────────────────────────
# TABLE OF CONTENTS
# ─────────────────────────────────────────────────────────────────────────────
def toc_page(styles) -> list:
    elems = [Paragraph("Table of Contents", styles["toc_title"]),
             hr(BRAND_GREEN, thick=2, sb=2, sa=12)]
    toc = [
        ("01", "CRISPR & Gene Editing — Expanding the Toolkit"),
        ("02", "Gene Therapy — Clinical Milestones"),
        ("03", "AI × Genomics — The Intelligence Layer"),
        ("04", "Liquid Biopsy — Cancer Detection"),
        ("05", "Rare Disease & Sequencing Advances"),
        ("06", "Precision Oncology & Regulatory Updates"),
        ("07", "Population & Comparative Genomics"),
        ("08", "Startup Funding Radar"),
        ("09", "Key Themes & Outlook"),
    ]
    for num, title in toc:
        row = Table([[
            Paragraph(f"<font color='#{BRAND_GREEN.hexval()[2:]}'><b>{num}</b></font>",
                      ParagraphStyle("tn", fontName="Helvetica-Bold", fontSize=10, alignment=TA_CENTER)),
            Paragraph(title, styles["toc_item"]),
        ]], colWidths=[1.5*cm, 15.5*cm])
        row.setStyle(TableStyle([
            ("VALIGN",       (0,0),(-1,-1), "MIDDLE"),
            ("TOPPADDING",   (0,0),(-1,-1), 5),
            ("BOTTOMPADDING",(0,0),(-1,-1), 5),
            ("LINEBELOW",    (0,0),(-1,-1), 0.3, MID_GRAY),
        ]))
        elems.append(row)
    elems.append(PageBreak())
    return elems


# ─────────────────────────────────────────────────────────────────────────────
# GENERIC SECTION (drives sections 1–7)
# ─────────────────────────────────────────────────────────────────────────────
def generic_section(num: int, title: str, items: list[dict], styles, intro: str = "") -> list:
    elems = [sec_hdr(num, title, styles)]
    if intro:
        elems += [callout(intro, styles), sp(10)]
    if not items:
        elems += no_results_msg(styles)
    else:
        for item in items:
            elems += [KeepTogether(result_block(item, styles))]
    elems.append(PageBreak())
    return elems


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 8: STARTUP FUNDING RADAR
# ─────────────────────────────────────────────────────────────────────────────
def section_funding(items: list[dict], styles, start: datetime, end: datetime) -> list:
    elems = [sec_hdr(8, "Startup Funding Radar — Genomics & Biotech", styles)]

    period = f"{start.strftime('%b %d, %Y')} – {end.strftime('%b %d, %Y')}"
    elems.append(callout(
        f"Tracking venture capital, Series rounds, and seed investments in the genomics and precision "
        f"medicine space for the period <b>{period}</b>. Each entry reflects publicly announced funding "
        f"events along with what the company is building and deploying with the raised capital.",
        styles, bg=FUNDING_BG, border=FUNDING_BDR
    ))
    elems.append(sp(12))

    if not items:
        elems += no_results_msg(styles)
        elems.append(PageBreak())
        return elems

    for i, item in enumerate(items, 1):
        title   = _clean(item.get("title", "Untitled"))
        raw     = _clean(item.get("body", ""))
        url     = item.get("url", "")
        snippet = (raw[:500].rsplit(" ", 1)[0] + "...") if len(raw) > 500 else raw

        card_content = [
            [Paragraph(f"{i}.  {title}", styles["funding_co"])],
            [Paragraph(snippet, styles["body_mid"])],
            [Paragraph(url, styles["source_link"])],
        ]
        card = Table(card_content, colWidths=[16.4*cm])
        card.setStyle(TableStyle([
            ("BACKGROUND",   (0,0),(-1,-1), FUNDING_BG if i % 2 == 0 else WHITE),
            ("LEFTPADDING",  (0,0),(-1,-1), 12),
            ("RIGHTPADDING", (0,0),(-1,-1), 12),
            ("TOPPADDING",   (0,0),(-1,-1), 8),
            ("BOTTOMPADDING",(0,0),(-1,-1), 8),
            ("LINEBEFORE",   (0,0),(-1,-1), 3, BRAND_GREEN),
            ("LINEBELOW",    (0,-1),(-1,-1), 0.5, MID_GRAY),
        ]))
        elems.append(KeepTogether([card, sp(6)]))

    elems.append(PageBreak())
    return elems


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 9: OUTLOOK TABLE
# ─────────────────────────────────────────────────────────────────────────────
def section_outlook(styles) -> list:
    elems = [sec_hdr(9, "Key Themes & Strategic Outlook", styles)]

    themes = [
        ("AI × Genomics",       "HIGH",  "Foundation models + billion-cell datasets accelerating drug discovery"),
        ("CRISPR Maturation",   "HIGH",  "Epigenetic modulation & self-spreading delivery reshaping the toolkit"),
        ("Liquid Biopsy",       "HIGH",  "AI-ctDNA integration achieving clinical-grade diagnostic accuracy"),
        ("Rare Disease Dx",     "MED",   "Nanopore workflows cutting diagnosis time from months to days"),
        ("Equity in Genomics",  "MED",   "Under-represented populations entering global reference databases"),
        ("Gene Therapy",        "HIGH",  "FDA designations for Huntington's and DMD signal translation momentum"),
        ("Precision Oncology",  "HIGH",  "KRAS/HER2 therapies gaining breakthrough status — formerly undruggable"),
        ("Startup Ecosystem",   "HIGH",  "Significant VC capital flowing into genomic medicine startups"),
    ]

    hi_bg  = colors.HexColor("#C6F6D5"); hi_fg  = colors.HexColor("#276749")
    med_bg = colors.HexColor("#FEFCBF"); med_fg = colors.HexColor("#975A16")

    hdr_style = ParagraphStyle("th", fontName="Helvetica-Bold", fontSize=9, textColor=WHITE)
    rows = [[Paragraph(h, hdr_style) for h in ["Theme", "Signal", "Summary"]]]
    for theme, level, desc in themes:
        rows.append([
            Paragraph(theme, styles["body_mid"]),
            Paragraph(f"<b>{level}</b>", ParagraphStyle(
                "lv", fontName="Helvetica-Bold", fontSize=9,
                textColor=hi_fg if level=="HIGH" else med_fg, alignment=TA_CENTER)),
            Paragraph(desc, styles["body_mid"]),
        ])

    t = Table(rows, colWidths=[4*cm, 2*cm, 10.4*cm])
    ts = [
        ("BACKGROUND",   (0,0),(-1,0),  DARK_NAVY),
        ("FONTSIZE",     (0,0),(-1,-1), 9),
        ("TOPPADDING",   (0,0),(-1,-1), 7),
        ("BOTTOMPADDING",(0,0),(-1,-1), 7),
        ("LEFTPADDING",  (0,0),(-1,-1), 8),
        ("LINEBELOW",    (0,0),(-1,-1), 0.4, MID_GRAY),
        ("ROWBACKGROUNDS",(0,1),(-1,-1), [WHITE, LIGHT_GRAY]),
        ("VALIGN",       (0,0),(-1,-1), "MIDDLE"),
    ]
    for i, (_, level, _) in enumerate(themes, 1):
        ts.append(("BACKGROUND", (1,i),(1,i), hi_bg if level=="HIGH" else med_bg))
    t.setStyle(TableStyle(ts))
    elems.append(t)
    elems.append(sp(16))
    elems.append(hr())
    elems.append(Paragraph(
        "Published by <b>BioNiyam</b>  |  AI-assisted live research via DuckDuckGo Search  |  For informational purposes only",
        styles["footer"]
    ))
    return elems


# ─────────────────────────────────────────────────────────────────────────────
# PAGE TEMPLATE  (running header + footer on every page)
# ─────────────────────────────────────────────────────────────────────────────
def make_on_page(start: datetime, end: datetime):
    period = f"{start.strftime('%b %d, %Y')} – {end.strftime('%b %d, %Y')}"
    gen    = datetime.now().strftime("%b %d, %Y")

    def on_page(canvas, doc):
        canvas.saveState()
        w, h = A4

        # ── Header bar ──
        canvas.setFillColor(DARK_NAVY)
        canvas.rect(0, h - 22, w, 22, fill=1, stroke=0)
        canvas.setFillColor(BRAND_GREEN)
        canvas.rect(0, h - 24, w, 2, fill=1, stroke=0)

        canvas.setFont("Helvetica-Bold", 8)
        canvas.setFillColor(BRAND_GREEN)
        canvas.drawString(1.5*cm, h - 14.5, "BioNiyam")
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#A0AEC0"))
        canvas.drawString(1.5*cm + 56, h - 14.5, f"  Genomics & Biotech Report  |  {period}")
        canvas.setFillColor(colors.HexColor("#718096"))
        canvas.drawRightString(w - 1.5*cm, h - 14.5, gen)

        # ── Footer bar ──
        canvas.setFillColor(LIGHT_GRAY)
        canvas.rect(0, 0, w, 20, fill=1, stroke=0)
        canvas.setStrokeColor(MID_GRAY)
        canvas.setLineWidth(0.4)
        canvas.line(0, 20, w, 20)
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(TEXT_MID)
        canvas.drawString(1.5*cm, 7, "Published by BioNiyam  |  For informational use only")
        canvas.drawRightString(w - 1.5*cm, 7, f"Page {doc.page}")

        canvas.restoreState()

    return on_page


# ─────────────────────────────────────────────────────────────────────────────
# MAIN BUILD
# ─────────────────────────────────────────────────────────────────────────────
def build_pdf(start: datetime, end: datetime, data: dict):
    out_dir  = os.path.dirname(os.path.abspath(__file__))
    filename = f"report_{end.strftime('%Y%m%d')}_Biotech_news.pdf"
    out_path = os.path.join(out_dir, filename)
    # If the target file is open/locked, append a timestamp to avoid PermissionError
    if os.path.exists(out_path):
        try:
            with open(out_path, "ab"):
                pass
        except PermissionError:
            ts       = datetime.now().strftime("%H%M%S")
            filename = f"report_{end.strftime('%Y%m%d')}_{ts}_Biotech_news.pdf"
            out_path = os.path.join(out_dir, filename)
            print(f"  ! Previous PDF is open — saving as {filename}")

    doc = SimpleDocTemplate(
        out_path,
        pagesize=A4,
        leftMargin=1.8*cm, rightMargin=1.8*cm,
        topMargin=1.8*cm,  bottomMargin=1.5*cm,
        title=f"BioNiyam — Genomics & Biotech Report {start.strftime('%Y%m%d')}–{end.strftime('%Y%m%d')}",
        author="BioNiyam | AI-assisted Research",
        subject="Monthly Genomics & Biotech Intelligence",
    )

    styles = build_styles()
    story  = []

    story += cover_page(styles, start, end)
    story += toc_page(styles)

    story += generic_section(1, "CRISPR & Gene Editing — Expanding the Toolkit",   data["crispr"],      styles,
        "Coverage of the latest CRISPR discoveries, novel effectors, base editing safety, and non-cutting epigenetic approaches.")
    story += generic_section(2, "Gene Therapy — Clinical Milestones",               data["therapy"],     styles,
        "FDA designations, clinical trial initiations, and breakthrough gene therapy results across rare and common diseases.")
    story += generic_section(3, "AI × Genomics — The Intelligence Layer",           data["ai_genomics"], styles,
        "Foundation models, large-scale cell atlases, and AI-powered spatial transcriptomics shaping next-gen drug discovery.")
    story += generic_section(4, "Liquid Biopsy — Cancer Detection",                 data["liquid"],      styles,
        "ctDNA and circulating biomarker advances enabling earlier, less-invasive cancer detection and treatment monitoring.")
    story += generic_section(5, "Rare Disease & Sequencing Advances",               data["rare"],        styles,
        "Long-read and nanopore sequencing workflows solving previously unresolvable rare disease cases.")
    story += generic_section(6, "Precision Oncology & Regulatory Updates",          data["fda"],         styles,
        "FDA breakthrough designations, approvals, and genomic biomarker-guided therapy advances in oncology.")
    story += generic_section(7, "Population & Comparative Genomics",                data["pop"],         styles,
        "Pangenomes, population diversity studies, and agricultural genomics expanding our view of genetic variation.")

    story += section_funding(data["funding"], styles, start, end)
    story += section_outlook(styles)

    on_page = make_on_page(start, end)
    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    return out_path


# ─────────────────────────────────────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    start, end = prompt_dates()
    data       = fetch_all_sections(start, end)
    out        = build_pdf(start, end, data)
    print(f"\n  ✓  Report saved → {out}\n")
