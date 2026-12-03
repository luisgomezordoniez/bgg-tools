"""Injected CSS for "The Score Pad" look (see DESIGN.md).

Streamlit's own widgets are themed in .streamlit/config.toml. This only styles
what config can't reach: the score strip, circled numbers, tags, the note box,
filled buttons, pill sub-tabs, the challenge picker and browser surfaces (selection, focus, scrollbars).
"""


def theme_css(t: dict) -> str:
    """Return the <style> block for palette ``t`` (one of app.THEMES)."""
    return f"""
<style>
  .stApp {{ font-variant-numeric: tabular-nums; }}
  ::selection {{ background: {t["selection"]}; }}
  input, textarea {{ caret-color: {t["accent"]}; }}
  *:focus-visible {{ outline: 2px solid {t["accent"]} !important; outline-offset: 2px; }}
  * {{ scrollbar-color: {t["empty"]} transparent; }}
  [data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p,
  .stApp small {{ color: {t["subtext"]} !important; font-size: 1rem !important; }}
  /* Streamlit dims captions with opacity 0.6; the subtext colour already does that job. */
  [data-testid="stCaptionContainer"] {{ opacity: 1 !important; }}
  .stApp a {{ text-underline-offset: 0.18em; }}

  /* Every st.button is a pen-blue action: Load, Load <challenge>, Copy. */
  .stButton > button, .stDownloadButton > button {{
    background: {t["accent"]}; border: 1px solid {t["accent"]};
    color: {t["on_accent"]}; font-weight: 700; min-height: 2.75rem;
    padding: 0.45rem 1.4rem; transition: background 150ms ease-out;
  }}
  .stButton > button p, .stDownloadButton > button p {{ color: inherit; font-weight: 700; }}
  .stButton > button:hover, .stDownloadButton > button:hover {{
    background: {t["accent_hover"]}; border-color: {t["accent_hover"]}; color: {t["on_accent"]};
  }}
  .stButton > button:active {{ transform: translateY(1px); }}
  .stButton > button:disabled {{ background: {t["empty"]}; border-color: {t["empty"]}; color: {t["subtext"]}; }}

  /* Tabs inside a tab (Compatibility's charts) read as pills; the active one is filled. */
  .stTabs .stTabs [role="tablist"] {{
    gap: 0.45rem; padding: 0.15rem 0 0.6rem; flex-wrap: wrap !important; overflow: visible !important;
    border-bottom: 0 !important;
  }}
  .stTabs .stTabs [role="tablist"] [data-testid="stTab"] {{
    border: 1px solid {t["hair"]} !important; border-radius: 999px !important;
    padding: 0.3rem 0.95rem !important; height: auto !important; margin: 0 !important;
  }}
  .stTabs .stTabs [role="tablist"] [data-testid="stTab"]:hover {{ border-color: {t["accent"]} !important; }}
  .stTabs .stTabs [role="tablist"] [data-testid="stTab"][aria-selected="true"] {{
    background: {t["accent"]} !important; border-color: {t["accent"]} !important;
  }}
  .stTabs .stTabs [role="tablist"] [data-testid="stTab"][aria-selected="true"] p {{
    color: {t["on_accent"]} !important; font-weight: 700;
  }}
  .stTabs .stTabs [role="tablist"] .react-aria-SelectionIndicator,
  .stTabs .stTabs div:has([role="tablist"])::after {{ display: none !important; }}
  /* On a phone, keep pills on one row that scrolls sideways rather than wrapping. */
  @media (max-width: 640px) {{
    .stTabs .stTabs [role="tablist"] {{ flex-wrap: nowrap !important; overflow-x: auto !important; }}
    .stTabs .stTabs [role="tablist"] [data-testid="stTab"] {{ flex: 0 0 auto; }}
  }}
  .stTabs .stTabs [data-baseweb="tab-highlight"],
  .stTabs .stTabs [data-baseweb="tab-border"] {{ display: none; }}

  /* Challenge picker's Kind switch: the chosen kind is filled, like the active pill. */
  .stButtonGroup button[role="radio"] {{ min-height: 2.75rem; }}
  .stButtonGroup button[role="radio"][aria-checked="true"] {{
    background: {t["accent"]} !important; border-color: {t["accent"]} !important; color: {t["on_accent"]} !important;
  }}
  .stButtonGroup button[role="radio"][aria-checked="true"] p {{ color: inherit !important; font-weight: 700; }}
  /* On a phone the four kinds sit in an even 2 x 2 grid instead of two ragged rows. */
  @media (max-width: 640px) {{
    .stButtonGroup, .stElementContainer:has(> .stButtonGroup) {{ width: 100% !important; }}
    .stButtonGroup [role="radiogroup"] {{ display: grid !important; grid-template-columns: 1fr 1fr; width: 100% !important; max-width: none !important; }}
    .stButtonGroup [role="radiogroup"] button {{ width: 100%; margin: 0 !important; }}
  }}

  /* Score strip: one boxed row of columns, like the totals line of a score pad. */
  .score-strip {{
    display: grid; grid-template-columns: repeat(var(--n), minmax(0, 1fr));
    border: 2px solid {t["rule"]}; border-radius: 4px; margin: 0.6rem 0 1.2rem; overflow: hidden;
  }}
  .score-strip .cell {{ border-left: 2px solid {t["rule"]}; text-align: center; min-width: 0; }}
  .score-strip .cell:first-child {{ border-left: 0; }}
  .score-strip .label {{
    background: {t["head"]}; border-bottom: 2px solid {t["rule"]}; padding: 0.4rem 0.6rem;
    font-size: 0.85rem; font-weight: 700; letter-spacing: 0.05em; text-transform: uppercase;
    color: {t["text"]}; overflow-wrap: anywhere;
  }}
  .score-strip .value {{
    font-size: 3.3rem; font-weight: 700; line-height: 1.1; padding: 0.4rem 0.5rem 0.5rem;
    color: {t["text"]}; overflow-wrap: anywhere;
  }}
  .score-strip .value.small {{ font-size: 1.35rem; padding: 0.9rem 0.5rem; }}
  .score-strip .value.need {{ color: {t["need"]}; }}
  @media (max-width: 640px) {{
    .score-strip {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
    .score-strip .cell:nth-child(odd) {{ border-left: 0; }}
    .score-strip .cell:nth-child(n+3) {{ border-top: 2px solid {t["rule"]}; }}
    .score-strip .value {{ font-size: 2.4rem; }}
  }}

  /* Short play-next lists: ruled score-pad columns, needed plays circled. */
  .score-table {{ width: 100%; border-collapse: collapse; border: 2px solid {t["rule"]}; margin: 0.4rem 0 1.4rem; }}
  .score-table th {{
    background: {t["head"]}; border: 2px solid {t["rule"]}; padding: 0.45rem 0.9rem;
    font-size: 0.85rem; font-weight: 700; letter-spacing: 0.05em; text-transform: uppercase; color: {t["text"]};
  }}
  .score-table td {{ border: 1.5px solid {t["rule"]}; padding: 0.4rem 0.9rem; height: 3.1rem; color: {t["text"]}; }}
  .score-table .num {{ text-align: center; width: 9rem; }}
  .score-table .txt {{ text-align: left; }}
  .score-table td.txt a {{ color: {t["accent"]}; font-weight: 700; text-decoration: none; }}
  .score-table td.txt a:hover {{ text-decoration: underline; }}
  @media (max-width: 640px) {{ .score-table .num {{ width: auto; }} .score-table th, .score-table td {{ padding: 0.4rem 0.5rem; }} }}

  /* A number still needed, circled in red pen. */
  .ring {{
    display: inline-flex; align-items: center; justify-content: center; min-width: 2.2rem; height: 2.2rem;
    padding: 0 0.4rem; border: 2.5px solid {t["need"]}; border-radius: 999px;
    color: {t["need"]}; font-weight: 700;
  }}

  .tag {{
    display: inline-block; border: 1px solid {t["hair"]}; border-radius: 999px;
    padding: 0.15rem 0.7rem; margin: 2px; font-size: 0.85rem; font-weight: 600; color: {t["accent"]};
  }}

  .note-box {{
    background: {t["panel"]}; border: 1px solid {t["hair"]}; border-radius: 6px;
    padding: 1rem 1.3rem; margin-bottom: 1.2rem; line-height: 1.6; max-width: 75ch;
  }}
  .note-box strong {{ color: {t["accent"]}; }}
  .status-note {{ background: {t["bg"]}; padding: 0.8rem 1rem; }}
  .status-note .line {{ font-size: 1.05rem; color: {t["text"]}; }}
  .status-note .line b {{ font-size: 1.25rem; }}
  .status-note .fine {{ font-size: 0.95rem; color: {t["subtext"]}; margin-top: 0.3rem; line-height: 1.4; }}

  /* The Powered by BGG logo is dark artwork: give it a light plate in dark mode. */
  .bgg-logo {{ padding: 6px 10px; border-radius: 6px; background: light-dark(transparent, #e9eef4); }}

  .game-thumb {{ border-radius: 4px; border: 1px solid {t["hair"]}; max-width: 160px; }}
</style>
"""
