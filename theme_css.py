"""Injected CSS for "The Score Pad" look (see DESIGN.md).

Streamlit's own widgets are themed in .streamlit/config.toml. This only styles
what config can't reach: the score strip, circled numbers, tags, the note box,
filled buttons, pill sub-tabs, the challenge cards and browser surfaces (selection, focus, scrollbars).
"""


def theme_css(t: dict) -> str:
    """Return the <style> block for palette ``t`` (one of app.THEMES)."""
    return f"""
<style>
  /* Figures: proportional in prose (Fira's default), tabular wherever numbers are
     compared in columns or typed. No 'zero' feature: zeros stay plain everywhere. */
  .stApp {{ font-variant-numeric: proportional-nums lining-nums; }}
  .score-strip, .score-table, .status-note b, .stApp input, .stApp textarea,
  [data-testid="stDateInputField"], [data-testid="stCode"] pre, [data-testid="stCode"] code,
  .stPlotlyChart text {{ font-variant-numeric: tabular-nums lining-nums !important; }}
  ::selection {{ background: {t["selection"]}; }}
  input, textarea {{ caret-color: {t["accent"]}; }}
  *:focus-visible {{ outline: 2px solid {t["accent"]} !important; outline-offset: 2px; }}
  * {{ scrollbar-color: {t["empty"]} transparent; }}
  [data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p,
  .stApp small {{ color: {t["subtext"]} !important; font-size: 1rem !important; }}
  /* Streamlit dims captions with opacity 0.6; the subtext colour already does that job. */
  [data-testid="stCaptionContainer"] {{ opacity: 1 !important; }}
  .stApp a {{ text-underline-offset: 0.18em; }}
  /* No small print: Streamlit sets control text at 0.875 of the base (14.9px); the
     type scale puts everything a user reads at 1rem (DESIGN.md, The No Small Print Rule). */
  [data-testid="stWidgetLabel"] p, [data-testid="stTab"] p, [data-testid="stExpander"] summary p,
  .stApp input, .stApp textarea, [data-baseweb="select"] div, [data-testid="stMultiSelectTagsContainer"] span,
  .stCheckbox label p, .stRadio label p, [data-testid="stWidgetLabel"] + div label p,
  [data-testid="stDateInputField"] span, .stButton p, .stDownloadButton p,
  [data-testid="stMarkdownContainer"] li, .stTooltipContent p {{ font-size: 1rem !important; }}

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

  /* The post's own actions: Copy post is the primary pen-blue button (copy_button.py);
     Download .txt is an outlined secondary button under the post. */
  .copy-post {{ display: flex; align-items: center; gap: 0.9rem; flex-wrap: wrap; margin: 0.2rem 0 0.6rem; }}
  .copy-post-btn {{
    font: inherit; font-weight: 700; font-size: 1rem; min-height: 2.75rem; padding: 0.45rem 1.4rem;
    background: {t["accent"]}; border: 1px solid {t["accent"]}; color: {t["on_accent"]};
    border-radius: 0.25rem; cursor: pointer; transition: background 150ms ease-out;
  }}
  .copy-post-btn:hover {{ background: {t["accent_hover"]}; border-color: {t["accent_hover"]}; }}
  .copy-post-btn:active {{ transform: translateY(1px); }}
  .copy-post-btn.copied {{ background: {t["good"]}; border-color: {t["good"]}; }}
  .copy-post-status {{ color: {t["subtext"]}; }}
  .stDownloadButton > button[data-testid="stBaseButton-secondary"] {{
    background: transparent; border: 1px solid {t["accent"]}; color: {t["accent"]};
  }}
  .stDownloadButton > button[data-testid="stBaseButton-secondary"]:hover {{
    background: {t["panel"]}; border-color: {t["accent_hover"]}; color: {t["accent_hover"]};
  }}

  /* The top tabs fit a phone on one row: a tighter gap below 640px, and below 380px
     (360px Androids) the names step down to 0.95rem (still 16px) rather than the gap,
     so the names stay clearly apart. With five tabs the row fits from 412px; on
     narrower phones it scrolls sideways (Streamlit's own arrows) rather than shrink
     the names below 0.95rem. */
  @media (max-width: 640px) {{
    .stApp .stTabs [role="tablist"] {{ gap: 0.4rem; }}
  }}
  @media (max-width: 380px) {{
    .stApp [data-testid="stTab"] p {{ font-size: 0.95rem !important; }}
  }}

  /* The BGG post reads at body size, like the rest of the app (st.code ships 0.875rem). */
  [data-testid="stCode"] pre, [data-testid="stCode"] code {{ font-size: 1rem !important; }}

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

  /* Challenge picker: one radio group drawn as a grid of cards, 4 a row (2 on a phone).
     The option's label is stretched over its card, so a click on the rule picks it too. */
  .st-key-ch_pick [role="radiogroup"] {{
    display: grid !important; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 0.5rem; width: 100%;
  }}
  .st-key-ch_pick [role="radiogroup"] > div {{
    position: relative; margin: 0 !important; padding: 0.55rem 0.75rem 0.6rem;
    border: 1px solid {t["hair"]}; border-radius: 6px; background: {t["panel"]};
    transition: border-color 150ms ease-out, background 150ms ease-out;
  }}
  .st-key-ch_pick [role="radiogroup"] > div:hover {{ border-color: {t["accent"]}; }}
  .st-key-ch_pick [data-testid="stRadioOption"] {{ position: static; margin: 0; padding: 0; min-height: 0; }}
  .st-key-ch_pick [data-testid="stRadioOption"]::after {{
    content: ""; position: absolute; inset: 0; border-radius: 6px; cursor: pointer;
  }}
  .st-key-ch_pick [data-testid="stRadioOption"] div:has(+ [data-testid="stMarkdownContainer"]) {{ display: none; }}
  .st-key-ch_pick [data-testid="stRadioOption"] p {{ font-weight: 700; line-height: 1.3; font-size: 1rem !important; }}
  .st-key-ch_pick [data-testid="stRadioCaption"] {{ padding: 0.15rem 0 0 !important; margin: 0 !important; }}
  .st-key-ch_pick [data-testid="stRadioCaption"] p {{ font-size: 0.95rem !important; line-height: 1.35; }}
  .st-key-ch_pick [role="radiogroup"] > div[data-selected="true"] {{
    background: {t["accent"]}; border-color: {t["accent"]};
  }}
  .st-key-ch_pick [role="radiogroup"] > div[data-selected="true"] p {{ color: {t["on_accent"]} !important; }}
  .st-key-ch_pick [role="radiogroup"] > div:has(input:focus-visible) {{
    outline: 2px solid {t["accent"]}; outline-offset: 2px;
  }}
  @media (max-width: 900px) {{
    .st-key-ch_pick [role="radiogroup"] {{ grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0.4rem; }}
  }}
  @media (max-width: 640px) {{
    .st-key-ch_pick [role="radiogroup"] > div {{ padding: 0.4rem 0.55rem 0.45rem; }}
    .st-key-ch_pick [data-testid="stRadioOption"] p {{ line-height: 1.25; }}
    .st-key-ch_pick [data-testid="stRadioCaption"] p {{ line-height: 1.3; }}
  }}

  /* Score strip: one boxed row of columns, like the totals line of a score pad. */
  .score-strip {{
    display: grid; grid-template-columns: repeat(var(--n), minmax(0, 1fr));
    border: 2px solid {t["rule"]}; border-radius: 4px; margin: 0.6rem 0 1.2rem; overflow: hidden;
  }}
  .score-strip .cell {{
    border-left: 2px solid {t["rule"]}; text-align: center; min-width: 0; container-type: inline-size;
  }}
  .score-strip .cell:first-child {{ border-left: 0; }}
  .score-strip .label {{
    background: {t["head"]}; border-bottom: 2px solid {t["rule"]}; padding: 0.4rem 0.6rem;
    font-size: 0.85rem; font-weight: 700; letter-spacing: 0.05em; text-transform: uppercase;
    color: {t["text"]}; overflow-wrap: anywhere;
  }}
  /* A number never wraps ("2,810" stays one line): it steps down to fit its cell,
     from its --len (characters; set in metric_cards) and the cell's width. */
  .score-strip .value {{
    --big: 3.3rem;
    font-size: min(var(--big), calc((100cqi - 1rem) / (var(--len, 4) * 0.62)));
    font-weight: 700; line-height: 1.1; padding: 0.4rem 0.5rem 0.5rem;
    color: {t["text"]}; white-space: nowrap; overflow-wrap: normal;
  }}
  .score-strip .value.small {{
    font-size: 1.35rem; padding: 0.9rem 0.5rem; white-space: normal; overflow-wrap: anywhere;
  }}
  .score-strip .value.need {{ color: {t["need"]}; }}
  @media (max-width: 640px) {{
    .score-strip {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
    .score-strip .cell:nth-child(odd) {{ border-left: 0; }}
    .score-strip .cell:nth-child(n+3) {{ border-top: 2px solid {t["rule"]}; }}
    /* an odd last cell takes the whole row, so the strip has no empty corner */
    .score-strip .cell:last-child:nth-child(odd) {{ grid-column: 1 / -1; }}
    .score-strip .value {{ --big: 2.4rem; }}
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
    padding: 0.15rem 0.7rem; margin: 2px; font-size: 1rem; font-weight: 600; color: {t["accent"]};
  }}

  .note-box {{
    background: {t["panel"]}; border: 1px solid {t["hair"]}; border-radius: 6px;
    padding: 1rem 1.3rem; margin-bottom: 1.2rem; line-height: 1.6; max-width: 75ch;
  }}
  /* Bold inside a note is emphasis in ink; pen blue there read as a link. */
  .note-box strong {{ color: {t["text"]}; }}
  /* A finished goal: one line in tally green, not another alert box. */
  .done-line {{ color: {t["good"]}; font-weight: 600; margin: 0.2rem 0 1rem; }}
  .done-line b {{ font-weight: 700; }}
  .sidebar-gap {{ height: 1.2rem; }}
  .status-note {{ background: {t["bg"]}; padding: 0.8rem 1rem; }}
  .status-note .line {{ font-size: 1rem; color: {t["text"]}; }}
  .status-note .line b {{ font-size: 1.15rem; }}
  .status-note .fine {{ font-size: 1rem; color: {t["subtext"]}; margin-top: 0.3rem; line-height: 1.4; }}

  /* The Powered by BGG logo is dark artwork: give it a light plate in dark mode. */
  .bgg-logo {{ padding: 6px 10px; border-radius: 6px; background: light-dark(transparent, #e9eef4); }}

  .game-thumb {{ border-radius: 4px; border: 1px solid {t["hair"]}; max-width: 160px; }}
</style>
"""
