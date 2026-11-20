"""
tabs/compatibility.py — Collection Compatibility tab for BGG Tools.
"""
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from scipy.stats import pearsonr

from api import fetch_collection, fetch_game_details
from theme import THEME, chart_axes


def _corr_label(r):
    """
    Thresholds calibrated on 297 real BGG user pairs:
      median r = 0.16, p90 = 0.35, max observed = 0.59
    """
    if r is None:    return "N/A", "#888"
    if r < 0.00:     return "🔴 Very different taste",  "#e05c5c"
    if r < 0.15:     return "🟠 Little overlap",         "#e08c3c"
    if r < 0.30:     return "🟡 Some common taste",      "#c8a96e"
    if r < 0.45:     return "🟢 Similar taste",          "#5bb55b"
    return            "🌟 Very similar taste",            "#c8a96e"


def render() -> None:
    st.markdown("### Collection Compatibility")
    st.markdown("Compare your collection with a friend's — ratings, play counts, and taste overlap.")

    friend_user = st.text_input("Friend's BGG username", placeholder="e.g. Alyssa_Oolacile")
    calc_btn    = st.button("Calculate compatibility")

    if not calc_btn:
        return

    friend_user = friend_user.strip()
    if "collection" not in st.session_state or st.session_state["collection"].empty:
        st.warning("Load your own collection first via the sidebar.")
        return
    if not friend_user:
        st.warning("Enter your friend's username.")
        return

    with st.spinner("Fetching friend's collection…"):
        friend_col = fetch_collection(friend_user)
        if not friend_col.empty:
            ids_f      = tuple(friend_col["objectid"].tolist())
            details_f  = fetch_game_details(ids_f)
            if not details_f.empty:
                name_map_f = details_f.drop_duplicates("objectid").set_index("objectid")
                friend_col["name"] = friend_col["objectid"].apply(
                    lambda oid: (
                        name_map_f.loc[oid, "name"]
                        if oid in name_map_f.index and name_map_f.loc[oid, "name"]
                        else friend_col.loc[friend_col["objectid"] == oid, "name"].values[0]
                    )
                )

    if friend_col.empty:
        st.error(f"Could not fetch collection for **{friend_user}**.")
        return

    A      = st.session_state["collection"]
    B      = friend_col
    user_a = st.session_state["username"]

    full  = pd.merge(A, B, on=["objectid", "name"], suffixes=("_a", "_b"), how="outer")
    inner = pd.merge(A, B, on=["objectid", "name"], suffixes=("_a", "_b"), how="inner")

    both_owned = inner[(inner["own_a"]) & (inner["own_b"])]

    # ── Correlation metrics ───────────────────────────────────────────────────
    full_rated  = full.dropna(subset=["rating_a", "rating_b"])
    r_corr = pearsonr(full_rated["rating_a"], full_rated["rating_b"])[0] if len(full_rated) >= 2 else None

    full_played = full[(full["numplays_a"] > 0) & (full["numplays_b"] > 0)]
    p_corr = pearsonr(full_played["numplays_a"], full_played["numplays_b"])[0] if len(full_played) >= 2 else None

    r_label, r_color = _corr_label(r_corr)
    r_display = f"{r_corr:.2f}" if r_corr is not None else "N/A"
    p_display = f"{p_corr:.2f}" if p_corr is not None else "N/A"

    # ── Summary cards ─────────────────────────────────────────────────────────
    st.markdown("")
    c1, c2, c3, c4, c5 = st.columns(5)
    cards = [
        ("Games in common",     len(inner),   THEME["accent"]),
        ("Games owned by both", len(both_owned), THEME["accent"]),
        ("Rating correlation",  r_display,    r_color),
        ("Plays correlation",   p_display,    THEME["accent"]),
        ("Taste match",         r_label,      r_color),
    ]
    for col, (label, val, color) in zip([c1, c2, c3, c4, c5], cards):
        col.markdown(
            f'<div class="metric-card"><div class="label">{label}</div>'
            f'<div class="value" style="color:{color};font-size:1.3rem">{val}</div></div>',
            unsafe_allow_html=True,
        )

    st.markdown("")

    # ── Charts ────────────────────────────────────────────────────────────────
    if not inner.empty:
        chart_tab1, chart_tab2 = st.tabs(["📊 Rating comparison", "🎮 Plays heatmap"])

        with chart_tab1:
            all_rated_a = A[["name", "rating"]].dropna().copy()
            all_rated_b = B[["name", "rating"]].dropna().copy()

            col_dist, col_heat = st.columns(2)

            with col_dist:
                st.markdown("##### Rating distributions")
                dist_a     = all_rated_a["rating"].round().astype(int).value_counts().reindex(range(1, 11), fill_value=0)
                dist_b     = all_rated_b["rating"].round().astype(int).value_counts().reindex(range(1, 11), fill_value=0)
                dist_a_pct = dist_a / dist_a.sum() * 100
                dist_b_pct = dist_b / dist_b.sum() * 100

                fig_dist = go.Figure()
                fig_dist.add_trace(go.Bar(
                    x=list(range(1, 11)), y=dist_a_pct.values,
                    name=user_a, marker_color="#c8a96e", opacity=0.85,
                    hovertemplate="Rating %{x}: %{y:.1f}%<extra>" + user_a + "</extra>",
                ))
                fig_dist.add_trace(go.Bar(
                    x=list(range(1, 11)), y=dist_b_pct.values,
                    name=friend_user, marker_color="#5b8ef5", opacity=0.85,
                    hovertemplate="Rating %{x}: %{y:.1f}%<extra>" + friend_user + "</extra>",
                ))
                fig_dist.update_layout(
                    barmode="group", template=THEME["plotly_tmpl"],
                    paper_bgcolor=THEME["plot_paper"], plot_bgcolor=THEME["plot_bg"],
                    font_color=THEME["plot_font"], height=320,
                    xaxis=dict(title="Rating", tickvals=list(range(1, 11))),
                    yaxis=dict(title="% of rated games"),
                    legend=dict(orientation="h", y=1.05),
                    margin=dict(t=10, b=40, l=40, r=10),
                )
                chart_axes(fig_dist)
                st.plotly_chart(fig_dist, use_container_width=True)
                st.caption(
                    f"Avg: **{user_a}** {all_rated_a['rating'].mean():.2f} · "
                    f"**{friend_user}** {all_rated_b['rating'].mean():.2f}"
                )

            with col_heat:
                st.markdown("##### Rating agreement heatmap")
                rated_inner = inner.dropna(subset=["rating_a", "rating_b"]).copy()
                if rated_inner.empty:
                    st.info("No shared rated games.")
                else:
                    rated_inner["ra"] = rated_inner["rating_a"].round().astype(int).clip(1, 10)
                    rated_inner["rb"] = rated_inner["rating_b"].round().astype(int).clip(1, 10)
                    heat = rated_inner.groupby(["ra", "rb"]).size().reset_index(name="count")
                    heat_pivot = (
                        heat.pivot(index="rb", columns="ra", values="count")
                        .reindex(index=range(1, 11), columns=range(1, 11))
                        .fillna(0).astype(int)
                    )
                    hover = heat_pivot.apply(
                        lambda col: col.apply(lambda v: f"{v} game{'s' if v != 1 else ''}" if v > 0 else "")
                    )
                    fig_heat = go.Figure(go.Heatmap(
                        z=heat_pivot.values,
                        x=list(range(1, 11)), y=list(range(1, 11)),
                        text=hover.values, texttemplate="%{text}",
                        colorscale=[[0, "#1a1820"], [0.01, "#2e2b36"], [1, "#c8a96e"]],
                        showscale=False,
                        hovertemplate=(
                            f"{user_a}: %{{x}}<br>"
                            f"{friend_user}: %{{y}}<br>"
                            "%{text}<extra></extra>"
                        ),
                    ))
                    fig_heat.add_shape(
                        type="line", x0=0.5, x1=10.5, y0=0.5, y1=10.5,
                        line=dict(color="#555", dash="dot", width=1),
                    )
                    fig_heat.update_layout(
                        template=THEME["plotly_tmpl"],
                        paper_bgcolor=THEME["plot_paper"], plot_bgcolor=THEME["plot_bg"],
                        font_color=THEME["plot_font"], height=320,
                        xaxis=dict(title=f"{user_a} rating", tickvals=list(range(1, 11)), dtick=1),
                        yaxis=dict(title=f"{friend_user} rating", tickvals=list(range(1, 11)), dtick=1),
                        margin=dict(t=10, b=50, l=60, r=10),
                    )
                    st.plotly_chart(fig_heat, use_container_width=True)
                    st.caption("Cells on the diagonal = same rating. Above = friend rated higher, below = you rated higher.")

        with chart_tab2:
            played_inner = inner[(inner["numplays_a"] > 0) | (inner["numplays_b"] > 0)].copy()
            if played_inner.empty:
                st.info("No shared played games to plot.")
            else:
                st.markdown("##### Play count comparison — diverging bar")
                max_a = played_inner["numplays_a"].max() or 1
                max_b = played_inner["numplays_b"].max() or 1
                played_inner["norm_a"]    =  played_inner["numplays_a"] / max_a
                played_inner["norm_b"]    = -played_inner["numplays_b"] / max_b
                played_inner["abs_delta"] = (played_inner["norm_a"] - played_inner["norm_b"]).abs()
                top25 = played_inner.nlargest(25, "abs_delta").sort_values("norm_a")

                fig_plays = go.Figure()
                fig_plays.add_trace(go.Bar(
                    name=user_a, y=top25["name"], x=top25["norm_a"],
                    orientation="h", marker_color="#c8a96e",
                    customdata=top25["numplays_a"],
                    hovertemplate="%{y}: %{customdata} plays<extra>" + user_a + "</extra>",
                ))
                fig_plays.add_trace(go.Bar(
                    name=friend_user, y=top25["name"], x=top25["norm_b"],
                    orientation="h", marker_color="#5b8ef5",
                    customdata=top25["numplays_b"],
                    hovertemplate="%{y}: %{customdata} plays<extra>" + friend_user + "</extra>",
                ))
                fig_plays.add_vline(x=0, line_color="#555", line_width=1)
                fig_plays.update_layout(
                    barmode="overlay", template=THEME["plotly_tmpl"],
                    paper_bgcolor=THEME["plot_paper"], plot_bgcolor=THEME["plot_bg"],
                    font_color=THEME["plot_font"],
                    height=max(380, len(top25) * 24),
                    title="Who plays each game more — top 25 most lopsided",
                    xaxis=dict(
                        tickformat=".0%", tickvals=[-1, -0.5, 0, 0.5, 1],
                        ticktext=[f"← {friend_user}", "50%", "Equal", "50%", f"{user_a} →"],
                        zeroline=True, zerolinecolor="#555",
                    ),
                    yaxis_title="",
                    legend=dict(orientation="h", y=1.05),
                    margin=dict(l=10, r=10, t=50),
                )
                chart_axes(fig_plays, xgrid=True, ygrid=False)
                st.plotly_chart(fig_plays, use_container_width=True)
                st.caption("Bars normalised to each person's most-played game. Hover for actual counts.")

    # ── Shared games table ────────────────────────────────────────────────────
    st.markdown("#### All shared games")
    if inner.empty:
        st.info("No games in common.")
    else:
        table = inner[["name", "rating_a", "numplays_a", "rating_b", "numplays_b"]].copy()
        table["Δ Rating"] = (table["rating_a"] - table["rating_b"]).round(1)
        table["Δ Plays"]  = (table["numplays_a"] - table["numplays_b"]).astype("Int64")
        table.columns = [
            "Game",
            f"{user_a} Rating", f"{user_a} Plays",
            f"{friend_user} Rating", f"{friend_user} Plays",
            "Δ Rating", "Δ Plays",
        ]
        st.dataframe(
            table, use_container_width=True, hide_index=True,
            column_config={
                f"{user_a} Rating":      st.column_config.NumberColumn(format="%.1f"),
                f"{friend_user} Rating": st.column_config.NumberColumn(format="%.1f"),
                "Δ Rating":              st.column_config.NumberColumn(format="%.1f"),
            },
        )

    # ── Each-only tables ──────────────────────────────────────────────────────
    only_a_mask = full["objectid"].isin(A["objectid"]) & ~full["objectid"].isin(B["objectid"])
    only_a      = full[only_a_mask][["name", "rating_a", "numplays_a"]].copy()
    only_a.columns = ["Game", "Your Rating", "Your Plays"]

    only_b_mask = full["objectid"].isin(B["objectid"]) & ~full["objectid"].isin(A["objectid"])
    only_b      = full[only_b_mask][["name", "rating_b", "numplays_b"]].copy()
    only_b.columns = ["Game", "Their Rating", "Their Plays"]

    played_only_a = full[
        (full["numplays_a"].fillna(0) > 0) & (full["numplays_b"].fillna(0) == 0)
    ][["name", "numplays_a", "rating_a"]].copy()
    played_only_a.columns = ["Game", "Your Plays", "Your Rating"]

    played_only_b = full[
        (full["numplays_b"].fillna(0) > 0) & (full["numplays_a"].fillna(0) == 0)
    ][["name", "numplays_b", "rating_b"]].copy()
    played_only_b.columns = ["Game", "Their Plays", "Their Rating"]

    col_exp1, col_exp2 = st.columns(2)
    with col_exp1:
        with st.expander(f"Only in your collection ({len(only_a)})"):
            st.dataframe(only_a.sort_values("Game"), use_container_width=True, hide_index=True)
        with st.expander(f"Only played by you ({len(played_only_a)})"):
            st.dataframe(played_only_a.sort_values("Your Plays", ascending=False), use_container_width=True, hide_index=True)
    with col_exp2:
        with st.expander(f"Only in {friend_user}'s collection ({len(only_b)})"):
            st.dataframe(only_b.sort_values("Game"), use_container_width=True, hide_index=True)
        with st.expander(f"Only played by {friend_user} ({len(played_only_b)})"):
            st.dataframe(played_only_b.sort_values("Their Plays", ascending=False), use_container_width=True, hide_index=True)
