# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Streamlit (Python), deployed on Streamlit Community Cloud (Python 3.14). Confirmed as a fixed constraint for the UI redesign: restyling happens through Streamlit theming, injected CSS and layout, not a framework change. App code lives in `app.py`; pure calculation in `bgg_logic.py`; BGG XML API client in `bgg_api.py`.

## Users

BoardGameGeek users who plan and track yearly play challenges (Five and Dime, Centuries, Families / Categories / Mechanics, H-Index, NxN, Staircase and the rest listed in `README.md`), many of them active in the BGG Challenges Guild and its forum threads. They are hobbyists of all ages; some have mentioned their "aging eyes". They use it mostly on desktop, sometimes on a phone.

Secondary use: the utility tabs, comparing ratings and plays with a friend (Compare) and finding games in your collection that share mechanics (Mechanics), plus browsing collection stats.

## Product Purpose

A working tool, not a marketing site. A visit goes: enter a BGG username, load collection and plays, pick a challenge, adjust its settings, check progress, and copy a BBCode post (microbadges, done/to-do symbols) to paste into the BGG forum thread.

The job a visit most needs to make easy is **planning the next plays**: seeing what is missing and which games get the user to the next level or target soonest (candidates, priority lists, closest-to-next-milestone, cheapest plays to the next h). Success means a user can open a challenge and know what to put on the table next, then post their progress without hand-editing.

## Positioning

Computes community-challenge progress directly from the user's own BGG logged plays and collection, with each challenge's own rules, levels and settings (start/end date, historical plays, game scope, ranking snapshot, exclusions), and turns it into a forum-ready post in the format the challenge threads expect. Rules and calculations are specified in `CHALLENGES.md`.

## Operating Context

- Data comes only from the BGG XML API2 (needs a registered app token). Loads are slow: the API pages plays with a 1 s delay per 100 plays and allows at most 20 ids per `/thing` request, so a cold load for a heavy user can take minutes; later loads are cached. Loading feedback matters.
- Output is pasted into BGG forum threads as BBCode; example posts live in `docs/examples/`.
- Feature requests come from forum members; planned work is tracked in `docs/TASKS.csv`.

## Capabilities and Constraints

- Tabs: Collection, Compare, Mechanics, Challenges (one sub-tab per challenge, each with a ⚙️ Settings panel built by `challenge_settings()` and a post builder), Tiers.
- Tiers (tier list): pick a source (whole collection, owned, played, first played in a date range, BGG Top N, by year published), drag games into S/A/B/C/D/F tiers, then copy it as text or a BGG post, download a PNG, or share a read-only link. Rules in `CHALLENGES.md` § Tier list.
- Shared settings vocabulary: Start date, End date, Count historical plays, Game scope (Owned only · All in collection · All played games · All rated games), Ranking snapshot (Live ranks · Jan 1 snapshot), Difficulty levels + Custom, Exclusions, Play-count filter, Include expansions (Collection tab only).
- Streamlit limits what can be restyled: widgets are Streamlit/BaseWeb components, layout is top-to-bottom reruns, custom HTML goes through `st.markdown(..., unsafe_allow_html=True)`.

## Brand Commitments

- Name: **BGG Tools**.
- Challenge names and level names follow the community's own terms (e.g. Easy / Normal / Hard / Extreme / Obsessed).

## Evidence on Hand

- Real example forum posts: `docs/examples/*.txt`.
- Challenge rules and settings spec: `CHALLENGES.md`.
- No testimonials, user counts or press exist; do not invent them.

## Product Principles

1. Planning first: every challenge view should answer "what should I play next?" before anything else.
2. Trust the numbers: progress is computed from the user's BGG data with visible rules and settings; never hide how a count was reached.
3. Readable for every eye: generous text size and strong contrast beat density.
4. Forum-ready output: the BBCode post must paste cleanly with no hand-editing.
5. Respect the wait: BGG loads are slow, so show progress and never make the user reload needlessly.

## Accessibility & Inclusion

Users of all ages, including people with reduced vision: aim for WCAG 2.2 AA contrast at minimum, comfortable base font size, and no meaning carried by colour alone (done/to-do symbols already pair with text). Must remain usable on a phone width.

## Tone

Friendly and plain, like a helpful guild member. Short labels, no marketing copy. Use the community's terms for challenges, levels and
symbols.

## Accessibility

Readability first: good contrast in light and dark themes, body text never small, no information carried by colour alone (users mention
"aging eyes"). Keyboard usable; works at phone width.

## Brand Boundaries

BGG Tools is an independent community tool, not affiliated with BoardGameGeek. Don't imitate BGG's logo, colours or layout. Keep any
attribution the BGG XML API terms require (check them).

## Non-goals

No user accounts or logins, no storing user data beyond the session/cache, no social features. One maintainer: prefer simple, maintainable layouts over custom components.

Two deliberate exceptions, both for the Tiers tab: the tier board is a custom component (plain JS, no build step), because no Streamlit widget drags covers between rows by mouse, touch and keyboard; and a tier list is saved in the visitor's own browser (localStorage), never on the server. A shared tier list travels inside its link (compressed in the URL), so nothing is stored anywhere else.