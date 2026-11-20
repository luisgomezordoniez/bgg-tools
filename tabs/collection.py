"""
tabs/collection.py — Collection tab for BGG Tools.
"""
import pandas as pd
import plotly.express as px
import streamlit as st

from theme import THEME, chart_axes


def render() -> None:
    st.markdown("### Your Collection")

    if "collection" not in st.session_state or st.session_state["collection"].empty:
        st.info("Enter your BGG username in the sidebar and click **Load everything**.")
        return

    df = st.session_state["collection"].copy()

    # ── Metrics ──────────────────────────────────────────────────────────────
    c1, c2, c3, c4 = st.columns(4)
    owned_n  = int((df["status"] == "Owned").sum())
    prev_n   = int((df["status"] == "Prev. owned").sum())
    total_pl = int(df["numplays"].sum())
    avg_r    = df["rating"].mean()

    for col, label, val in zip(
        [c1, c2, c3, c4],
        ["Games owned", "Previously owned", "Total plays", "Avg rating"],
        [owned_n, prev_n, total_pl, f"{avg_r:.1f}" if pd.notna(avg_r) else "—"],
    ):
        col.markdown(
            f'<div class="metric-card"><div class="label">{label}</div>'
            f'<div class="value">{val}</div></div>',
            unsafe_allow_html=True,
        )

    st.markdown("")

    # ── Filters & sort ───────────────────────────────────────────────────────
    fc1, fc2, fc3, fc4 = st.columns([2, 2, 2, 2])
    with fc1:
        status_filter = st.multiselect(
            "Status",
            options=["Owned", "Prev. owned", "—"],
            default=["Owned", "Prev. owned", "—"],
        )
    with fc2:
        sort_opt = st.selectbox(
            "Sort by",
            ["Name (A–Z)", "Rating ↓", "Plays ↓", "Year ↓", "Recently modified"],
        )
    with fc3:
        min_plays = st.number_input("Min plays", min_value=0, value=0, step=1)
    with fc4:
        rated_only = st.checkbox("Rated only", value=False)

    # Apply filters
    df_view = df[df["status"].isin(status_filter)].copy()
    if min_plays > 0:
        df_view = df_view[df_view["numplays"] >= min_plays]
    if rated_only:
        df_view = df_view[df_view["rating"].notna()]

    # Apply sort
    sort_map = {
        "Name (A–Z)":        ("name", True),
        "Rating ↓":          ("rating", False),
        "Plays ↓":           ("numplays", False),
        "Year ↓":            ("year_int", False),
        "Recently modified": ("last_modified_dt", False),
    }
    sort_col, asc = sort_map[sort_opt]
    df_view = df_view.sort_values(sort_col, ascending=asc, na_position="last")

    # ── Table ─────────────────────────────────────────────────────────────────
    display = df_view[["objectid", "name", "year", "status", "rating", "numplays"]].copy()
    display["bgg_url"] = "https://boardgamegeek.com/boardgame/" + display["objectid"].astype(str)
    display = display[["bgg_url", "name", "year", "status", "rating", "numplays"]]
    display.columns = ["BGG", "Game", "Year", "Status", "Your Rating", "Plays"]

    st.dataframe(
        display,
        use_container_width=True,
        hide_index=True,
        height=500,
        column_config={
            "BGG":  st.column_config.LinkColumn("BGG", display_text="🔗", width="small"),
            "Game": st.column_config.TextColumn("Game"),
            "Year": st.column_config.TextColumn("Year", width="small"),
            "Status": st.column_config.TextColumn("Status", width="small"),
            "Your Rating": st.column_config.NumberColumn("Rating", format="%.1f"),
            "Plays": st.column_config.NumberColumn("Plays", format="%d"),
        },
    )
    st.caption(f"Showing {len(df_view)} of {len(df)} items")

    # ── Charts ────────────────────────────────────────────────────────────────
    st.markdown("")
    rated_df  = df[df["rating"].notna()]
    played_df = df[df["numplays"] > 0]

    chart_col1, chart_col2 = st.columns(2)

    with chart_col1:
        st.markdown("##### Ratings distribution")
        if rated_df.empty:
            st.info("No rated games yet.")
        else:
            fig_hist = px.histogram(
                rated_df, x="rating", nbins=18,
                template=THEME["plotly_tmpl"],
                color_discrete_sequence=["#c8a96e"],
            )
            fig_hist.update_layout(
                paper_bgcolor=THEME["plot_paper"], plot_bgcolor=THEME["plot_bg"],
                font_color=THEME["plot_font"], height=280,
                xaxis_title="Your rating", yaxis_title="Games",
                bargap=0.05, margin=dict(t=20, b=40, l=40, r=10),
                showlegend=False,
            )
            fig_hist.update_traces(marker_line_color=THEME["plot_bg"], marker_line_width=1)
            chart_axes(fig_hist)
            st.plotly_chart(fig_hist, use_container_width=True)

    with chart_col2:
        st.markdown("##### Most played games")
        if played_df.empty:
            st.info("No plays logged yet.")
        else:
            top_played = (
                played_df.nlargest(15, "numplays")[["name", "numplays"]]
                .sort_values("numplays", ascending=True)
            )
            fig_plays = px.bar(
                top_played, x="numplays", y="name",
                orientation="h", template=THEME["plotly_tmpl"],
                color="numplays",
                color_continuous_scale=[[0, "#2e2b36"], [1, "#c8a96e"]],
            )
            fig_plays.update_layout(
                paper_bgcolor=THEME["plot_paper"], plot_bgcolor=THEME["plot_bg"],
                font_color=THEME["plot_font"], height=280,
                xaxis_title="Plays", yaxis_title="",
                coloraxis_showscale=False, showlegend=False,
                margin=dict(t=20, b=40, l=10, r=10),
            )
            chart_axes(fig_plays, ygrid=False)
            st.plotly_chart(fig_plays, use_container_width=True)

    # Plays by publication year
    _year_df = df[df["year_int"].notna() & (df["numplays"] > 0)].copy()
    _year_df = _year_df[_year_df["year_int"] >= 1990]
    plays_by_year = (
        _year_df.groupby("year_int")["numplays"]
        .sum()
        .reset_index()
        .rename(columns={"year_int": "Year", "numplays": "Total plays"})
        .sort_values("Year")
    )
    if not plays_by_year.empty:
        st.markdown("##### Total plays by publication year (since 1990)")
        fig_year = px.bar(
            plays_by_year, x="Year", y="Total plays",
            template=THEME["plotly_tmpl"],
            color="Total plays",
            color_continuous_scale=[[0, "#2e2b36"], [1, "#c8a96e"]],
        )
        fig_year.update_layout(
            paper_bgcolor=THEME["plot_paper"], plot_bgcolor=THEME["plot_bg"],
            font_color=THEME["plot_font"], height=260,
            coloraxis_showscale=False, showlegend=False,
            margin=dict(t=20, b=40, l=40, r=10),
        )
        chart_axes(fig_year, ygrid=True)
        st.plotly_chart(fig_year, use_container_width=True)
