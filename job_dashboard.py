"""
AI Jobs Dashboard  –  Neon Cloud DB Edition
--------------------------------------------
Streamlit dashboard connected to a Neon PostgreSQL cloud database.
Deploy on Streamlit Community Cloud with secrets configured in the dashboard.

Secrets format (Streamlit Cloud → App Settings → Secrets):
    [neon]
    url = "postgresql://user:password@host.neon.tech/dbname?sslmode=require"
"""

from __future__ import annotations
import re
import pandas as pd
import streamlit as st

try:
    import plotly.express as px
    import plotly.graph_objects as go
except ModuleNotFoundError:
    st.error("Install plotly: `pip install plotly`")
    st.stop()

try:
    from sqlalchemy import create_engine, text
except ModuleNotFoundError:
    st.error("Install sqlalchemy: `pip install sqlalchemy psycopg2-binary`")
    st.stop()

# ─────────────────────────────────────────────────────────────
# PAGE CONFIG
# ─────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Job Market Dashboard",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─────────────────────────────────────────────────────────────
# DESIGN TOKENS
# ─────────────────────────────────────────────────────────────
INDIGO   = "#5B6EF5"
TEAL     = "#00C9A7"
ROSE     = "#FF5E84"
AMBER    = "#FFAB40"
PURPLE   = "#9B72F5"
NAVY     = "#0B0F1A"
SURFACE  = "#111827"
SURFACE2 = "#1A2232"
BORDER   = "#1F2D42"
MUTED    = "#4B607A"
TEXT     = "#E6EDF6"
SUBTEXT  = "#7A90A8"

PALETTE = [INDIGO, TEAL, ROSE, AMBER, PURPLE,
           "#38BDF8", "#FB923C", "#34D399", "#F472B6", "#A3E635",
           "#60A5FA", "#FBBF24"]

def hex_to_rgba(hex_color: str, alpha: float = 1.0) -> str:
    """Convert a #RRGGBB hex string to rgba() — compatible with all Plotly versions."""
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r},{g},{b},{alpha})"

CHART_LAYOUT = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(family="'DM Sans', 'Inter', Arial, sans-serif", color=TEXT, size=12),
    margin=dict(l=8, r=8, t=44, b=8),
    hoverlabel=dict(bgcolor=SURFACE2, font_color=TEXT, font_size=13,
                    bordercolor=BORDER),
)

# ─────────────────────────────────────────────────────────────
# GLOBAL CSS
# ─────────────────────────────────────────────────────────────
st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=DM+Mono:wght@400;500&display=swap');

/* ── Reset & base ── */
*, *::before, *::after {{ box-sizing: border-box; }}

[data-testid="stAppViewContainer"] {{
    background: {NAVY};
    font-family: 'DM Sans', sans-serif;
}}
[data-testid="stHeader"] {{ background: transparent !important; }}

/* ── Sidebar ── */
[data-testid="stSidebar"] {{
    background: {SURFACE} !important;
    border-right: 1px solid {BORDER};
}}
[data-testid="stSidebar"] * {{ font-family: 'DM Sans', sans-serif !important; }}
[data-testid="stSidebar"] label {{ color: {SUBTEXT} !important; font-size: 0.8rem !important; font-weight: 600 !important; letter-spacing: 0.06em !important; text-transform: uppercase; }}

/* ── Hero banner ── */
.hero-wrap {{
    background: linear-gradient(135deg, {SURFACE} 0%, #0d1729 100%);
    border: 1px solid {BORDER};
    border-radius: 20px;
    padding: 36px 40px 32px;
    margin-bottom: 28px;
    position: relative;
    overflow: hidden;
}}
.hero-wrap::before {{
    content: '';
    position: absolute;
    top: -60px; right: -60px;
    width: 260px; height: 260px;
    background: radial-gradient(circle, {INDIGO}22 0%, transparent 70%);
    pointer-events: none;
}}
.hero-wrap::after {{
    content: '';
    position: absolute;
    bottom: -40px; left: 40px;
    width: 180px; height: 180px;
    background: radial-gradient(circle, {TEAL}18 0%, transparent 70%);
    pointer-events: none;
}}
.hero-eyebrow {{
    font-size: 0.72rem;
    font-weight: 700;
    letter-spacing: 0.18em;
    text-transform: uppercase;
    color: {TEAL};
    margin-bottom: 10px;
}}
.hero-title {{
    font-size: 2.5rem;
    font-weight: 800;
    line-height: 1.08;
    color: {TEXT};
    margin-bottom: 10px;
}}
.hero-title span {{
    background: linear-gradient(90deg, {INDIGO}, {TEAL});
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
}}
.hero-sub {{
    color: {SUBTEXT};
    font-size: 0.92rem;
    max-width: 520px;
    line-height: 1.6;
}}
.hero-pill {{
    display: inline-flex;
    align-items: center;
    gap: 6px;
    background: {TEAL}18;
    border: 1px solid {TEAL}44;
    color: {TEAL};
    border-radius: 20px;
    padding: 4px 14px;
    font-size: 0.72rem;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    margin-top: 18px;
}}

/* ── KPI cards ── */
.kpi-grid {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 14px;
    margin-bottom: 28px;
}}
.kpi-card {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 16px;
    padding: 20px 22px;
    position: relative;
    overflow: hidden;
    transition: border-color 0.2s, transform 0.2s;
}}
.kpi-card:hover {{
    border-color: {INDIGO}66;
    transform: translateY(-2px);
}}
.kpi-card::before {{
    content: '';
    position: absolute;
    top: 0; left: 0; right: 0;
    height: 2px;
    background: var(--accent, {INDIGO});
    border-radius: 16px 16px 0 0;
}}
.kpi-icon {{
    font-size: 1.4rem;
    margin-bottom: 10px;
    display: block;
}}
.kpi-label {{
    font-size: 0.7rem;
    font-weight: 700;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: {SUBTEXT};
    margin-bottom: 6px;
}}
.kpi-value {{
    font-size: 2.1rem;
    font-weight: 800;
    color: {TEXT};
    line-height: 1;
    font-variant-numeric: tabular-nums;
}}
.kpi-sub {{
    font-size: 0.72rem;
    color: {MUTED};
    margin-top: 5px;
}}

/* ── Section labels ── */
.section-label {{
    display: flex;
    align-items: center;
    gap: 10px;
    margin: 24px 0 14px;
}}
.section-label-text {{
    font-size: 0.7rem;
    font-weight: 700;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    color: {SUBTEXT};
}}
.section-label-line {{
    flex: 1;
    height: 1px;
    background: {BORDER};
}}

/* ── Chart cards ── */
.chart-card {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 16px;
    padding: 20px;
    margin-bottom: 2px;
}}

/* ── Filter count bubble ── */
.filter-count {{
    background: linear-gradient(135deg, {SURFACE2}, {NAVY});
    border: 1px solid {INDIGO}44;
    border-radius: 14px;
    padding: 18px;
    text-align: center;
    margin-top: 20px;
}}
.filter-count-num {{
    font-size: 2rem;
    font-weight: 800;
    background: linear-gradient(90deg, {INDIGO}, {TEAL});
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
    display: block;
    line-height: 1;
}}
.filter-count-label {{
    color: {SUBTEXT};
    font-size: 0.75rem;
    margin-top: 4px;
}}

/* ── Connection status ── */
.conn-ok  {{ background: {TEAL}18; border: 1px solid {TEAL}44; color: {TEAL}; border-radius: 10px; padding: 10px 16px; font-size: 0.8rem; font-weight: 600; }}
.conn-err {{ background: {ROSE}18; border: 1px solid {ROSE}44; color: {ROSE}; border-radius: 10px; padding: 10px 16px; font-size: 0.8rem; font-weight: 600; }}

/* ── Download button ── */
.stDownloadButton > button {{
    background: linear-gradient(90deg, {INDIGO}, {PURPLE}) !important;
    color: white !important;
    border: none !important;
    border-radius: 10px !important;
    padding: 10px 22px !important;
    font-weight: 700 !important;
    font-family: 'DM Sans', sans-serif !important;
    transition: opacity 0.2s !important;
}}
.stDownloadButton > button:hover {{ opacity: 0.82 !important; }}

/* ── Dataframe ── */
[data-testid="stDataFrame"] {{
    border-radius: 14px !important;
    overflow: hidden;
    border: 1px solid {BORDER} !important;
}}

/* ── Sidebar dividers ── */
.sidebar-divider {{
    height: 1px;
    background: {BORDER};
    margin: 14px 0;
}}

/* ── No-data state ── */
.empty-state {{
    background: {SURFACE};
    border: 1px dashed {BORDER};
    border-radius: 16px;
    padding: 48px;
    text-align: center;
    color: {SUBTEXT};
}}
</style>
""", unsafe_allow_html=True)

# ─────────────────────────────────────────────────────────────
# DB CONNECTION  (Neon via st.secrets)
# ─────────────────────────────────────────────────────────────
TABLE_NAME = "germany_jobs"   # ← change if your table is named differently

IT_KEYWORDS = [
    "Python", "Java", "JavaScript", "TypeScript", "React", "Angular", "Vue",
    "Node", "DevOps", "Cloud", "AWS", "Azure", "SQL", "Docker", "Kubernetes",
    "Data Scientist", "Data Engineer", "Data Analyst", "Backend", "Frontend",
    "Fullstack", "Security", "Machine Learning", "AI", "SAP",
    "Software Engineer", "Developer", "Network", "Consultant",
]

@st.cache_resource(show_spinner=False)
def get_engine():
    url = st.secrets["neon"]["url"]
    return create_engine(url, pool_pre_ping=True)

@st.cache_data(ttl=300, show_spinner="Fetching jobs from Neon…")
def load_data() -> pd.DataFrame:
    engine = get_engine()
    with engine.connect() as conn:
        df = pd.read_sql(text(f"SELECT * FROM {TABLE_NAME}"), conn)
    return df

# ─────────────────────────────────────────────────────────────
# HERO
# ─────────────────────────────────────────────────────────────
st.markdown(f"""
<div class="hero-wrap">
  <div class="hero-eyebrow">🤖 Tech Talent Intelligence</div>
  <div class="hero-title"><span>Job Market</span><br>Dashboard</div>
  <div class="hero-sub">
    Explore salary trends, role distributions, experience levels, and hiring patterns
    across the tech industry — powered by live data from your Neon database.
  </div>
  <div class="hero-pill">⚡ Live · Neon PostgreSQL</div>
</div>
""", unsafe_allow_html=True)

# ─────────────────────────────────────────────────────────────
# LOAD DATA
# ─────────────────────────────────────────────────────────────
try:
    df_raw = load_data()
    st.markdown(f'<div class="conn-ok">✅ Connected to Neon · {len(df_raw):,} rows loaded</div>', unsafe_allow_html=True)
    st.markdown("<div style='margin:12px 0'></div>", unsafe_allow_html=True)
except Exception as e:
    st.markdown(f'<div class="conn-err">⚠️ Could not connect to Neon database: {e}</div>', unsafe_allow_html=True)
    st.markdown("""
    <div style='margin-top:16px; color:#7A90A8; font-size:0.85rem; line-height:1.8;'>
    <b style='color:#E6EDF6;'>To connect your Neon database:</b><br>
    1. Go to <b>Streamlit Cloud → Your App → Settings → Secrets</b><br>
    2. Add the following secret:<br>
    <pre style='background:#111827;border:1px solid #1F2D42;border-radius:8px;padding:12px;margin-top:8px;font-size:0.8rem;'>[neon]
url = "postgresql://user:password@host.neon.tech/dbname?sslmode=require"</pre>
    3. Get your connection string from <b>console.neon.tech → Connection Details</b>
    </div>
    """, unsafe_allow_html=True)
    st.stop()

# ─────────────────────────────────────────────────────────────
# DETECT COLUMNS  (flexible schema support)
# ─────────────────────────────────────────────────────────────
cols = set(df_raw.columns.str.lower())

# Map common column name variants
col_map = {}
for c in df_raw.columns:
    cl = c.lower()
    if cl in ("job_title", "title", "jobtitle"):         col_map["title"] = c
    if cl in ("company_name", "company"):                col_map["company"] = c
    if cl in ("salary_usd", "salary", "salary_amount"):  col_map["salary"] = c
    if cl in ("experience_level", "experience", "exp"):  col_map["experience"] = c
    if cl in ("employment_type", "job_type", "type"):    col_map["emp_type"] = c
    if cl in ("company_location", "location", "country"):col_map["location"] = c
    if cl in ("company_size", "size"):                   col_map["size"] = c
    if cl in ("remote_ratio", "remote"):                 col_map["remote"] = c
    if cl in ("industry",):                              col_map["industry"] = c
    if cl in ("posting_date", "date", "posted_date"):    col_map["date"] = c
    if cl in ("job_title", "title"):                     col_map["title"] = c

df = df_raw.copy()

# ─────────────────────────────────────────────────────────────
# SIDEBAR FILTERS
# ─────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown(f"<div style='font-size:1.05rem;font-weight:800;color:{TEXT};margin-bottom:4px;'>🔍 Filters</div>", unsafe_allow_html=True)
    st.markdown(f"<div class='sidebar-divider'></div>", unsafe_allow_html=True)

    if "experience" in col_map:
        exp_col = col_map["experience"]
        exp_opts = sorted(df[exp_col].dropna().unique().tolist())
        sel_exp = st.multiselect("Experience Level", exp_opts, default=exp_opts)
    else:
        sel_exp = None

    if "emp_type" in col_map:
        et_col = col_map["emp_type"]
        et_opts = sorted(df[et_col].dropna().unique().tolist())
        sel_et = st.multiselect("Employment Type", et_opts, default=et_opts)
    else:
        sel_et = None

    if "location" in col_map:
        loc_col = col_map["location"]
        loc_opts = sorted(df[loc_col].dropna().unique().tolist())
        sel_loc = st.multiselect("Country / Location", loc_opts, default=loc_opts)
    else:
        sel_loc = None

    if "size" in col_map:
        size_col = col_map["size"]
        size_opts = sorted(df[size_col].dropna().unique().tolist())
        sel_size = st.multiselect("Company Size", size_opts, default=size_opts)
    else:
        sel_size = None

    if "remote" in col_map:
        rem_col = col_map["remote"]
        remote_mode = st.select_slider("Remote Ratio", options=["Any", "On-site (0%)", "Hybrid (50%)", "Remote (100%)"], value="Any")
    else:
        remote_mode = "Any"

    if "salary" in col_map:
        sal_col = col_map["salary"]
        sal_min = int(df[sal_col].min())
        sal_max = int(df[sal_col].max())
        sal_range = st.slider("Salary (USD)", sal_min, sal_max, (sal_min, sal_max), step=5000,
                              format="$%d")
    else:
        sal_range = None

    st.markdown(f"<div class='sidebar-divider'></div>", unsafe_allow_html=True)
    top_n = st.slider("Top N for charts", 5, 25, 12)

# ── Apply filters ─────────────────────────────────────────────
filtered = df.copy()

if sel_exp and "experience" in col_map:
    filtered = filtered[filtered[col_map["experience"]].isin(sel_exp)]
if sel_et and "emp_type" in col_map:
    filtered = filtered[filtered[col_map["emp_type"]].isin(sel_et)]
if sel_loc and "location" in col_map:
    filtered = filtered[filtered[col_map["location"]].isin(sel_loc)]
if sel_size and "size" in col_map:
    filtered = filtered[filtered[col_map["size"]].isin(sel_size)]
if remote_mode != "Any" and "remote" in col_map:
    ratio_map = {"On-site (0%)": 0, "Hybrid (50%)": 50, "Remote (100%)": 100}
    filtered = filtered[filtered[col_map["remote"]] == ratio_map[remote_mode]]
if sal_range and "salary" in col_map:
    filtered = filtered[
        (filtered[col_map["salary"]] >= sal_range[0]) &
        (filtered[col_map["salary"]] <= sal_range[1])
    ]

with st.sidebar:
    st.markdown(f"""
    <div class="filter-count">
        <span class="filter-count-num">{len(filtered):,}</span>
        <div class="filter-count-label">jobs match · of {len(df):,} total</div>
    </div>
    """, unsafe_allow_html=True)

if filtered.empty:
    st.markdown('<div class="empty-state"><div style="font-size:2.5rem;margin-bottom:10px;">🔍</div><div>No jobs match the current filters.</div></div>', unsafe_allow_html=True)
    st.stop()

# ─────────────────────────────────────────────────────────────
# KPI CARDS
# ─────────────────────────────────────────────────────────────
avg_sal = f"${int(filtered[col_map['salary']].mean()):,}" if "salary" in col_map else "—"
top_loc = filtered[col_map["location"]].mode()[0] if "location" in col_map and not filtered.empty else "—"
remote_pct = f"{(filtered[col_map['remote']] == 100).mean()*100:.0f}%" if "remote" in col_map else "—"
unique_co = f"{filtered[col_map['company']].nunique():,}" if "company" in col_map else "—"

kpi_data = [
    ("🎯", "Total Roles",      f"{len(filtered):,}",  f"of {len(df):,} loaded",    INDIGO),
    ("💰", "Avg Salary USD",   avg_sal,                "across filtered roles",     TEAL),
    ("🏢", "Companies Hiring", unique_co,              "unique employers",           ROSE),
    ("📍", "Top Location",     top_loc,                "most job postings",         AMBER),
]

st.markdown('<div class="kpi-grid">', unsafe_allow_html=True)
for icon, label, val, sub, accent in kpi_data:
    st.markdown(f"""
    <div class="kpi-card" style="--accent:{accent}">
        <span class="kpi-icon">{icon}</span>
        <div class="kpi-label">{label}</div>
        <div class="kpi-value">{val}</div>
        <div class="kpi-sub">{sub}</div>
    </div>
    """, unsafe_allow_html=True)
st.markdown('</div>', unsafe_allow_html=True)

# ─────────────────────────────────────────────────────────────
# SECTION HELPER
# ─────────────────────────────────────────────────────────────
def section(label: str):
    st.markdown(f"""
    <div class="section-label">
        <div class="section-label-text">{label}</div>
        <div class="section-label-line"></div>
    </div>
    """, unsafe_allow_html=True)

def vbar(series, title, color_seq=None, top_n=top_n):
    vc = series.value_counts().head(top_n).reset_index()
    vc.columns = ["label", "count"]
    colors = color_seq or PALETTE
    fig = go.Figure(go.Bar(
        x=vc["label"], y=vc["count"],
        marker=dict(color=[colors[i % len(colors)] for i in range(len(vc))],
                    cornerradius=7, line=dict(color="rgba(255,255,255,0.06)", width=1)),
        text=vc["count"], textposition="outside",
        textfont=dict(color=TEXT, size=11),
        hovertemplate="<b>%{x}</b><br>%{y:,} roles<extra></extra>",
    ))
    fig.update_layout(**CHART_LAYOUT, height=340,
        title=dict(text=title, font=dict(color=TEXT, size=14), x=0, pad=dict(b=8)),
        xaxis=dict(showgrid=False, tickfont=dict(color=SUBTEXT), tickangle=-30),
        yaxis=dict(showgrid=True, gridcolor=BORDER, tickfont=dict(color=SUBTEXT)),
    )
    return fig

# ─────────────────────────────────────────────────────────────
# ROW 1 — Experience & Employment Type
# ─────────────────────────────────────────────────────────────
section("Role Distribution")
c1, c2 = st.columns(2)

with c1:
    if "experience" in col_map:
        fig = vbar(filtered[col_map["experience"]], "Experience Levels",
                   [INDIGO, TEAL, ROSE, AMBER, PURPLE])
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No experience_level column found.")

with c2:
    if "emp_type" in col_map:
        et_counts = filtered[col_map["emp_type"]].value_counts().reset_index()
        et_counts.columns = ["type", "count"]
        fig = go.Figure(go.Pie(
            labels=et_counts["type"], values=et_counts["count"],
            hole=0.52,
            marker=dict(colors=PALETTE, line=dict(color=NAVY, width=3)),
            textinfo="label+percent",
            textfont=dict(color=TEXT, size=12),
            pull=[0.03]*len(et_counts),
            hovertemplate="<b>%{label}</b><br>%{value:,} roles (%{percent})<extra></extra>",
        ))
        fig.update_layout(**CHART_LAYOUT, height=340,
            title=dict(text="Employment Type", font=dict(color=TEXT, size=14), x=0),
            legend=dict(font=dict(color=SUBTEXT), bgcolor="rgba(0,0,0,0)", orientation="h", y=-0.15),
        )
        st.plotly_chart(fig, use_container_width=True)

# ─────────────────────────────────────────────────────────────
# ROW 2 — Salary Distribution
# ─────────────────────────────────────────────────────────────
if "salary" in col_map:
    section("Salary Insights")
    c1, c2 = st.columns([1.6, 1])

    with c1:
        fig = go.Figure()
        if "experience" in col_map:
            for i, exp in enumerate(filtered[col_map["experience"]].dropna().unique()):
                subset = filtered[filtered[col_map["experience"]] == exp][col_map["salary"]]
                fig.add_trace(go.Box(
                    y=subset, name=exp,
                    marker_color=PALETTE[i % len(PALETTE)],
                    line_color=PALETTE[i % len(PALETTE)],
                    fillcolor=hex_to_rgba(PALETTE[i % len(PALETTE)], 0.2),
                    boxmean=True,
                    hovertemplate=f"<b>{exp}</b><br>Salary: $%{{y:,}}<extra></extra>",
                ))
            title = "Salary by Experience Level"
        else:
            fig.add_trace(go.Histogram(
                x=filtered[col_map["salary"]], nbinsx=30,
                marker=dict(color=INDIGO, opacity=0.85, line=dict(color=NAVY, width=0.5)),
                hovertemplate="$%{x:,}<br>Count: %{y}<extra></extra>",
            ))
            title = "Salary Distribution"
        fig.update_layout(**CHART_LAYOUT, height=360,
            title=dict(text=title, font=dict(color=TEXT, size=14), x=0),
            yaxis=dict(showgrid=True, gridcolor=BORDER, tickfont=dict(color=SUBTEXT),
                       tickprefix="$", tickformat=","),
            xaxis=dict(showgrid=False, tickfont=dict(color=SUBTEXT)),
            legend=dict(font=dict(color=SUBTEXT), bgcolor="rgba(0,0,0,0)"),
            showlegend="experience" in col_map,
        )
        st.plotly_chart(fig, use_container_width=True)

    with c2:
        if "location" in col_map:
            sal_loc = (filtered.groupby(col_map["location"])[col_map["salary"]]
                       .mean().sort_values(ascending=False).head(10).reset_index())
            sal_loc.columns = ["location", "avg_salary"]
            fig = go.Figure(go.Bar(
                x=sal_loc["avg_salary"], y=sal_loc["location"],
                orientation="h",
                marker=dict(
                    color=sal_loc["avg_salary"],
                    colorscale=[[0, INDIGO], [0.5, PURPLE], [1, TEAL]],
                    cornerradius=6,
                    line=dict(color="rgba(255,255,255,0.06)", width=1),
                ),
                text=[f"${v:,.0f}" for v in sal_loc["avg_salary"]],
                textposition="outside",
                textfont=dict(color=TEXT, size=10),
                hovertemplate="<b>%{y}</b><br>Avg: $%{x:,.0f}<extra></extra>",
            ))
            fig.update_layout(**CHART_LAYOUT, height=360,
                title=dict(text="Avg Salary by Country", font=dict(color=TEXT, size=14), x=0),
                xaxis=dict(showgrid=True, gridcolor=BORDER, tickprefix="$",
                           tickformat=",", tickfont=dict(color=SUBTEXT)),
                yaxis=dict(showgrid=False, tickfont=dict(color=TEXT, size=10)),
            )
            st.plotly_chart(fig, use_container_width=True)

# ─────────────────────────────────────────────────────────────
# ROW 3 — Location & Company Size
# ─────────────────────────────────────────────────────────────
section("Geography & Company Profile")
c1, c2 = st.columns(2)

with c1:
    if "location" in col_map:
        lc = filtered[col_map["location"]].value_counts().head(top_n).reset_index()
        lc.columns = ["loc", "count"]
        lc = lc.sort_values("count")
        fig = go.Figure(go.Bar(
            x=lc["count"], y=lc["loc"], orientation="h",
            marker=dict(
                color=[PALETTE[i % len(PALETTE)] for i in range(len(lc))],
                cornerradius=6,
                line=dict(color="rgba(255,255,255,0.06)", width=1),
            ),
            text=lc["count"], textposition="outside",
            textfont=dict(color=TEXT, size=11),
            hovertemplate="<b>%{y}</b><br>%{x:,} roles<extra></extra>",
        ))
        fig.update_layout(**CHART_LAYOUT, height=380,
            title=dict(text=f"Top {top_n} Countries", font=dict(color=TEXT, size=14), x=0),
            xaxis=dict(showgrid=True, gridcolor=BORDER, tickfont=dict(color=SUBTEXT)),
            yaxis=dict(showgrid=False, tickfont=dict(color=TEXT, size=11)),
        )
        st.plotly_chart(fig, use_container_width=True)

with c2:
    if "size" in col_map:
        fig = vbar(filtered[col_map["size"]], "Jobs by Company Size",
                   [ROSE, AMBER, TEAL, INDIGO, PURPLE])
        fig.update_layout(height=380)
        st.plotly_chart(fig, use_container_width=True)
    elif "industry" in col_map:
        fig = vbar(filtered[col_map["industry"]], f"Top {top_n} Industries",
                   [ROSE, AMBER, TEAL, INDIGO, PURPLE])
        fig.update_layout(height=380)
        st.plotly_chart(fig, use_container_width=True)

# ─────────────────────────────────────────────────────────────
# ROW 4 — Remote Ratio & Industry / Keywords
# ─────────────────────────────────────────────────────────────
section("Remote Work & Skills Radar")
c1, c2 = st.columns([1, 1.2])

with c1:
    if "remote" in col_map:
        remote_counts = filtered[col_map["remote"]].value_counts().reset_index()
        remote_counts.columns = ["ratio", "count"]
        remote_counts["label"] = remote_counts["ratio"].map(
            {0: "On-site (0%)", 50: "Hybrid (50%)", 100: "Fully Remote (100%)"}
        ).fillna(remote_counts["ratio"].astype(str) + "%")
        fig = go.Figure(go.Pie(
            labels=remote_counts["label"], values=remote_counts["count"],
            hole=0.58,
            marker=dict(colors=[INDIGO, AMBER, TEAL], line=dict(color=NAVY, width=3)),
            textinfo="percent+label",
            textfont=dict(color=TEXT, size=11),
            hovertemplate="<b>%{label}</b><br>%{value:,} roles<extra></extra>",
        ))
        fully_remote_pct = f"{(filtered[col_map['remote']] == 100).mean()*100:.0f}%"
        fig.update_layout(**CHART_LAYOUT, height=340,
            title=dict(text="Remote Work Distribution", font=dict(color=TEXT, size=14), x=0),
            legend=dict(font=dict(color=SUBTEXT), bgcolor="rgba(0,0,0,0)", orientation="h", y=-0.12),
            annotations=[dict(
                text=f"<b>{fully_remote_pct}</b><br><span style='font-size:10px'>remote</span>",
                x=0.5, y=0.5, font=dict(size=17, color=TEAL), showarrow=False
            )],
        )
        st.plotly_chart(fig, use_container_width=True)

with c2:
    if "title" in col_map:
        titles = filtered[col_map["title"]].fillna("")
        kw_counts = {}
        for kw in IT_KEYWORDS:
            n = int(titles.str.contains(re.escape(kw), case=False).sum())
            if n > 0:
                kw_counts[kw] = n
        kw_df = pd.Series(kw_counts).sort_values(ascending=False).head(top_n).reset_index()
        kw_df.columns = ["keyword", "count"]
        kw_sorted = kw_df.sort_values("count")
        n = len(kw_sorted)

        def lerp_color(c1, c2, t):
            r1,g1,b1 = int(c1[1:3],16), int(c1[3:5],16), int(c1[5:7],16)
            r2,g2,b2 = int(c2[1:3],16), int(c2[3:5],16), int(c2[5:7],16)
            return f"rgb({int(r1+(r2-r1)*t)},{int(g1+(g2-g1)*t)},{int(b1+(b2-b1)*t)})"

        grad = [lerp_color(INDIGO, TEAL, i/max(n-1,1)) for i in range(n)]

        fig = go.Figure(go.Bar(
            x=kw_sorted["count"], y=kw_sorted["keyword"],
            orientation="h",
            marker=dict(color=grad, cornerradius=6,
                        line=dict(color="rgba(255,255,255,0.06)", width=1)),
            text=kw_sorted["count"], textposition="outside",
            textfont=dict(color=TEXT, size=11),
            hovertemplate="<b>%{y}</b><br>%{x:,} job titles<extra></extra>",
        ))
        fig.update_layout(**CHART_LAYOUT, height=max(340, n * 26),
            title=dict(text="Tech Keyword Frequency", font=dict(color=TEXT, size=14), x=0),
            xaxis=dict(showgrid=True, gridcolor=BORDER, tickfont=dict(color=SUBTEXT)),
            yaxis=dict(showgrid=False, tickfont=dict(color=TEXT, size=11)),
        )
        st.plotly_chart(fig, use_container_width=True)

# ─────────────────────────────────────────────────────────────
# ROW 5 — Treemap
# ─────────────────────────────────────────────────────────────
if "location" in col_map and "experience" in col_map and "company" in col_map:
    section("Company Landscape")
    treemap_df = (
        filtered.groupby([col_map["location"], col_map["company"]])
        .size().reset_index(name="count")
        .sort_values("count", ascending=False).head(50)
    )
    fig = px.treemap(
        treemap_df,
        path=[col_map["location"], col_map["company"]],
        values="count",
        color="count",
        color_continuous_scale=[[0, INDIGO], [0.5, PURPLE], [1, TEAL]],
        title="Company Landscape by Country (top 50)",
    )
    fig.update_traces(
        hovertemplate="<b>%{label}</b><br>%{value:,} roles<extra></extra>",
        textfont=dict(color="white", size=12),
        root_color="rgba(0,0,0,0)",
    )
    fig.update_layout(**CHART_LAYOUT, height=420,
        title=dict(text="Company Landscape by Country (top 50)",
                   font=dict(color=TEXT, size=14), x=0),
        coloraxis_showscale=False,
    )
    st.plotly_chart(fig, use_container_width=True)

# ─────────────────────────────────────────────────────────────
# DATA TABLE
# ─────────────────────────────────────────────────────────────
section("Browse Jobs")

display_cols = [c for c in df_raw.columns if c in filtered.columns]
display_df = filtered[display_cols].sort_values(
    col_map.get("salary", display_cols[0]), ascending=False
) if "salary" in col_map else filtered[display_cols]

col_cfg = {}
if "salary" in col_map:
    col_cfg[col_map["salary"]] = st.column_config.NumberColumn("Salary (USD)", format="$%d")

try:
    st.dataframe(display_df.head(500), use_container_width=True,
                 hide_index=True, column_config=col_cfg)
except Exception:
    st.dataframe(display_df.head(500), use_container_width=True)

st.caption(f"Showing up to 500 of {len(filtered):,} filtered rows.")

dl_col, _ = st.columns([1, 3])
with dl_col:
    st.download_button(
        label="⬇️  Download filtered CSV",
        data=display_df.to_csv(index=False).encode("utf-8"),
        file_name="ai_jobs_filtered.csv",
        mime="text/csv",
    )

# ─────────────────────────────────────────────────────────────
# FOOTER
# ─────────────────────────────────────────────────────────────
st.markdown(f"""
<div style="text-align:center;padding:36px 0 16px;color:{MUTED};font-size:0.75rem;line-height:2;">
  <div style="margin-bottom:6px;">
    Built with <span style="color:{ROSE};">♥</span> using
    <span style="color:{INDIGO};">Streamlit</span> ·
    <span style="color:{TEAL};">Plotly</span> ·
    <span style="color:{AMBER};">Neon PostgreSQL</span>
  </div>
  <div style="color:{BORDER};">Data refreshes every 5 minutes · Cached via st.cache_data</div>
</div>
""", unsafe_allow_html=True)
