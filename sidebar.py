"""
sidebar.py — sidebar UI for BGG Tools.
"""
import pandas as pd
import streamlit as st

from api import fetch_collection, fetch_game_details, fetch_plays


def render_sidebar() -> None:
    """Render the sidebar and handle the 'Load everything' action."""
    with st.sidebar:
        st.markdown("## 🎲 BGG Tools")
        st.markdown("---")
        username = st.text_input("Your BGG username", placeholder="e.g. LuisGomez")

        load_btn = st.button("🎲 Load everything", use_container_width=True)
        if load_btn and username:
            username = username.strip()
            for key in ["collection", "all_plays", "game_details"]:
                st.session_state.pop(key, None)

            progress = st.sidebar.progress(0, text="Fetching collection…")

            # Clear caches so we always get fresh results
            fetch_collection.clear()
            fetch_game_details.clear()
            fetch_plays.clear()

            # Step 1 — collection
            df_raw = fetch_collection(username)
            progress.progress(20, text="Fetching game details…")

            if not df_raw.empty:
                # Step 2 — play history (game details fetched on demand in Mechanics tab)
                progress.progress(30, text="Fetching play history…")
                try:
                    st.session_state["all_plays"] = fetch_plays(username)
                except Exception as e:
                    st.warning(
                        f"⚠️ Play history failed ({e}). "
                        "Challenges won't work — try loading again."
                    )
                    st.session_state["all_plays"] = pd.DataFrame(
                        columns=["date", "objectid", "game_name"]
                    )

            st.session_state["collection"] = df_raw
            st.session_state["username"]   = username
            progress.progress(100, text="Done!")
            progress.empty()

        if "collection" in st.session_state and not st.session_state["collection"].empty:
            df_s  = st.session_state["collection"]
            owned = (df_s["status"] == "Owned").sum()
            st.success(f"✅ {len(df_s)} items ({owned} owned)")
        if "all_plays" in st.session_state and not st.session_state["all_plays"].empty:
            np_ = len(st.session_state["all_plays"])
            st.success(f"🎮 {np_:,} plays")
