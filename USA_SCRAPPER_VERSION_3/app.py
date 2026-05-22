import io
import re

import pandas as pd
import streamlit as st

from scraper import LeadScraper, ScrapeConfig

st.set_page_config(
    page_title="Lead Scraper Pro",
    page_icon="🔎",
    layout="wide",
    initial_sidebar_state="expanded",
)

CUSTOM_CSS = """
<style>
.stApp {
    background:
        radial-gradient(circle at top left, rgba(56,189,248,0.16), transparent 28%),
        radial-gradient(circle at top right, rgba(34,197,94,0.12), transparent 24%),
        linear-gradient(180deg, #08111d 0%, #0a1322 52%, #0d1726 100%);
    color: #e5e7eb;
}
.block-container {
    padding-top: 1.4rem;
    padding-bottom: 2rem;
    max-width: 1400px;
}
[data-testid="stSidebar"] {
    background: #0b1423;
    border-right: 1px solid rgba(255,255,255,0.08);
}
h1, h2, h3, h4, p, label, span, div {
    font-family: "Segoe UI", Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, sans-serif;
}
.stButton > button, .stDownloadButton > button {
    background: #0ea5e9;
    color: white;
    border: 1px solid rgba(255,255,255,0.08);
    border-radius: 14px;
    padding: 0.72rem 1rem;
    font-weight: 700;
    transition: transform 0.15s ease, background 0.15s ease, box-shadow 0.15s ease;
    box-shadow: 0 12px 28px rgba(14,165,233,0.18);
}
.stButton > button:hover, .stDownloadButton > button:hover {
    background: #0284c7;
    transform: translateY(-1px);
}
.stButton > button:focus, .stDownloadButton > button:focus {
    outline: none;
}
.stButton > button[kind="secondary"] {
    background: #243447;
    box-shadow: none;
}
.stButton > button[kind="secondary"]:hover {
    background: #334155;
}
.hero {
    padding: 1.2rem 1.2rem 1rem 1.2rem;
    border: 1px solid rgba(255,255,255,0.08);
    border-radius: 22px;
    background: rgba(15, 23, 42, 0.8);
    box-shadow: 0 18px 50px rgba(0,0,0,0.28);
    margin-bottom: 1rem;
}
.hero h1 {
    margin: 0;
    font-size: 2.1rem;
    letter-spacing: -0.03em;
    color: #fff;
}
.hero p {
    margin-top: 0.5rem;
    color: rgba(229,231,235,0.85);
    font-size: 0.98rem;
    line-height: 1.5;
}
.metric-card {
    padding: 1rem 1rem;
    border-radius: 18px;
    background: rgba(17,24,39,0.8);
    border: 1px solid rgba(255,255,255,0.08);
    box-shadow: 0 10px 30px rgba(0,0,0,0.2);
}
.metric-card:hover {
    border-color: rgba(56,189,248,0.25);
    transform: translateY(-1px);
}
.filter-card {
    padding: 1rem 1rem 0.8rem 1rem;
    border-radius: 18px;
    background: rgba(17,24,39,0.76);
    border: 1px solid rgba(255,255,255,0.08);
    box-shadow: 0 10px 30px rgba(0,0,0,0.18);
    margin-bottom: 1rem;
}
.filter-title {
    font-size: 0.92rem;
    font-weight: 700;
    color: #fff;
    margin-bottom: 0.2rem;
}
.filter-subtitle {
    color: rgba(229,231,235,0.7);
    font-size: 0.84rem;
    margin-bottom: 0.75rem;
}
.metric-label {
    color: rgba(229,231,235,0.7);
    font-size: 0.82rem;
    text-transform: uppercase;
    letter-spacing: 0.08em;
}
.metric-value {
    font-size: 1.55rem;
    font-weight: 700;
    color: white;
    margin-top: 0.35rem;
}
.stDataFrame {
    border-radius: 16px;
    overflow: hidden;
}
.hero-badges {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
    margin-top: 0.85rem;
}
.badge {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    padding: 0.36rem 0.7rem;
    border-radius: 999px;
    background: rgba(37,99,235,0.18);
    color: #dbeafe;
    font-size: 0.8rem;
    border: 1px solid rgba(96,165,250,0.18);
}
.muted {
    color: rgba(229,231,235,0.72);
}
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

USA_STATES = [
    "Alabama", "Alaska", "Arizona", "Arkansas", "California", "Colorado", "Connecticut", "Delaware",
    "Florida", "Georgia", "Hawaii", "Idaho", "Illinois", "Indiana", "Iowa", "Kansas", "Kentucky",
    "Louisiana", "Maine", "Maryland", "Massachusetts", "Michigan", "Minnesota", "Mississippi", "Missouri",
    "Montana", "Nebraska", "Nevada", "New Hampshire", "New Jersey", "New Mexico", "New York",
    "North Carolina", "North Dakota", "Ohio", "Oklahoma", "Oregon", "Pennsylvania", "Rhode Island",
    "South Carolina", "South Dakota", "Tennessee", "Texas", "Utah", "Vermont", "Virginia", "Washington",
    "West Virginia", "Wisconsin", "Wyoming", "District of Columbia",
]

CANADA_PROVINCES = [
    "Alberta", "British Columbia", "Manitoba", "New Brunswick", "Newfoundland and Labrador",
    "Northwest Territories", "Nova Scotia", "Nunavut", "Ontario", "Prince Edward Island", "Quebec",
    "Saskatchewan", "Yukon",
]

st.markdown(
    """
    <div class="hero">
        <h1>Lead Scraper Pro</h1>
        <p>
            Public-business lead discovery for USA and Canada using OpenStreetMap seed data plus website enrichment.
            It finds businesses, checks whether they have a website, and extracts public emails, phone numbers, and social links.
        </p>
        <div class="hero-badges">
            <span class="badge">Free public data</span>
            <span class="badge">Website enrichment</span>
            <span class="badge">CSV + Excel export</span>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.markdown("### Search setup")
    st.caption("Use a specific region and keyword for cleaner results.")
    country = st.selectbox("Country", ["USA", "Canada"], index=0)
    preset_options = USA_STATES if country == "USA" else CANADA_PROVINCES
    preset_region = st.selectbox("Region preset", ["Custom"] + preset_options)
    location = st.text_input("City / State / Province / Region", placeholder="Example: Texas, Toronto, California, Ontario")
    if preset_region != "Custom" and not location.strip():
        location = preset_region
    keyword = st.text_input("Business keyword / category", placeholder="Example: plumber, dentist, roofing, restaurant")
    max_results = st.slider("Max businesses to inspect", 10, 250, 50, 10)
    max_pages = st.slider("Max website pages per lead", 1, 4, 2, 1)
    timeout = st.slider("Timeout per website page (seconds)", 5, 25, 12, 1)
    respect_robots = st.checkbox("Respect robots.txt", value=True)
    min_emails = st.number_input("Minimum emails required", min_value=0, max_value=5, value=1, step=1)
    only_with_website = st.checkbox("Only leads that already have a website", value=False)
    run_btn = st.button("Start scraping", use_container_width=True)

    st.caption("Tip: best results come from a keyword plus a city/state/province.")

def metric(label: str, value: str):
    st.markdown(
        f"""
        <div class="metric-card">
            <div class="metric-label">{label}</div>
            <div class="metric-value">{value}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

col1, col2, col3, col4 = st.columns(4)
metric("Source", "OpenStreetMap + public websites")
with col2:
    metric("Target", "USA / Canada")
with col3:
    metric("Output", "CSV / Excel")
with col4:
    metric("Fields", "Email, phone, socials")

if run_btn:
    cfg = ScrapeConfig(
        country=country,
        location=location.strip() or None,
        keyword=keyword.strip() or None,
        max_results=max_results,
        max_pages=max_pages,
        timeout=timeout,
        respect_robots=respect_robots,
        min_emails=min_emails,
        only_with_website=only_with_website,
    )

    scraper = LeadScraper(cfg)

    status = st.status("Preparing search...", expanded=True)
    progress = st.progress(0, text="Starting job")
    results = []

    def update_progress(stage: str, percent: int):
        progress.progress(percent / 100.0, text=stage)
        status.write(stage)

    try:
        update_progress("Resolving location", 3)
        for idx, lead in enumerate(scraper.run(progress_callback=update_progress), start=1):
            results.append(lead)
            lead_percent = 40 + int(min(idx / max_results, 1.0) * 55)
            update_progress(f"Collected {idx} leads", lead_percent)
    finally:
        status.update(label="Scrape finished", state="complete")

    if not results:
        st.warning("No leads matched the current filters.")
        st.stop()

    df = pd.DataFrame(results)
    df = df.drop_duplicates(subset=[c for c in ["name", "website", "address"] if c in df.columns], keep="first")

    def normalize_cell(value):
        if isinstance(value, list):
            return ", ".join(map(str, value))
        return value

    df["name"] = df["name"].fillna("").astype(str)
    df["website"] = df.get("website", pd.Series(dtype=str)).apply(normalize_cell) if "website" in df.columns else ""
    df["emails_text"] = df.get("emails", pd.Series(dtype=object)).apply(normalize_cell) if "emails" in df.columns else ""
    df["phones_text"] = df.get("phones", pd.Series(dtype=object)).apply(normalize_cell) if "phones" in df.columns else ""
    df["socials_text"] = df.get("socials", pd.Series(dtype=object)).apply(normalize_cell) if "socials" in df.columns else ""

    st.markdown(
        """
        <div class="filter-card">
            <div class="filter-title">Filter and export view</div>
            <div class="filter-subtitle">Refine what you see and what gets exported. Dedupe is based on business name, website, and address.</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    filter_cols = st.columns([1, 1, 1, 1])
    with filter_cols[0]:
        dedupe_rows = st.checkbox("Dedupe rows", value=True)
    with filter_cols[1]:
        only_with_website_view = st.checkbox("Show only with website", value=False)
    with filter_cols[2]:
        only_with_email_view = st.checkbox("Show only with email", value=False)
    with filter_cols[3]:
        min_score_view = st.slider("Min score", 0, 100, 0, 5)

    search_text = st.text_input("Search results", placeholder="Filter by business name, city, region, or category")

    filtered_df = df.copy()
    if dedupe_rows:
        filtered_df = filtered_df.drop_duplicates(subset=[c for c in ["name", "website", "address"] if c in filtered_df.columns], keep="first")
    if only_with_website_view and "website" in filtered_df.columns:
        filtered_df = filtered_df[filtered_df["website"].astype(str).str.strip() != ""]
    if only_with_email_view and "emails" in filtered_df.columns:
        filtered_df = filtered_df[filtered_df["emails"].apply(lambda x: bool(x) if isinstance(x, list) else str(x).strip() != "")]
    if "lead_score" in filtered_df.columns:
        filtered_df = filtered_df[filtered_df["lead_score"].fillna(0) >= min_score_view]
    if search_text.strip():
        q = re.escape(search_text.strip().lower())
        mask = pd.Series(False, index=filtered_df.index)
        for col in ["name", "category", "city", "region", "address", "country"]:
            if col in filtered_df.columns:
                mask = mask | filtered_df[col].fillna("").astype(str).str.lower().str.contains(q, regex=True)
        filtered_df = filtered_df[mask]

    filtered_df = filtered_df.sort_values(by=["lead_score", "name"], ascending=[False, True]).reset_index(drop=True)

    st.success(f"Found {len(filtered_df)} leads after filtering")

    export_cols = [
        "name", "category", "address", "city", "region", "postcode", "country",
        "website", "has_website", "emails", "phones", "socials", "lead_score", "source"
    ]
    export_df = filtered_df[[c for c in export_cols if c in filtered_df.columns]].copy()

    csv_bytes = export_df.to_csv(index=False).encode("utf-8")
    xlsx_buffer = io.BytesIO()
    with pd.ExcelWriter(xlsx_buffer, engine="openpyxl") as writer:
        export_df.to_excel(writer, index=False, sheet_name="Leads")
    xlsx_buffer.seek(0)

    top = st.columns(4)
    with top[0]:
        metric("Leads", str(len(filtered_df)))
    with top[1]:
        metric("With website", str(int(filtered_df["has_website"].fillna(False).sum())))
    with top[2]:
        metric("With email", str(int(filtered_df["emails"].fillna("").astype(str).str.len().gt(2).sum())))
    with top[3]:
        metric("Avg score", f'{filtered_df["lead_score"].mean():.1f}')

    st.download_button("Download CSV", csv_bytes, "lead_scraper_results.csv", "text/csv", use_container_width=True)
    st.download_button(
        "Download Excel",
        xlsx_buffer.getvalue(),
        "lead_scraper_results.xlsx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True,
    )

    st.subheader("Results")
    st.caption("Businesses with websites are enriched from public pages where available.")
    display_df = filtered_df.copy()
    for col in ["emails", "phones", "socials"]:
        if col in display_df.columns:
            display_df[col] = display_df[col].apply(lambda x: ", ".join(x) if isinstance(x, list) else x)
    st.dataframe(
        display_df,
        use_container_width=True,
        hide_index=True,
        column_config={
            "website": st.column_config.LinkColumn("Website"),
            "source": st.column_config.LinkColumn("Source"),
        },
    )

    st.subheader("Lead details")
    for i, row in filtered_df.head(25).iterrows():
        with st.expander(f"{row.get('name', 'Business')} — score {row.get('lead_score', 0)}"):
            st.write({
                "category": row.get("category"),
                "address": row.get("address"),
                "city": row.get("city"),
                "region": row.get("region"),
                "postcode": row.get("postcode"),
                "country": row.get("country"),
                "website": row.get("website"),
                "emails": row.get("emails"),
                "phones": row.get("phones"),
                "socials": row.get("socials"),
                "source": row.get("source"),
                "raw_tags": row.get("raw_tags"),
            })
else:
    st.info("Set your filters in the sidebar, then start scraping.")
    st.markdown(
        """
        <span class="muted">Use a specific keyword plus a location for best quality. Example: plumber + Ontario, or dentist + Texas.</span>
        """,
        unsafe_allow_html=True,
    )
