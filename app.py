import streamlit as st
import fitz  # PyMuPDF
import pdfplumber
from PIL import Image
import io
import re

# ── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Financial Image Scan Analyzer",
    page_icon="📊",
    layout="wide",
)

# ── Styles ────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Playfair+Display:wght@600;700&family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans:wght@300;400;500&display=swap');

html, body, [class*="css"] { font-family: 'IBM Plex Sans', sans-serif; }

.main { background: #0d0f14; }
.block-container { padding: 2rem 2.5rem; }

h1, h2, h3 { font-family: 'Playfair Display', serif !important; }

.hero-title {
    font-family: 'Playfair Display', serif;
    font-size: 2.8rem;
    font-weight: 700;
    color: #e8f4f0;
    line-height: 1.1;
    margin-bottom: .25rem;
}
.hero-sub {
    font-family: 'IBM Plex Mono', monospace;
    font-size: .8rem;
    color: #4ecdc4;
    letter-spacing: .15em;
    text-transform: uppercase;
    margin-bottom: 2rem;
}

.metric-card {
    background: linear-gradient(135deg, #151920 0%, #1a2030 100%);
    border: 1px solid #2a3a4a;
    border-left: 3px solid #4ecdc4;
    border-radius: 8px;
    padding: 1.1rem 1.3rem;
    margin-bottom: .75rem;
}
.metric-label {
    font-family: 'IBM Plex Mono', monospace;
    font-size: .7rem;
    color: #4ecdc4;
    text-transform: uppercase;
    letter-spacing: .1em;
    margin-bottom: .2rem;
}
.metric-value {
    font-family: 'Playfair Display', serif;
    font-size: 1.5rem;
    color: #e8f4f0;
    font-weight: 600;
}
.metric-change-pos { color: #52d68a; font-size: .8rem; }
.metric-change-neg { color: #ff6b6b; font-size: .8rem; }

.section-header {
    font-family: 'Playfair Display', serif;
    font-size: 1.2rem;
    color: #e8f4f0;
    border-bottom: 1px solid #2a3a4a;
    padding-bottom: .4rem;
    margin: 1.2rem 0 .8rem;
}

.insight-box {
    background: #151920;
    border: 1px solid #2a3a4a;
    border-radius: 8px;
    padding: 1rem 1.2rem;
    margin-bottom: .6rem;
    font-size: .88rem;
    color: #c8d8e0;
    line-height: 1.6;
}
.insight-box .tag {
    display: inline-block;
    font-family: 'IBM Plex Mono', monospace;
    font-size: .65rem;
    background: #1e3040;
    color: #4ecdc4;
    border-radius: 3px;
    padding: 1px 7px;
    margin-bottom: .4rem;
    text-transform: uppercase;
    letter-spacing: .08em;
}

.warning-box {
    background: #1f1510;
    border: 1px solid #4a2e1a;
    border-left: 3px solid #ff9f43;
    border-radius: 8px;
    padding: 1rem 1.2rem;
    margin-bottom: .6rem;
    font-size: .88rem;
    color: #e0c8b0;
}

.positive-box {
    background: #101f18;
    border: 1px solid #1a4030;
    border-left: 3px solid #52d68a;
    border-radius: 8px;
    padding: 1rem 1.2rem;
    margin-bottom: .6rem;
    font-size: .88rem;
    color: #b0dfc0;
}

.table-row {
    display: flex;
    justify-content: space-between;
    padding: .45rem .8rem;
    border-bottom: 1px solid #1e2a35;
    font-size: .85rem;
    color: #c0cfd8;
}
.table-row:nth-child(even) { background: #10171f; }
.table-row .row-label { color: #8a9fac; }
.table-row .row-value { font-family: 'IBM Plex Mono', monospace; color: #e8f4f0; }
.table-row .row-bold { font-family: 'IBM Plex Mono', monospace; color: #4ecdc4; font-weight: 600; }

.page-thumb {
    border: 2px solid transparent;
    border-radius: 6px;
    cursor: pointer;
    transition: border-color .2s;
}
.page-thumb:hover { border-color: #4ecdc4; }

.stButton>button {
    background: linear-gradient(135deg, #1a4040, #0d2a2a);
    color: #4ecdc4;
    border: 1px solid #2a5050;
    border-radius: 6px;
    font-family: 'IBM Plex Mono', monospace;
    font-size: .8rem;
    letter-spacing: .05em;
    padding: .5rem 1.2rem;
    width: 100%;
}
.stButton>button:hover {
    background: linear-gradient(135deg, #244848, #142e2e);
    border-color: #4ecdc4;
}
</style>
""", unsafe_allow_html=True)

# ── Helpers ───────────────────────────────────────────────────────────────────

def pdf_to_page_images(pdf_bytes: bytes) -> list[Image.Image]:
    """Rasterise every PDF page → PIL Image (RGB, 150 dpi)."""
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    images = []
    for page in doc:
        mat = fitz.Matrix(1.8, 1.8)          # ~150 dpi equivalent
        pix = page.get_pixmap(matrix=mat)
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        images.append(img)
    doc.close()
    return images


def extract_text_per_page(pdf_bytes: bytes) -> list[str]:
    """Extract raw text from each page using pdfplumber."""
    texts = []
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        for page in pdf.pages:
            texts.append(page.extract_text() or "")
    return texts


def extract_tables_from_pdf(pdf_bytes: bytes) -> list[list]:
    """Return list of tables found across all pages."""
    all_tables = []
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        for page in pdf.pages:
            for tbl in (page.extract_tables() or []):
                if tbl:
                    all_tables.append(tbl)
    return all_tables


# ── Number / pattern extractors ───────────────────────────────────────────────

EUR_PATTERN  = re.compile(r"EUR\s*[\d,\.]+\s*(?:million|billion|bn|mn)?", re.I)
PCT_PATTERN  = re.compile(r"[\d,\.]+\s*%")
RATIO_PATTERN = re.compile(r"(?:ratio|EPS|CET1|NII|ROE|cost)[^\n]{0,80}", re.I)


def find_all_numbers(text: str) -> dict:
    """Pull EUR amounts, percentages, key ratios from raw text."""
    eur   = EUR_PATTERN.findall(text)
    pct   = PCT_PATTERN.findall(text)
    ratios = RATIO_PATTERN.findall(text)
    return {"eur_amounts": eur[:15], "percentages": pct[:15], "ratios": ratios[:10]}


def classify_text(text: str) -> dict:
    """
    Rule-based classifier that extracts structured financial info
    without any external API.
    """
    text_lower = text.lower()

    result = {
        "doc_type": "Financial Document",
        "key_metrics": [],
        "balance_sheet": {},
        "income": {},
        "risks": [],
        "positives": [],
        "ratios": {},
        "raw_numbers": find_all_numbers(text),
    }

    # ── Detect document type ──────────────────────────────────────────────────
    if "balance sheet" in text_lower or "statement of financial position" in text_lower:
        result["doc_type"] = "Balance Sheet"
    elif "income statement" in text_lower or "profit" in text_lower and "loss" in text_lower:
        result["doc_type"] = "Income Statement"
    elif "cash flow" in text_lower:
        result["doc_type"] = "Cash Flow Statement"
    elif "quarterly" in text_lower or "q3" in text_lower or "q4" in text_lower:
        result["doc_type"] = "Quarterly Report"
    elif "annual" in text_lower:
        result["doc_type"] = "Annual Report"

    # ── Key metric patterns ───────────────────────────────────────────────────
    metric_patterns = [
        (r"net\s+profit[^\n]{0,60}", "Net Profit"),
        (r"net\s+income[^\n]{0,60}", "Net Income"),
        (r"revenue[^\n]{0,60}", "Revenue"),
        (r"earnings\s+per\s+share[^\n]{0,60}", "EPS"),
        (r"return\s+on\s+equity[^\n]{0,60}", "Return on Equity"),
        (r"cost.income\s+ratio[^\n]{0,60}", "Cost/Income Ratio"),
        (r"net\s+interest\s+(?:income|margin)[^\n]{0,60}", "Net Interest Income/Margin"),
        (r"cet1[^\n]{0,60}", "CET1 Ratio"),
        (r"total\s+assets[^\n]{0,60}", "Total Assets"),
        (r"total\s+liabilit[^\n]{0,60}", "Total Liabilities"),
        (r"total\s+equity[^\n]{0,60}", "Total Equity"),
        (r"loans\s+and\s+advances[^\n]{0,60}", "Loans & Advances"),
        (r"customer\s+deposits[^\n]{0,60}", "Customer Deposits"),
        (r"leverage\s+ratio[^\n]{0,60}", "Leverage Ratio"),
        (r"cost\s+of\s+risk[^\n]{0,60}", "Cost of Risk"),
    ]
    seen = set()
    for pattern, label in metric_patterns:
        for m in re.finditer(pattern, text, re.I):
            snippet = m.group(0).strip()
            if snippet not in seen:
                result["key_metrics"].append({"label": label, "raw": snippet})
                seen.add(snippet)
            break  # one match per metric label

    # ── Balance sheet numbers ─────────────────────────────────────────────────
    bs_items = [
        "total assets", "total liabilities", "total equity",
        "loans and advances", "financial investments", "derivatives",
        "issued debt", "subordinated liabilities",
    ]
    for item in bs_items:
        pattern = item + r"[^\n]{0,80}"
        m = re.search(pattern, text, re.I)
        if m:
            result["balance_sheet"][item.title()] = m.group(0).strip()

    # ── Risk signals ──────────────────────────────────────────────────────────
    risk_kws = [
        "risk", "decline", "decrease", "below target", "challenge",
        "regulatory", "impact", "concern", "adverse", "exposure",
        "non-performing", "impairment", "caution",
    ]
    for line in text.split("\n"):
        ll = line.lower().strip()
        if any(kw in ll for kw in risk_kws) and 10 < len(ll) < 200:
            result["risks"].append(line.strip())
        if len(result["risks"]) >= 6:
            break

    # ── Positive signals ─────────────────────────────────────────────────────
    pos_kws = [
        "growth", "increase", "improved", "strong", "record",
        "award", "sustainable", "innovation", "target", "expansion",
    ]
    for line in text.split("\n"):
        ll = line.lower().strip()
        if any(kw in ll for kw in pos_kws) and 10 < len(ll) < 200:
            result["positives"].append(line.strip())
        if len(result["positives"]) >= 6:
            break

    return result


# ── Chart/graph detector (heuristic on page images) ──────────────────────────

def detect_chart_on_image(img: Image.Image) -> bool:
    """
    Very lightweight heuristic: if the page contains many horizontal
    thin strips of similar colour (bars), flag it as a chart page.
    We check variance in a downsampled version.
    """
    small = img.resize((80, 80)).convert("L")
    pixels = list(small.getdata())
    variance = sum((p - 128) ** 2 for p in pixels) / len(pixels)
    return variance > 1800          # empirically tuned


# ── Main UI ───────────────────────────────────────────────────────────────────

st.markdown('<p class="hero-sub">AI-Powered · Rule-Based Analysis</p>', unsafe_allow_html=True)
st.markdown('<h1 class="hero-title">Financial Image<br>Scan Analyzer</h1>', unsafe_allow_html=True)

uploaded = st.file_uploader(
    "Upload a financial PDF (balance sheet, earnings report, annual report…)",
    type=["pdf"],
    label_visibility="collapsed",
)

if not uploaded:
    st.markdown("""
    <div class="insight-box" style="margin-top:1.5rem; text-align:center; padding:2.5rem;">
        <div style="font-size:2.5rem; margin-bottom:.8rem;">📄</div>
        <div class="metric-label" style="font-size:.85rem; margin-bottom:.4rem;">
            Drop a Financial PDF to Begin
        </div>
        <div style="color:#5a7080; font-size:.82rem;">
            Balance sheets · Quarterly reports · Annual reports · Earnings statements
        </div>
    </div>
    """, unsafe_allow_html=True)
    st.stop()

# ── Process ───────────────────────────────────────────────────────────────────
with st.spinner("📊 Scanning document…"):
    pdf_bytes = uploaded.read()
    page_images = pdf_to_page_images(pdf_bytes)
    page_texts  = extract_text_per_page(pdf_bytes)
    all_tables  = extract_tables_from_pdf(pdf_bytes)
    full_text   = "\n".join(page_texts)
    analysis    = classify_text(full_text)

st.success(f"✅ Scanned **{len(page_images)} page(s)** — detected: **{analysis['doc_type']}**")

# ── Layout: sidebar page viewer + main analysis ───────────────────────────────
sidebar, main = st.columns([1, 2.4], gap="large")

# ── SIDEBAR: page thumbnails ──────────────────────────────────────────────────
with sidebar:
    st.markdown('<div class="section-header">📄 Pages</div>', unsafe_allow_html=True)

    if "selected_page" not in st.session_state:
        st.session_state.selected_page = 0

    for i, img in enumerate(page_images):
        is_chart = detect_chart_on_image(img)
        label = f"Page {i+1}"
        if is_chart:
            label += " 📊"
        if st.button(label, key=f"page_btn_{i}"):
            st.session_state.selected_page = i

    st.markdown("---")
    sel = st.session_state.selected_page
    st.markdown(f'<div class="metric-label">Viewing page {sel+1}</div>', unsafe_allow_html=True)
    st.image(page_images[sel], use_container_width=True)

    if detect_chart_on_image(page_images[sel]):
        st.markdown(
            '<div class="insight-box"><span class="tag">Chart Detected</span><br>'
            'This page appears to contain chart/graph visuals. '
            'See the <b>Charts & Tables</b> tab for extracted data.</div>',
            unsafe_allow_html=True,
        )

# ── MAIN: tabbed analysis ─────────────────────────────────────────────────────
with main:
    tab_summary, tab_metrics, tab_balance, tab_charts, tab_raw = st.tabs([
        "📋 Summary", "📈 Key Metrics", "🏦 Balance Sheet", "📊 Charts & Tables", "🔍 Raw Text"
    ])

    # ── SUMMARY TAB ──────────────────────────────────────────────────────────
    with tab_summary:
        st.markdown('<div class="section-header">Document Overview</div>', unsafe_allow_html=True)

        col1, col2, col3 = st.columns(3)
        with col1:
            st.markdown(f"""
            <div class="metric-card">
                <div class="metric-label">Document Type</div>
                <div class="metric-value" style="font-size:1.1rem;">{analysis['doc_type']}</div>
            </div>""", unsafe_allow_html=True)
        with col2:
            st.markdown(f"""
            <div class="metric-card">
                <div class="metric-label">Pages</div>
                <div class="metric-value">{len(page_images)}</div>
            </div>""", unsafe_allow_html=True)
        with col3:
            chart_pages = sum(1 for img in page_images if detect_chart_on_image(img))
            st.markdown(f"""
            <div class="metric-card">
                <div class="metric-label">Chart Pages</div>
                <div class="metric-value">{chart_pages}</div>
            </div>""", unsafe_allow_html=True)

        # Positive highlights
        if analysis["positives"]:
            st.markdown('<div class="section-header">✅ Positive Highlights</div>', unsafe_allow_html=True)
            for item in analysis["positives"][:5]:
                st.markdown(f'<div class="positive-box">• {item}</div>', unsafe_allow_html=True)

        # Risk / Caution signals
        if analysis["risks"]:
            st.markdown('<div class="section-header">⚠️ Risk & Caution Signals</div>', unsafe_allow_html=True)
            for item in analysis["risks"][:5]:
                st.markdown(f'<div class="warning-box">• {item}</div>', unsafe_allow_html=True)

        # EUR amounts found
        if analysis["raw_numbers"]["eur_amounts"]:
            st.markdown('<div class="section-header">💶 EUR Amounts Detected</div>', unsafe_allow_html=True)
            amounts_html = " &nbsp;·&nbsp; ".join(
                f'<span style="color:#4ecdc4;font-family:\'IBM Plex Mono\',monospace;font-size:.85rem">{a}</span>'
                for a in analysis["raw_numbers"]["eur_amounts"]
            )
            st.markdown(f'<div class="insight-box">{amounts_html}</div>', unsafe_allow_html=True)

        # Percentages found
        if analysis["raw_numbers"]["percentages"]:
            st.markdown('<div class="section-header">📉 Percentages Detected</div>', unsafe_allow_html=True)
            pcts_html = " &nbsp;·&nbsp; ".join(
                f'<span style="color:#ff9f43;font-family:\'IBM Plex Mono\',monospace;font-size:.85rem">{p}</span>'
                for p in analysis["raw_numbers"]["percentages"]
            )
            st.markdown(f'<div class="insight-box">{pcts_html}</div>', unsafe_allow_html=True)

    # ── KEY METRICS TAB ───────────────────────────────────────────────────────
    with tab_metrics:
        st.markdown('<div class="section-header">Extracted Financial Metrics</div>', unsafe_allow_html=True)

        if analysis["key_metrics"]:
            for metric in analysis["key_metrics"]:
                st.markdown(f"""
                <div class="metric-card">
                    <div class="metric-label">{metric['label']}</div>
                    <div style="color:#c8d8e0;font-size:.87rem;margin-top:.2rem;font-family:'IBM Plex Sans',sans-serif;">
                        {metric['raw']}
                    </div>
                </div>""", unsafe_allow_html=True)
        else:
            st.markdown(
                '<div class="insight-box">No structured metrics found. '
                'Try viewing Raw Text for full document content.</div>',
                unsafe_allow_html=True,
            )

        # Ratio lines
        if analysis["raw_numbers"]["ratios"]:
            st.markdown('<div class="section-header">Ratio Mentions</div>', unsafe_allow_html=True)
            for r in analysis["raw_numbers"]["ratios"]:
                st.markdown(f'<div class="insight-box"><span class="tag">Ratio</span><br>{r}</div>',
                            unsafe_allow_html=True)

    # ── BALANCE SHEET TAB ─────────────────────────────────────────────────────
    with tab_balance:
        st.markdown('<div class="section-header">Balance Sheet Items</div>', unsafe_allow_html=True)

        if analysis["balance_sheet"]:
            for label, raw in analysis["balance_sheet"].items():
                # Try to pull first number from the raw line
                num_match = re.search(r"[\d,\.]+", raw)
                num = num_match.group(0) if num_match else "—"
                bold = "row-bold" if label.lower().startswith("total") else "row-value"
                st.markdown(f"""
                <div class="table-row">
                    <span class="row-label">{label}</span>
                    <span class="{bold}">{num}</span>
                </div>""", unsafe_allow_html=True)
        else:
            st.markdown(
                '<div class="insight-box">No balance sheet data extracted. '
                'This may not be a balance-sheet document, or the PDF uses scanned images '
                'without selectable text.</div>',
                unsafe_allow_html=True,
            )

        # Show all extracted tables
        if all_tables:
            st.markdown('<div class="section-header">All Extracted Tables</div>', unsafe_allow_html=True)
            for idx, table in enumerate(all_tables[:5]):
                with st.expander(f"Table {idx + 1} ({len(table)} rows)"):
                    # Clean None values
                    clean = [[cell or "" for cell in row] for row in table if row]
                    if clean:
                        header = clean[0]
                        rows   = clean[1:]
                        st.table(
                            [{header[c] if c < len(header) else f"Col{c}": row[c] if c < len(row) else ""
                              for c in range(max(len(header), max((len(r) for r in rows), default=0)))}
                             for row in rows]
                        )

    # ── CHARTS & TABLES TAB ───────────────────────────────────────────────────
    with tab_charts:
        st.markdown('<div class="section-header">Pages with Charts / Graphs</div>', unsafe_allow_html=True)
        chart_found = False
        for i, img in enumerate(page_images):
            if detect_chart_on_image(img):
                chart_found = True
                with st.expander(f"📊 Page {i + 1} — chart detected", expanded=(i == 0)):
                    col_img, col_info = st.columns([1.5, 1])
                    with col_img:
                        st.image(img, use_container_width=True)
                    with col_info:
                        st.markdown(f'<div class="metric-label">Page {i+1} Text Snippet</div>',
                                    unsafe_allow_html=True)
                        snippet = page_texts[i][:800].strip() if i < len(page_texts) else ""
                        st.markdown(
                            f'<div class="insight-box" style="font-size:.78rem;">'
                            f'{snippet if snippet else "(no extractable text on this page)"}'
                            f'</div>',
                            unsafe_allow_html=True,
                        )
                        pcts = PCT_PATTERN.findall(page_texts[i]) if i < len(page_texts) else []
                        if pcts:
                            st.markdown('<div class="metric-label" style="margin-top:.8rem;">% Values on page</div>',
                                        unsafe_allow_html=True)
                            for p in pcts[:10]:
                                st.markdown(
                                    f'<span style="color:#ff9f43;font-family:\'IBM Plex Mono\';font-size:.85rem">'
                                    f'{p}</span>&nbsp;&nbsp;',
                                    unsafe_allow_html=True,
                                )
        if not chart_found:
            st.markdown(
                '<div class="insight-box">No chart-heavy pages detected automatically. '
                'All pages are shown in the sidebar — click any page to inspect it.</div>',
                unsafe_allow_html=True,
            )

    # ── RAW TEXT TAB ─────────────────────────────────────────────────────────
    with tab_raw:
        st.markdown('<div class="section-header">Extracted Raw Text (per page)</div>',
                    unsafe_allow_html=True)
        for i, txt in enumerate(page_texts):
            with st.expander(f"Page {i + 1}"):
                st.text_area(
                    label="",
                    value=txt if txt.strip() else "(No extractable text — page may be image-only)",
                    height=260,
                    key=f"raw_text_{i}",
                    label_visibility="collapsed",
                )