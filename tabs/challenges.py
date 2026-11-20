"""
tabs/challenges.py — BGG Challenges tab for BGG Tools.
"""
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from theme import THEME, chart_axes


# ── Shared helper ─────────────────────────────────────────────────────────────

def _metric_card(col, label: str, val) -> None:
    col.markdown(
        f'<div class="metric-card"><div class="label">{label}</div>'
        f'<div class="value">{val}</div></div>',
        unsafe_allow_html=True,
    )


# ── Sub-tab renderers ─────────────────────────────────────────────────────────

def _play_calendar(coll) -> None:
    st.markdown("#### 📅 Play Calendar")
    st.markdown(
        "Track which **day-month combinations** you've ever logged a play on, "
        "across all years. The goal: cover every day of the calendar (366 combinations)."
    )
    cc1, cc2 = st.columns(2)
    with cc1:
        cal_start = st.date_input("Fetch plays from", value=pd.Timestamp("2020-01-01"), key="cal_start")
    with cc2:
        cal_end = st.date_input("Fetch plays until", value=pd.Timestamp.today(), key="cal_end")

    if not st.button("Load play calendar", key="btn_calendar"):
        return

    if "all_plays" not in st.session_state or st.session_state["all_plays"].empty:
        st.warning("Click **🎲 Load everything** in the sidebar first.")
        return

    _ap      = st.session_state["all_plays"]
    cal_s    = pd.Timestamp(cal_start)
    cal_e    = pd.Timestamp(cal_end)
    plays_df = _ap[(_ap["date"] >= cal_s) & (_ap["date"] <= cal_e)].copy()

    if plays_df.empty:
        st.info("No plays found in this date range.")
        return

    plays_df["month"] = plays_df["date"].dt.month
    plays_df["day"]   = plays_df["date"].dt.day
    plays_df["mmdd"]  = plays_df["date"].dt.strftime("%m-%d")

    played_mmdds = plays_df["mmdd"].unique()

    all_mmdds = pd.DataFrame({"ref_date": pd.date_range("2024-01-01", "2024-12-31", freq="D")})
    all_mmdds["mmdd"]   = all_mmdds["ref_date"].dt.strftime("%m-%d")
    all_mmdds["month"]  = all_mmdds["ref_date"].dt.month
    all_mmdds["day"]    = all_mmdds["ref_date"].dt.day
    all_mmdds["label"]  = all_mmdds["ref_date"].dt.strftime("%b %d")
    all_mmdds["played"] = all_mmdds["mmdd"].isin(played_mmdds).astype(int)

    plays_per_mmdd = plays_df.groupby("mmdd").size().reset_index().rename(columns={0: "total_plays"})
    all_mmdds = all_mmdds.merge(plays_per_mmdd, on="mmdd", how="left").fillna({"total_plays": 0})
    all_mmdds["total_plays"] = all_mmdds["total_plays"].astype(int)

    days_covered  = int(all_mmdds["played"].sum())
    days_missing  = 366 - days_covered
    total_plays_n = int(plays_df.shape[0])

    m1, m2, m3 = st.columns(3)
    _metric_card(m1, "Days covered",        f"{days_covered} / 366")
    _metric_card(m2, "Days missing",        days_missing)
    _metric_card(m3, "Total plays fetched", total_plays_n)
    st.markdown("")

    fig_cal = px.scatter(
        all_mmdds, x="day", y="month",
        color="total_plays",
        hover_data={"label": True, "total_plays": True, "day": False, "month": False},
        color_continuous_scale=[[0, "#2e2b36"], [0.01, "#5b4a2e"], [1, "#c8a96e"]],
        template=THEME["plotly_tmpl"],
    )
    fig_cal.update_traces(
        marker=dict(size=16, symbol="square"),
        hovertemplate="<b>%{customdata[0]}</b><br>Total plays: %{customdata[1]}<extra></extra>",
    )
    month_names = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]
    fig_cal.update_layout(
        paper_bgcolor=THEME["plot_paper"], plot_bgcolor=THEME["plot_paper"],
        font_color=THEME["plot_font"], height=400,
        xaxis=dict(title="Day", tickmode="linear", tick0=1, dtick=1, showgrid=False),
        yaxis=dict(
            title="", autorange="reversed",
            tickvals=list(range(1, 13)), ticktext=month_names, showgrid=False,
        ),
        coloraxis_colorbar=dict(title="Plays", thickness=10),
        margin=dict(l=50, r=20, t=20, b=40),
    )
    st.plotly_chart(fig_cal, use_container_width=True)
    st.caption("Each cell = a day-month combo. Color = total plays logged on that date across all years. Grey = never played.")

    missing = all_mmdds[all_mmdds["played"] == 0][["label"]].copy()
    missing.columns = ["Date (any year)"]
    if not missing.empty:
        with st.expander(f"Missing day-month combos ({len(missing)})"):
            st.dataframe(missing, use_container_width=True, hide_index=True)


def _centuries(coll) -> None:
    st.markdown("#### 🗂️ Centuries Challenge")
    st.markdown(
        "Play at least one game in each 'century' of the BGG rankings "
        "(1–100, 101–200, …) within the challenge period. Games without a rank are excluded."
    )
    cen1, cen2 = st.columns(2)
    with cen1:
        cen_start = st.date_input("Challenge start date", value=pd.Timestamp("2026-01-01"), key="cen_start")
    with cen2:
        cen_end = st.date_input("Challenge end date", value=pd.Timestamp("2026-12-31"), key="cen_end")

    if not st.button("Load Centuries", key="btn_centuries"):
        return

    if "all_plays" not in st.session_state or st.session_state["all_plays"].empty:
        st.warning("Click **🎲 Load everything** in the sidebar first.")
        return

    _ap       = st.session_state["all_plays"]
    plays_cen = _ap[(_ap["date"] >= pd.Timestamp(cen_start)) & (_ap["date"] <= pd.Timestamp(cen_end))].copy()

    ranked_coll = coll[coll["rank"].notna()][["objectid", "name", "rank"]].copy()
    ranked_coll["rank"] = ranked_coll["rank"].astype(int)

    if ranked_coll.empty:
        st.info("No ranked games found. Make sure you loaded your collection with stats.")
        return

    played_ids = set(plays_cen["objectid"].unique()) if not plays_cen.empty else set()
    ranked_coll["played_in_range"] = ranked_coll["objectid"].isin(played_ids)

    max_rank = int(ranked_coll["rank"].max())
    breaks   = list(range(0, max_rank + 100, 100))
    labels   = [f"{b+1}–{b+100}" for b in breaks[:-1]]
    ranked_coll["century"] = pd.cut(ranked_coll["rank"], bins=breaks, labels=labels, right=True)

    century_summary = (
        ranked_coll.groupby("century", observed=True)
        .agg(
            games_played=("played_in_range", "sum"),
            titles=("name", lambda x: ", ".join(
                ranked_coll.loc[x.index[ranked_coll.loc[x.index, "played_in_range"]], "name"].tolist() or ["—"]
            )),
        )
        .reset_index()
    )
    century_summary.columns = ["Rank range", "Games played", "Played titles"]
    covered   = int((century_summary["Games played"] > 0).sum())
    total_c   = len(century_summary)

    m1, m2, m3 = st.columns(3)
    _metric_card(m1, "Centuries covered",   f"{covered} / {total_c}")
    _metric_card(m2, "Remaining",           total_c - covered)
    _metric_card(m3, "Ranked games played", len(played_ids & set(ranked_coll["objectid"])))
    st.markdown("")

    fig_cent = px.bar(
        century_summary.head(50), x="Rank range", y="Games played",
        hover_data={"Played titles": True},
        template=THEME["plotly_tmpl"],
        color="Games played",
        color_continuous_scale=[[0, "#2e2b36"], [1, "#c8a96e"]],
        title="Games played per rank century (first 50 centuries)",
    )
    fig_cent.update_layout(
        paper_bgcolor=THEME["plot_paper"], plot_bgcolor=THEME["plot_bg"],
        font_color=THEME["plot_font"], height=320,
        xaxis_tickangle=-60, coloraxis_showscale=False,
        margin=dict(t=40, b=80),
    )
    chart_axes(fig_cent)
    st.plotly_chart(fig_cent, use_container_width=True)
    st.dataframe(century_summary, use_container_width=True, hide_index=True)


def _archaeologist(coll) -> None:
    st.markdown("#### 🏺 Archaeologist Challenge")
    st.markdown(
        "Play games spanning the deeper rank tiers (1k–2k, 2k–3k, …) "
        "within the challenge period. A measure of how eclectic your taste is."
    )
    ar1, ar2 = st.columns(2)
    with ar1:
        arch_start = st.date_input("Challenge start date", value=pd.Timestamp("2026-01-01"), key="arch_start")
    with ar2:
        arch_end = st.date_input("Challenge end date", value=pd.Timestamp("2026-12-31"), key="arch_end")

    if not st.button("Load Archaeologist", key="btn_arch"):
        return

    if "all_plays" not in st.session_state or st.session_state["all_plays"].empty:
        st.warning("Click **🎲 Load everything** in the sidebar first.")
        return

    _ap        = st.session_state["all_plays"]
    plays_arch = _ap[(_ap["date"] >= pd.Timestamp(arch_start)) & (_ap["date"] <= pd.Timestamp(arch_end))].copy()

    ranked_coll_a = coll[coll["rank"].notna()][["objectid", "name", "rank"]].copy()
    ranked_coll_a["rank"] = ranked_coll_a["rank"].astype(int)

    if ranked_coll_a.empty:
        st.info("No ranked games found.")
        return

    played_ids_a = set(plays_arch["objectid"].unique()) if not plays_arch.empty else set()
    ranked_coll_a["played_in_range"] = ranked_coll_a["objectid"].isin(played_ids_a)

    max_rank_a = int(ranked_coll_a["rank"].max())
    breaks_a   = [0] + list(range(1000, max_rank_a + 1000, 1000))
    labels_a   = [f"{breaks_a[i]+1:,}–{breaks_a[i+1]:,}" for i in range(len(breaks_a) - 1)]
    ranked_coll_a["tier"] = pd.cut(ranked_coll_a["rank"], bins=breaks_a, labels=labels_a, right=True)

    arch_summary = (
        ranked_coll_a.groupby("tier", observed=True)
        .agg(
            games_played=("played_in_range", "sum"),
            titles=("name", lambda x: ", ".join(
                ranked_coll_a.loc[x.index[ranked_coll_a.loc[x.index, "played_in_range"]], "name"].tolist() or ["—"]
            )),
        )
        .reset_index()
    )
    arch_summary.columns = ["Rank tier", "Games played", "Played titles"]
    covered_a = int((arch_summary["Games played"] > 0).sum())

    m1, m2 = st.columns(2)
    _metric_card(m1, "Tiers covered", f"{covered_a} / {len(arch_summary)}")
    _metric_card(m2, "Remaining",     len(arch_summary) - covered_a)
    st.markdown("")

    fig_arch = px.bar(
        arch_summary, x="Rank tier", y="Games played",
        hover_data={"Played titles": True},
        template=THEME["plotly_tmpl"],
        color="Games played",
        color_continuous_scale=[[0, "#2e2b36"], [1, "#c8a96e"]],
    )
    fig_arch.update_layout(
        paper_bgcolor=THEME["plot_paper"], plot_bgcolor=THEME["plot_bg"],
        font_color=THEME["plot_font"], height=320,
        xaxis_tickangle=-45, coloraxis_showscale=False,
        margin=dict(t=20, b=80),
    )
    chart_axes(fig_arch)
    st.plotly_chart(fig_arch, use_container_width=True)
    st.dataframe(arch_summary, use_container_width=True, hide_index=True)


def _play_purge(coll) -> None:
    st.markdown("#### 🔥 Play Purge")
    st.markdown(
        "Find owned games not played since a cutoff date — "
        "candidates to play again or to sell. Fetches your full play history."
    )
    purge_cutoff = st.date_input(
        "Not played since (cutoff)", value=pd.Timestamp("2025-12-31"), key="purge_cutoff"
    )

    if not st.button("Run Play Purge", key="btn_purge"):
        return

    if "all_plays" not in st.session_state or st.session_state["all_plays"].empty:
        st.warning("Click **🎲 Load everything** in the sidebar first.")
        return

    plays_purge = st.session_state["all_plays"].copy()
    owned_purge = coll[coll["own"] == True][["objectid", "name"]].copy()

    if plays_purge.empty:
        last_played = pd.DataFrame(columns=["objectid", "last_played"])
    else:
        last_played = (
            plays_purge.groupby("objectid")["date"]
            .max().reset_index().rename(columns={"date": "last_played"})
        )

    purge_df = owned_purge.merge(last_played, on="objectid", how="left")
    purge_df["last_played"] = pd.to_datetime(purge_df["last_played"])
    cutoff_dt = pd.Timestamp(purge_cutoff)
    purge_candidates = purge_df[
        purge_df["last_played"].isna() | (purge_df["last_played"] <= cutoff_dt)
    ].copy()
    purge_candidates["last_played"] = purge_candidates["last_played"].dt.strftime("%Y-%m-%d").fillna("Never")
    purge_candidates["bgg_url"]     = "https://boardgamegeek.com/boardgame/" + purge_candidates["objectid"].astype(str)
    purge_candidates = purge_candidates.sort_values("last_played")[["bgg_url", "name", "last_played"]]
    purge_candidates.columns = ["BGG", "Game", "Last played"]

    st.markdown(f"**{len(purge_candidates)} games** not played since {purge_cutoff}:")
    st.dataframe(
        purge_candidates, use_container_width=True, hide_index=True,
        column_config={"BGG": st.column_config.LinkColumn("BGG", display_text="🔗", width="small")},
    )


def _five_dimes(coll) -> None:
    st.markdown("#### 🎯 Five Dimes")
    st.markdown(
        "How many of your games have reached the play target since the challenge start? "
        "Counts all plays from the start date up to today."
    )
    fd1, fd2 = st.columns(2)
    with fd1:
        fd_start  = st.date_input("Challenge start date", value=pd.Timestamp("2026-01-01"), key="fd_start")
    with fd2:
        fd_target = st.number_input("Play target per game", min_value=1, value=5, step=1, key="fd_target")

    if not st.button("Load Five Dimes", key="btn_fd"):
        return

    if "all_plays" not in st.session_state or st.session_state["all_plays"].empty:
        st.warning("Click **🎲 Load everything** in the sidebar first.")
        return

    _ap       = st.session_state["all_plays"]
    plays_fd  = _ap[_ap["date"] >= pd.Timestamp(fd_start)].copy()
    owned_fd  = coll[coll["own"] == True][["objectid", "name"]].copy()

    if plays_fd.empty:
        plays_counts = pd.DataFrame(columns=["objectid", "plays_in_range"])
    else:
        plays_counts = (
            plays_fd.groupby("objectid").size().reset_index().rename(columns={0: "plays_in_range"})
        )

    fd_df = owned_fd.merge(plays_counts, on="objectid", how="left").fillna({"plays_in_range": 0})
    fd_df["plays_in_range"] = fd_df["plays_in_range"].astype(int)
    fd_df["progress"]       = (fd_df["plays_in_range"] / fd_target * 100).clip(upper=100).round(1)
    fd_df["remaining"]      = (fd_target - fd_df["plays_in_range"]).clip(lower=0)
    fd_df["bgg_url"]        = "https://boardgamegeek.com/boardgame/" + fd_df["objectid"].astype(str)

    completed   = int((fd_df["plays_in_range"] >= fd_target).sum())
    in_progress = int(((fd_df["plays_in_range"] > 0) & (fd_df["plays_in_range"] < fd_target)).sum())
    not_started = int((fd_df["plays_in_range"] == 0).sum())

    m1, m2, m3, m4 = st.columns(4)
    _metric_card(m1, "✅ Completed",  completed)
    _metric_card(m2, "🔄 In progress", in_progress)
    _metric_card(m3, "⬜ Not started", not_started)
    _metric_card(m4, "Total owned",   len(fd_df))
    st.markdown("")

    fig_donut = go.Figure(go.Pie(
        labels=["Completed", "In progress", "Not started"],
        values=[completed, in_progress, not_started],
        hole=0.6, marker_colors=["#c8a96e", "#5b8ef5", "#2e2b36"],
        textinfo="label+percent",
    ))
    fig_donut.update_layout(
        paper_bgcolor=THEME["plot_paper"], font_color=THEME["plot_font"],
        height=280, showlegend=False, margin=dict(t=10, b=10),
        annotations=[dict(
            text=f"{completed}/{len(fd_df)}", x=0.5, y=0.5,
            font=dict(size=22, color="#c8a96e"), showarrow=False,
        )],
    )
    st.plotly_chart(fig_donut, use_container_width=True)

    display_fd = fd_df.sort_values("plays_in_range", ascending=False)[
        ["bgg_url", "name", "plays_in_range", "remaining", "progress"]
    ].copy()
    display_fd.columns = ["BGG", "Game", "Plays", "Remaining", "Progress %"]
    st.dataframe(
        display_fd, use_container_width=True, hide_index=True,
        column_config={
            "BGG": st.column_config.LinkColumn("BGG", display_text="🔗", width="small"),
            "Progress %": st.column_config.ProgressColumn(
                "Progress", format="%.0f%%", min_value=0, max_value=100
            ),
        },
    )


def _played_each_year(coll) -> None:
    st.markdown("#### 📊 Played Each Year")
    st.markdown("How many times did you play each game, year by year?")

    py1, py2 = st.columns(2)
    with py1:
        py_start = st.date_input("Start date", value=pd.Timestamp("2020-01-01"), key="py_start")
    with py2:
        py_end = st.date_input("End date", value=pd.Timestamp.today(), key="py_end")

    if not st.button("Load year breakdown", key="btn_peryear"):
        return

    if "all_plays" not in st.session_state or st.session_state["all_plays"].empty:
        st.warning("Click **🎲 Load everything** in the sidebar first.")
        return

    _ap      = st.session_state["all_plays"]
    plays_py = _ap[(_ap["date"] >= pd.Timestamp(py_start)) & (_ap["date"] <= pd.Timestamp(py_end))].copy()

    if plays_py.empty:
        st.info("No plays found in this date range.")
        return

    owned_py      = coll[coll["own"] == True][["objectid", "name"]].copy()
    plays_py["year"] = plays_py["date"].dt.year
    plays_py_owned   = plays_py[plays_py["objectid"].isin(owned_py["objectid"])]

    yearly = (
        plays_py_owned.groupby(["objectid", "game_name", "year"])
        .size().reset_index().rename(columns={0: "plays"})
    )
    name_map = coll.set_index("objectid")["name"].to_dict()
    yearly["game_name"] = yearly["objectid"].map(name_map).fillna(yearly["game_name"])

    pivot = (
        yearly.pivot_table(
            index=["objectid", "game_name"],
            columns="year", values="plays", aggfunc="sum",
        )
        .fillna(0).astype(int).reset_index()
    )
    pivot.columns    = [str(c) for c in pivot.columns]
    pivot["Total"]   = pivot.drop(columns=["objectid", "game_name"]).sum(axis=1)
    pivot            = pivot.sort_values("Total", ascending=False).drop(columns=["objectid"])
    pivot            = pivot.rename(columns={"game_name": "Game"})

    year_cols = [c for c in pivot.columns if c.isdigit()]

    pivot_display = pivot[["Game"] + year_cols].copy()
    for yr in year_cols:
        pivot_display[yr] = pivot_display[yr].apply(lambda v: "✅" if v > 0 else "⬜")
    pivot_display.insert(1, "Years played", pivot[year_cols].gt(0).sum(axis=1).astype(int))
    pivot_display = pivot_display.sort_values("Years played", ascending=False)

    st.dataframe(
        pivot_display, use_container_width=True, hide_index=True,
        column_config={
            "Years played": st.column_config.NumberColumn("Years played", format="%d"),
            **{yr: st.column_config.TextColumn(yr, width="small") for yr in year_cols},
        },
    )

    games_per_year = pivot[year_cols].gt(0).sum().reset_index()
    games_per_year.columns = ["Year", "Distinct games played"]
    fig_py = px.bar(
        games_per_year, x="Year", y="Distinct games played",
        template=THEME["plotly_tmpl"],
        color="Distinct games played",
        color_continuous_scale=[[0, "#2e2b36"], [1, "#c8a96e"]],
        title="Distinct games played per year",
    )
    fig_py.update_layout(
        paper_bgcolor=THEME["plot_paper"], plot_bgcolor=THEME["plot_bg"],
        font_color=THEME["plot_font"], height=280,
        coloraxis_showscale=False, margin=dict(t=40, b=40),
    )
    chart_axes(fig_py)
    st.plotly_chart(fig_py, use_container_width=True)


# ── Main render ───────────────────────────────────────────────────────────────

def render() -> None:
    st.markdown("### 🏆 BGG Challenges")

    if "collection" not in st.session_state or st.session_state["collection"].empty:
        st.info("Load your collection first via the sidebar.")
        return

    coll = st.session_state["collection"]

    (
        sub_calendar, sub_centuries, sub_archaeologist,
        sub_purge, sub_fivedimes, sub_byyear,
    ) = st.tabs([
        "📅 Play Calendar",
        "🗂️ Centuries",
        "🏺 Archaeologist",
        "🔥 Play Purge",
        "🎯 Five Dimes",
        "📊 Played Each Year",
    ])

    with sub_calendar:     _play_calendar(coll)
    with sub_centuries:    _centuries(coll)
    with sub_archaeologist: _archaeologist(coll)
    with sub_purge:        _play_purge(coll)
    with sub_fivedimes:    _five_dimes(coll)
    with sub_byyear:       _played_each_year(coll)
