"""
theme.py — visual tokens, CSS injection, and chart helpers for BGG Tools.
"""
import streamlit as st
import plotly.graph_objects as go

THEME = {
    "bg":            "#0f0e11",
    "sidebar_bg":    "#1a1820",
    "card_bg":       "#1a1820",
    "card_border":   "#2e2b36",
    "text":          "#e8e3da",
    "subtext":       "#888",
    "accent":        "#c8a96e",
    "tag_bg":        "#2e2b36",
    "tag_text":      "#c8a96e",
    "plot_bg":       "#1a1820",
    "plot_paper":    "#0f0e11",
    "plot_font":     "#e8e3da",
    "banner_bg1":    "#1a1820",
    "banner_bg2":    "#231f2e",
    "banner_border": "#3a3550",
    "banner_text":   "#c8c0b8",
    "sidebar_text":  "#e8e3da",
    "metric_label":  "#888",
    "plotly_tmpl":   "plotly_dark",
    "grid_color":    "rgba(255,255,255,0.08)",
    "axis_color":    "#555",
    "zero_color":    "#555",
}


def inject_css() -> None:
    """Inject global CSS including responsive/mobile styles."""
    T = THEME
    st.markdown(f"""
<style>
  @import url('https://fonts.googleapis.com/css2?family=Fraunces:wght@400;700;900&family=DM+Sans:wght@400;500&display=swap');

  html, body, [class*="css"] {{ font-family: 'DM Sans', sans-serif; }}
  h1, h2, h3 {{ font-family: 'Fraunces', serif; }}
  .stApp {{ background: {T["bg"]}; color: {T["text"]}; }}

  /* ── Text colour overrides ─────────────────────────────────────── */
  .stApp p, .stApp li, .stApp span, .stApp label,
  .stApp .stMarkdown, .stApp .stText,
  [data-testid="stMarkdownContainer"] p,
  [data-testid="stMarkdownContainer"] li,
  [data-testid="stMarkdownContainer"] span {{
    color: {T["text"]};
  }}
  h1, h2, h3, h4, h5, h6 {{ color: {T["text"]}; }}

  .stTabs [data-baseweb="tab"] {{ color: {T["text"]}; }}

  .stSelectbox label, .stMultiSelect label,
  .stNumberInput label, .stTextInput label,
  .stDateInput label, .stSlider label,
  .stCheckbox label, .stRadio label {{
    color: {T["text"]} !important;
  }}
  [data-testid="stDataFrame"] * {{ color: {T["text"]}; }}
  .stApp .stCaption, .stApp small {{ color: {T["subtext"]}; }}

  /* ── Widget backgrounds ────────────────────────────────────────── */
  .stMultiSelect [data-baseweb="select"] > div,
  .stSelectbox [data-baseweb="select"] > div,
  .stTextInput input, .stNumberInput input,
  .stDateInput input {{
    background-color: #1a1820 !important;
    color: {T["text"]} !important;
    border-color: {T["card_border"]} !important;
  }}
  .stMultiSelect [data-baseweb="tag"] {{
    background-color: {T["tag_bg"]} !important;
    color: {T["tag_text"]} !important;
  }}
  [data-testid="stDataFrame"] > div {{ background-color: #1a1820 !important; }}

  /* ── Sidebar ───────────────────────────────────────────────────── */
  section[data-testid="stSidebar"] {{
    background: {T["sidebar_bg"]};
    border-right: 1px solid {T["card_border"]};
    color: {T["sidebar_text"]};
  }}
  section[data-testid="stSidebar"] * {{ color: {T["sidebar_text"]} !important; }}
  section[data-testid="stSidebar"] input {{
    background: rgba(255,255,255,0.15) !important;
    color: {T["sidebar_text"]} !important;
    border-color: rgba(255,255,255,0.3) !important;
  }}

  /* ── Cards ─────────────────────────────────────────────────────── */
  .metric-card {{
    background: {T["card_bg"]};
    border: 1px solid {T["card_border"]};
    border-radius: 12px;
    padding: 1.2rem 1.5rem;
    text-align: center;
    margin-bottom: 0.5rem;
  }}
  .metric-card .label {{
    font-size: 0.75rem;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    color: {T["metric_label"]};
    margin-bottom: 0.3rem;
  }}
  .metric-card .value {{
    font-family: 'Fraunces', serif;
    font-size: 2rem;
    font-weight: 700;
    color: {T["accent"]};
  }}

  /* ── Misc elements ─────────────────────────────────────────────── */
  .game-thumb {{ border-radius: 8px; border: 2px solid {T["card_border"]}; max-width: 160px; }}

  .tag {{
    display: inline-block;
    background: {T["tag_bg"]};
    border-radius: 999px;
    padding: 0.2rem 0.7rem;
    font-size: 0.75rem;
    margin: 2px;
    color: {T["tag_text"]};
    font-weight: 500;
  }}

  .stButton > button {{
    background: {T["accent"]};
    color: #0f0e11;
    font-weight: 600;
    border: none;
    border-radius: 8px;
    padding: 0.5rem 1.5rem;
  }}
  .stButton > button:hover {{ background: #d4ba85; }}

  div[data-testid="stDataFrame"] {{ border-radius: 8px; overflow: hidden; }}

  .mech-banner {{
    background: linear-gradient(135deg, {T["banner_bg1"]} 0%, {T["banner_bg2"]} 100%);
    border: 1px solid {T["banner_border"]};
    border-left: 4px solid {T["accent"]};
    border-radius: 10px;
    padding: 1rem 1.4rem;
    margin-bottom: 1.2rem;
    font-size: 0.92rem;
    color: {T["banner_text"]};
    line-height: 1.6;
  }}
  .mech-banner strong {{ color: {T["accent"]}; }}

  /* ── Mobile responsive ─────────────────────────────────────────── */
  @media (max-width: 768px) {{

    /* Stack all Streamlit columns vertically */
    [data-testid="column"] {{
      width: 100% !important;
      flex: 1 1 100% !important;
      min-width: 100% !important;
    }}

    /* Shrink sidebar toggle button, keep it accessible */
    [data-testid="collapsedControl"] {{
      top: 0.5rem !important;
    }}

    /* Reduce chart container height on mobile */
    .stPlotlyChart {{
      max-height: 320px;
    }}

    /* Metric card: smaller text so 2-per-row fits */
    .metric-card .value {{
      font-size: 1.4rem;
    }}
    .metric-card {{
      padding: 0.8rem 1rem;
    }}

    /* Tabs: allow horizontal scroll instead of wrapping */
    .stTabs [data-baseweb="tab-list"] {{
      overflow-x: auto;
      flex-wrap: nowrap !important;
      -webkit-overflow-scrolling: touch;
    }}
    .stTabs [data-baseweb="tab"] {{
      white-space: nowrap;
      font-size: 0.8rem;
      padding: 0.4rem 0.6rem;
    }}

    /* Bigger touch targets for buttons */
    .stButton > button {{
      width: 100%;
      padding: 0.75rem 1rem;
      font-size: 1rem;
      min-height: 48px;
    }}

    /* Full-width inputs */
    .stTextInput input, .stNumberInput input,
    .stDateInput input, .stSelectbox [data-baseweb="select"] > div {{
      font-size: 1rem !important;
      min-height: 44px;
    }}

    /* Reduce heading sizes */
    h1 {{ font-size: 1.5rem !important; }}
    h2 {{ font-size: 1.3rem !important; }}
    h3 {{ font-size: 1.1rem !important; }}

    /* Dataframes: allow horizontal scroll */
    [data-testid="stDataFrame"] {{
      overflow-x: auto;
    }}

    /* Reduce main padding on mobile */
    .main .block-container {{
      padding-left: 1rem !important;
      padding-right: 1rem !important;
      padding-top: 1rem !important;
    }}
  }}
</style>
""", unsafe_allow_html=True)


def chart_axes(fig: go.Figure, xgrid: bool = True, ygrid: bool = True) -> go.Figure:
    """Apply consistent axis/grid styling to a Plotly figure."""
    T = THEME
    fig.update_xaxes(
        showgrid=xgrid, gridcolor=T["grid_color"],
        linecolor=T["axis_color"], tickcolor=T["axis_color"],
        zerolinecolor=T["zero_color"],
    )
    fig.update_yaxes(
        showgrid=ygrid, gridcolor=T["grid_color"],
        linecolor=T["axis_color"], tickcolor=T["axis_color"],
        zerolinecolor=T["zero_color"],
    )
    return fig
