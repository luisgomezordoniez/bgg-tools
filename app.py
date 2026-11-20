"""
app.py — BGG Tools entry point.

Orchestrates page config, CSS injection, sidebar, and tabs.
All logic lives in the modules below:

  theme.py               — visual tokens, CSS, chart helpers
  api.py                 — BGG XML API helpers (cached)
  sidebar.py             — sidebar UI + data loading
  tabs/collection.py     — Collection tab
  tabs/compatibility.py  — Compatibility tab
  tabs/mechanics.py      — Mechanics Explorer tab
  tabs/challenges.py     — Challenges tab
"""
import streamlit as st

from theme import inject_css
from sidebar import render_sidebar
import tabs.collection    as tab_collection
import tabs.compatibility as tab_compatibility
import tabs.mechanics     as tab_mechanics
import tabs.challenges    as tab_challenges

# ── Page config ────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="BGG Tools",
    page_icon="🎲",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── CSS ────────────────────────────────────────────────────────────────────────
inject_css()

# ── Sidebar ────────────────────────────────────────────────────────────────────
render_sidebar()

# ── Tabs ───────────────────────────────────────────────────────────────────────
t_collection, t_compat, t_mechanics, t_challenges = st.tabs(
    ["📚 Collection", "🤝 Compatibility", "⚙️ Mechanics Explorer", "🏆 Challenges"]
)

with t_collection:
    tab_collection.render()

with t_compat:
    tab_compatibility.render()

with t_mechanics:
    tab_mechanics.render()

with t_challenges:
    tab_challenges.render()
