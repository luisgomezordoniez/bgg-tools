"""
tabs/mechanics.py — Mechanics Explorer tab for BGG Tools.
"""
import pandas as pd
import plotly.express as px
import streamlit as st

from api import fetch_game_details
from theme import THEME, chart_axes


def render() -> None:
    st.markdown("### ⚙️ Mechanics Explorer")

    st.markdown("""
    <div class="mech-banner">
      <strong>How it works:</strong> Pick a game you've played or want to explore.
      The app finds all other games in your collection that share its mechanics —
      so if you enjoyed the <em>hand management</em> in Terraforming Mars, you can
      find lighter or quicker games in your shelf that use the same mechanic.
      Use the <strong>Sort by</strong> option to surface unplayed games, highly-rated ones,
      or lighter introductory titles.
    </div>
    """, unsafe_allow_html=True)

    if "collection" not in st.session_state or st.session_state["collection"].empty:
        st.info("Load your collection first via the sidebar.")
        return

    owned_df = st.session_state["collection"].query("own == True").sort_values("name")

    col_left, col_right = st.columns([2, 1])
    with col_left:
        selected_game = st.selectbox(
            "Choose a game to explore",
            owned_df["name"].tolist(),
            help="The app will find other games in your collection sharing its mechanics.",
        )
        num_results = st.slider("Max results per mechanic", 1, 15, 3)
        sort_by = st.selectbox(
            "Show me games that are…",
            [
                "Lighter (lower weight)",
                "Shorter (playing time)",
                "Highest rated on BGG",
                "Least played by me (heavier games only)",
            ],
            help="Controls how results are ranked within each mechanic.",
        )

    find_btn = st.button("Find similar games 🔍")

    if not (find_btn and selected_game):
        return

    coll      = st.session_state["collection"].query("own == True")
    owned_ids = tuple(coll["objectid"].tolist())

    # Fetch on demand — subsequent clicks use @st.cache_data and are instant
    if "game_details" not in st.session_state or st.session_state["game_details"].empty:
        n_chunks = max(1, (len(owned_ids) + 49) // 50)
        with st.spinner(f"Fetching mechanics for {len(owned_ids)} games ({n_chunks} requests, ~{n_chunks * 2}s)…"):
            try:
                fetch_game_details.clear()
                details = fetch_game_details(owned_ids)
                if not details.empty:
                    st.session_state["game_details"] = details
                else:
                    details = pd.DataFrame()
            except Exception as e:
                st.error(f"Could not fetch game details: {e}")
                details = pd.DataFrame()
    else:
        details = st.session_state["game_details"]

    if details.empty:
        st.warning("No game details available — try clicking Find again.")
        return

    plays_df = coll[["objectid", "numplays"]].copy()
    details  = details.merge(plays_df, on="objectid", how="left")

    main_game      = details[details["name"] == selected_game]
    main_mechanics = set(main_game["mechanic"].unique()) - {""}

    if not main_mechanics:
        st.warning(f"No mechanics found for **{selected_game}** on BGG.")
        return

    # ── Game header ───────────────────────────────────────────────────────────
    thumb       = main_game["thumbnail"].iloc[0] if not main_game.empty else ""
    main_weight = main_game["avgweight"].iloc[0] if not main_game.empty else 0
    main_year   = main_game["year"].iloc[0] if not main_game.empty else ""
    main_bgg    = main_game["baverage"].iloc[0] if not main_game.empty else 0
    main_time   = main_game["playingtime"].iloc[0] if not main_game.empty else 0

    col_img, col_info = st.columns([1, 3])
    with col_img:
        if thumb:
            st.image(thumb, width=140)
    with col_info:
        st.markdown(f"#### {selected_game} ({main_year})")
        cols_stats = st.columns(3)
        cols_stats[0].metric("BGG Rating", f"{main_bgg:.1f}" if main_bgg else "—")
        cols_stats[1].metric("Weight", f"{main_weight:.1f}" if main_weight else "—")
        cols_stats[2].metric("Play time", f"{int(main_time)} min" if main_time else "—")
        st.markdown(
            "**Mechanics:** " + " ".join(f'<span class="tag">{m}</span>' for m in sorted(main_mechanics)),
            unsafe_allow_html=True,
        )

    st.markdown("---")

    other = details[
        (details["name"] != selected_game)
        & (details["mechanic"].isin(main_mechanics))
        & (details["mechanic"] != "")
    ].copy()

    if other.empty:
        st.info("No other games in your collection share these mechanics.")
    else:
        if sort_by == "Lighter (lower weight)":
            grouped   = other.groupby("mechanic", group_keys=False).apply(lambda g: g.nsmallest(num_results, "avgweight"))
            show_cols = ["name", "mechanic", "avgweight", "baverage", "playingtime"]
            rename    = {"name": "Game", "mechanic": "Mechanic", "avgweight": "Weight", "baverage": "BGG Rating", "playingtime": "Play time"}
        elif sort_by == "Shorter (playing time)":
            grouped   = other.groupby("mechanic", group_keys=False).apply(lambda g: g.nsmallest(num_results, "playingtime"))
            show_cols = ["name", "mechanic", "playingtime", "avgweight", "baverage"]
            rename    = {"name": "Game", "mechanic": "Mechanic", "playingtime": "Play time", "avgweight": "Weight", "baverage": "BGG Rating"}
        elif sort_by == "Highest rated on BGG":
            grouped   = other.groupby("mechanic", group_keys=False).apply(lambda g: g.nlargest(num_results, "baverage"))
            show_cols = ["name", "mechanic", "baverage", "avgweight", "playingtime"]
            rename    = {"name": "Game", "mechanic": "Mechanic", "baverage": "BGG Rating", "avgweight": "Weight", "playingtime": "Play time"}
        else:  # Least played
            other_heavy = other[other["avgweight"] > main_weight]
            if other_heavy.empty:
                st.info("No heavier games share these mechanics. Showing all instead.")
                other_heavy = other
            grouped   = other_heavy.groupby("mechanic", group_keys=False).apply(lambda g: g.nsmallest(num_results, "numplays"))
            show_cols = ["name", "mechanic", "numplays", "avgweight", "baverage"]
            rename    = {"name": "Game", "mechanic": "Mechanic", "numplays": "Your plays", "avgweight": "Weight", "baverage": "BGG Rating"}

        result  = grouped[show_cols].drop_duplicates(subset=["name", "mechanic"]).rename(columns=rename)
        oid_map = other.drop_duplicates("name").set_index("name")["objectid"].to_dict()
        result.insert(0, "BGG", result["Game"].map(
            lambda g: f"https://boardgamegeek.com/boardgame/{oid_map.get(g, '')}"
        ))

        st.markdown(f"#### {len(result['Game'].unique())} games share mechanics with {selected_game}")
        st.dataframe(
            result, use_container_width=True, hide_index=True,
            column_config={
                "BGG":        st.column_config.LinkColumn("BGG", display_text="🔗", width="small"),
                "Weight":     st.column_config.NumberColumn(format="%.1f"),
                "BGG Rating": st.column_config.NumberColumn(format="%.1f"),
            },
        )

    # ── Unique mechanics callout ──────────────────────────────────────────────
    covered      = set(other["mechanic"].unique()) if not other.empty else set()
    unique_mechs = main_mechanics - covered
    if unique_mechs:
        st.markdown("**Mechanics unique to this game in your collection:**")
        st.markdown(
            " ".join(f'<span class="tag">{m}</span>' for m in sorted(unique_mechs)),
            unsafe_allow_html=True,
        )

    # ── Mechanic overlap chart ────────────────────────────────────────────────
    if not other.empty:
        mech_counts = (
            other[other["mechanic"] != ""]
            .groupby("mechanic")["name"]
            .nunique()
            .reset_index()
            .rename(columns={"name": "Games sharing mechanic"})
            .sort_values("Games sharing mechanic", ascending=True)
        )
        fig_m = px.bar(
            mech_counts, x="Games sharing mechanic", y="mechanic",
            orientation="h", template=THEME["plotly_tmpl"],
            title="How many of your games share each mechanic",
            color="Games sharing mechanic",
            color_continuous_scale=[[0, "#2e2b36"], [1, "#c8a96e"]],
        )
        fig_m.update_layout(
            paper_bgcolor=THEME["plot_paper"], plot_bgcolor=THEME["plot_bg"],
            font_color=THEME["plot_font"], showlegend=False,
            coloraxis_showscale=False,
            yaxis_title="", xaxis_title="Games in your collection",
            height=max(300, len(mech_counts) * 32),
            margin=dict(l=10, r=10),
        )
        chart_axes(fig_m, xgrid=True, ygrid=False)
        st.plotly_chart(fig_m, use_container_width=True)
