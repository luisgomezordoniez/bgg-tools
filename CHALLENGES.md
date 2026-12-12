# 🏆 BGG Tools — Challenges Reference

This file is the spec for the **Challenges** tab. It lists every challenge the
app supports or plans to support, with the community rules, the settings each one
needs, how progress is calculated, and which BGG data it depends on.

> **Tip for users:** everything here is calculated from your **BGG logged plays**
> and **BGG collection**. The more carefully you log on BGG, the more accurate your
> progress will be.

## Contents

1. [Global setup options](#1-global-setup-options)
2. [Data sources & gaps](#2-data-sources--gaps)
3. [Challenge overview](#3-challenge-overview)
4. Challenges
   - Play-count challenges: [NxN](#nxn-eg-10x10) · [Staircase](#staircase) · [Lifetime Staircase](#lifetime-staircase) · [H-Index](#h-index) · [Five and Dime](#five-and-dime) · [Deep Dive](#deep-dive)
   - Variety challenges: [Diversity](#diversity) · [Centuries](#centuries) · [Through the Years](#through-the-years) · [Old but Good](#old-but-good) · [Families / Categories / Mechanics](#families--categories--mechanics) · [Favorite Designer](#favorite-designer) · [Expansions](#expansions)
   - Community challenges (need other users' plays): [More/Most Plays](#moremost-plays) · [GHI Support](#ghi-support)
   - Collection-health challenges: [Magic Number](#magic-number) · [K-Index](#k-index) · [K-I Decathlon](#k-i-decathlon) · [Cost Per Play](#cost-per-play) · [Play to Unlock](#play-to-unlock)
   - Tools already in the app: [Play Calendar](#play-calendar) · [Archaeologist](#archaeologist) (now in Centuries) · [Play Purge](#play-purge) · [Played Each Year](#played-each-year)
5. [Suggested build order](#5-suggested-build-order)
6. [Adding a challenge: checklist](#6-adding-a-challenge-checklist)

---

## 1. Global setup options

Every challenge reuses the same settings panel, and each challenge only shows the
settings it needs (see the overview table for which ones).

In code this is `challenge_settings(prefix, show=[...], defaults=..., labels=..., levels=..., scopes=..., games=...)`
in `app.py`. It returns a dict with every setting (hidden ones keep their default), and its widget keys
are `{prefix}_set_<name>`. The ranking snapshot only offers **Live ranks** until Save / Load rankings
(T27) is built. Calculation helpers live in `bgg_logic.py`.

| Setting | Values | Why |
|---|---|---|
| **Start date** | date (default Jan 1 of the current year) | Splits plays into "before the challenge" and "during the challenge". The app also uses it to work out your play counts on the start date. |
| **End date** | date (default Dec 31) | The end of the challenge period. |
| **Count historical plays** | toggle | **Off:** only plays from the start date onwards count (e.g. a 10x10). **On:** your lifetime plays count (e.g. H-Index, Deep Dive, K-Index). Each challenge sets its own default, and the user can change it. |
| **Game scope** | Owned only · All in collection · All played games · All rated games | Plays of games outside your collection (a friend's copy, an event) should still be able to count. |
| **Ranking snapshot** | Live ranks · Ranks saved on the start date | BGG ranks change all year. See below. |
| **Difficulty** | the challenge's levels + **Custom** | Fills in the target from the challenge's levels. Custom lets the user type their own. |
| **Exclusions** | a list of games to leave out | Covers DST (Deferred, Sold or Traded), games you don't have to hand, games you keep but won't play, or a game you've decided to pardon. |
| **Play-count filter** | min / max lifetime plays · include unplayed games | Narrows the game list by lifetime plays, e.g. "under 5", "under 10", or "only games I've played". See below. |
| **Include expansions** | checkbox in the **Collection tab** only (off by default) | A display option for the collection list. Challenges and other tabs always use base games. See below. |

**Play-count filter** (forum request: Olaf Slomp, TA MN).
- *Settings:* **Min lifetime plays** (default 0), **Max lifetime plays** (blank = no limit),
  **Include unplayed games** (on by default).
- *Calculation:* lifetime plays per game come from `all_plays` (`counts_at(today)`), not
  from the collection's `numplays`, so played games outside the collection work too.
  A game is kept when `min ≤ plays ≤ max`. Games with 0 plays are kept only if
  *Include unplayed* is on and the minimum is 0 (a minimum of 1+ means played games only).
  With a minimum of 1+ the *Include unplayed* toggle is disabled, with the caption "Unplayed games are
  excluded because Min lifetime plays is 1 or more."
- *Used by:* Play Purge, Five and Dime, and H-Index once it's built.

**Expansions filter** (forum request: TA MN).
- *Setting:* an **Include expansions** checkbox in the **Collection tab** only, off by default.
  It's a display option: it adds expansions to what that tab shows, with no reload.
- *Data:* **Load everything** fetches base games (`excludesubtype=boardgameexpansion`, as before)
  and, in a second call, the expansions (`subtype=boardgameexpansion`). Expansions are kept in their
  own DataFrame (`st.session_state["expansions"]`, with `is_expansion = True`).
- *Everywhere else* (Challenges, Compatibility, Mechanics) uses base games only, exactly as before.
  A challenge that needs expansions (e.g. the Expansions challenge) reads `expansions` directly.
- *Plays:* expansion plays are logged against the expansion's own `objectid`. Each challenge
  decides whether they count; the overview table's notes say which.

**Ranking snapshot.** BGG doesn't give past rankings, so the app has to save them itself.
- *Version 1:* a **Save rankings** button writes `objectid → rank` for your scope,
  with the date, to a CSV the user downloads. Later, **Load rankings** reads it back.
- *Later:* store snapshots per user (a small database or a GitHub gist).
  This also lets each user save their declared games and settings between visits.

---

## 2. Data sources & gaps

| Data | Where it comes from | Status |
|---|---|---|
| Plays (date, game, quantity) | `/plays`, full history → `all_plays` | ✅ already loaded |
| Collection (own status, user rating, number of plays, year published, rank) | `/collection?stats=1&excludesubtype=boardgameexpansion` → `collection`; `subtype=boardgameexpansion` → `expansions` (separate) | ✅ already loaded; expansions only shown in the Collection tab when its checkbox is on |
| Mechanics, weight, playing time | `/thing?stats=1` → `game_details` (cached 24 h; plays and collection 1 h) | ✅ loaded, but only when a tab asks for it, with a "Game details i/n" progress bar |
| Categories, families, designers | `/thing` `link[@type=boardgamecategory / boardgamefamily / boardgamedesigner]`, read by `parse_thing_details()` in the same request that returns mechanics → `game_details` columns `categories`, `families`, `designers` (tuples), plus `type`, `rank`, `year_int` | ✅ added (T21). `/thing` takes **at most 20 ids** per request (more → 400 "Cannot load more than 20 items"), so details are fetched 20 at a time (`THING_BATCH`) |
| Details for games you played but don't own | **Load everything** stores the ids in `all_plays` that are neither in the collection nor in `expansions` (`unowned_played_ids()` → `played_extra_ids`). Their `/thing` details are fetched **only when a tab needs them** (`ensure_played_extra()`, called via `games_in_scope(..., need_details=True)` with *All played games*; cached 24 h) → `st.session_state["played_extra"]` (`played_extra_games()`: name, year, rank, status *Not in collection*, the T21 link lists) | ✅ added (T20). `games_in_scope(..., extra=)` uses these rows (and owned expansions) for *All played games*, so those games get their real year and rank. Other scopes are unchanged |
| Expansion plays | in `all_plays` (`/plays?subtype=boardgame` returns them too), flagged `is_expansion`; the collection excludes expansions | ✅ checked 2026-11-29 (T19); each challenge chooses whether they count |
| Incomplete plays | `play@incomplete` → `all_plays["incomplete"]` | ✅ stored (T07). Each challenge decides whether these count (`include_incomplete=` in the helpers). Existing tabs still count them. |
| **Acquisition date, price paid** | `/collection?showprivate=1`: **only visible to the logged-in owner** | ❌ the API token can't read this. Use manual entry or a CSV upload instead. Low priority. |

> ✅ **Fixed (T04):** `fetch_collection` used to fill `date_acquired` from the
> `acquiredfrom` attribute, which is the seller or source, not a date (and private).
> Nothing used it, so the column was removed. Acquisition dates will come from
> manual or CSV entry (T28).

---

## 3. Challenge overview

The **Counts** column says which plays count by default: **P** means only plays in
the challenge period, **L** means lifetime plays.

| Challenge | Status | Counts | Scope default | Needs extra data | Priority |
|---|---|:-:|---|---|:-:|
| NxN (10x10) | **built** (T13) | P | All played | — | ⭐⭐⭐ |
| Staircase | **built** (T14) | P | All played | — | ⭐⭐⭐ |
| Lifetime Staircase | planned | L | All played | — | ⭐⭐ |
| H-Index | **built** (T15) | L | All played | — | ⭐⭐⭐ |
| Five and Dime | **exists**; date filter (T11) and level presets (T12) done | L (P optional) | Owned | — | ⭐⭐⭐ |
| Deep Dive | **built** (T18) | L | All played | — | ⭐⭐⭐ |
| Diversity | **built** (T16) | P | All played | — | ⭐⭐⭐ |
| Centuries (+ Decades, Millennia = Archaeologist) | **built** (T26) | P | All played | ranking snapshot (live ranks for now) | ⭐⭐ |
| Through the Years | **built** (T24) | P | All played | year published for unowned games | ⭐⭐ |
| Old but Good | **built** (T25) | P | All played | year published | ⭐⭐ |
| Families / Categories / Mechanics | **built** (T22) | P | Owned / All rated | families, categories (`/thing`) | ⭐⭐ |
| Favorite Designer | **built** (T23) | P | Owned / All played | designers (`/thing`) | ⭐⭐ |
| Expansions | **built** (T19) | P | Owned | owned expansions + their base game (`/thing` inbound link) | ⭐⭐ |
| More/Most Plays | under study | L | All played | **every user's plays per game** (scheduled tally job) | ⭐⭐ |
| GHI Support | under study | L | All played | **every user's plays per game** (scheduled tally job) | ⭐⭐ |
| Magic Number | **built** (T17) | L | Owned | — | ⭐⭐⭐ |
| K-Index | planned | L | Owned | acquisition date (only for the grace period) | ⭐⭐ |
| K-I Decathlon | planned | L | Owned | **acquisition date** | ⭐ |
| Cost Per Play | planned | L | Owned | **price paid** | ⭐ |
| Play to Unlock | planned | L/P | — | goals the user defines | ⭐ |
| Play Calendar · Play Purge · Played Each Year | **exist** (Archaeologist is now part of Centuries) | — | — | — | — |

**Shared filters** (not challenges, but used by several):

| Filter | Status | Used by | Priority |
|---|---|---|:-:|
| Play-count filter (min/max lifetime plays) | **exists** (T09) in Play Purge, Five and Dime and H-Index (T15) | Play Purge, Five and Dime, H-Index | ⭐⭐⭐ |
| Include expansions checkbox | **exists** (T10), Collection tab only, off by default | Collection tab display; other tabs use base games only | ⭐⭐ |

---

## 4. Challenges

### Play-count challenges

#### NxN (e.g. 10x10)
**Rules.** Play N different games N times each during the period. The classic is 10x10,
which is 100 plays. Usually only plays after the start date count.

**Setup:** N (default 10), the period, scope, and how games are picked:
*Auto* (the N most-played games in the period) or *Declared* (the user chooses N games).

**Calculation.** For each game, progress = `min(plays in period, N)`.
Total = Σ progress / N². The challenge is complete when every game has N plays.

**Output:** cards (games complete k/N, plays x/N², plays to go), an N×N grid of
filled squares, and a table with a progress bar for each game.

**Built (T13):** sub-tab 🔟 NxN. Auto picks the N games with the most plays in the period
(ties: lower BGG id first); Declared keeps the chosen games, even unplayed. Code: `nxn_progress()`,
`nxn_summary()` in `bgg_logic.py`.

#### Staircase
**Origin.** Created by Keith Koskie as a more flexible 10x10. Run as a yearly geeklist,
whose current organiser keeps Keith's setup.
Keith's post-generator script: [vkkoskie/staircase-challenge](https://github.com/vkkoskie/staircase-challenge).

**Rules.** Play Game A once, Game B twice, Game C three times, and so on up to N.
A staircase of size N needs N(N+1)/2 plays (size 10 = 55).
Your first staircase must be **at least 10 steps**. Extra staircases can be smaller.
Each staircase has its own size and mode.

**Modes:**

| Rule | Casual | Intermediate | Hardcore | Antithetical |
|---|:-:|:-:|:-:|:-:|
| Games can be removed after the challenge starts | ✅ | ❌ | ❌ | ❌ |
| Count plays retroactively to Jan 1 | ✅ | ❌ | ❌ | ❌ |
| Difficulty level may be increased mid-challenge | ✅ | ✅ | ❌ | ❌ |
| Modified for late starters | ✅ | ✅ | ❌ | ❌ |
| Games can be added after the challenge starts | ✅ | ✅ | ❌ | ❌ |
| Games can be reordered within the staircase | ✅ | ✅ | ✅ | ❌ |
| Excess plays for a slot neither hurt nor help | ✅ | ✅ | ✅ | ✅ |

**Setup:** size N, mode, period, declared games (Intermediate, Hardcore, Antithetical),
the date each game was declared (Intermediate), and a step for each game (Antithetical).

**Calculation.** Sort the eligible games by plays, highest first, and put them on steps
N, N‑1, … 1. (Antithetical keeps each game on the step it was given.)
Step s is full when the game's plays ≥ s.
Progress = Σ `min(plays, s)` / (N(N+1)/2).
In Intermediate, a game's plays only count from its declaration date.

**Output:** a triangle of filled/empty squares with a game name on each row,
a table (Step · Game · Plays · Needed), and the largest staircase you've already
completed (formula below). Later: a "Copy BGG post" button.

**Built (T14):** sub-tab 🪜 Staircase. Casual fills the steps with your most-played games in the
period; Intermediate and Hardcore use declared games (Intermediate counts each game from its
"Declared on" date); Antithetical keeps each declared game on the step you give it. "Largest completed"
uses the period plays of every game in scope in Casual, and only the declared games (with their own
counting dates) in Intermediate, Hardcore and Antithetical. The mode rules about adding, removing or changing games
mid-challenge are up to the player: the app shows the staircase for the games declared now.
Code: `staircase_progress()`, `staircase_summary()`, `largest_staircase()` in `bgg_logic.py`.

#### Lifetime Staircase
**Rules (from Chuck Berry, run by Oicalyptus).** Sort games by lifetime plays,
most first (e.g. 46, 45, 44…). Where the count drops by more than one, there's a
gap. Fill it by playing a game from lower down. The goal is a complete staircase from the top down.

**Calculation.** Let c₁ ≥ c₂ ≥ … be lifetime play counts and T = c₁ the top step.
Step T−k+1 is filled if c_k ≥ T−k+1. The first k where this fails is the first gap.
Largest complete staircase = the largest N where c_k ≥ N−k+1 for every k ≤ N.

**Output:** top step, the first gap and the cheapest way to fill it, the largest
complete staircase, and a chart with the gaps highlighted.

**To confirm:** is the top step always your most-played game? Do expansions count?

**In the app:** the Staircase tab's *Count historical plays* toggle. *Top step to aim for* starts at the
most-played game's lifetime plays; a higher number aims for a taller staircase. Code: `lifetime_staircase()`.
**BGG post:** `[b]Progress: filled/top steps[/b]`, then one row per step from the top: :star: or :nostar: +
TAB + `step s (p plays[, n to go])` + TAB + the game (in italics on a gap). `build_lifetime_staircase_post()`.
The size-N Staircase post: s stars + TAB + `step s` + TAB + game, from the top (`build_staircase_post()`).

#### H-Index
**Rules.** Sort the games you've played by number of plays. Your h-index is the
largest h where your h-th game has at least h plays.
(23, 21, 18, 9, 3 → h = 4.) The goal is to raise it. Lifetime plays count.

**Setup:** target h, historical toggle (on by default), scope.

**Calculation.** h = the largest h where c_h ≥ h. For **h+1**: take the top h+1
games and add up `max(0, h+1 − plays)` to get the cheapest plays still needed.
Also show h at the start date compared with now.

**Output:** current h, h at the start, the target, games to play next (with the plays each
needs), and a chart of plays by rank with the line y = rank.

**Built (T15):** sub-tab 📐 H-Index. Target 0 means h + 1; a bigger target lists every game
still short of it among your top-T games. Use scope *Owned only* (with *Include unplayed*) to let
unplayed owned games count as candidates. With historical off, only plays in the period count and
h at the start is not shown. Code: `h_index()`, `h_index_plan()` in `bgg_logic.py`.

#### Five and Dime
**Exists:** one target applies to every owned game.

**Rules.** Bring underplayed owned games up to 5 or 10 plays.

| Level | Goal |
|---|---|
| Easy | 5 games to 5 plays **or** 5 games to 10 plays |
| Normal | 5 games to 5 plays **and** 5 games to 10 plays |
| Hard | 10 games to 5 plays **or** 10 games to 10 plays |
| Extreme | 10 games to 5 plays **and** 10 games to 10 plays |
| Obsessed | custom count, or all owned-and-played games up to 5 |

**Level presets (built in T12):** a Level selector counts the games at ≥5 and ≥10 plays
(reached in the period with historical on, plays in the period with it off) against the table above.
*Obsessed* is either your own number of games to 5, or every played game in scope to 5 (lifetime
plays at the end date with historical on). *Custom* sets the number of games and whether 5 **or**/**and**
10 is needed. Code: `five_and_dime_goal()` and `FIVE_AND_DIME_LEVELS` in `bgg_logic.py`.
It uses the global historical toggle. The community runs it both ways; **the app defaults to the
lifetime version (Count historical plays ON)**: a game counts when its lifetime plays reach 5 or 10
during the period. Turning the toggle OFF is the alternative: only plays in the period count.

**Start/end date filter** (request: Chuck Berry; **built in T11**). With the historical toggle **on**, the
question becomes "which games *reached* 5 or 10 lifetime plays during the period?"
- *Setup:* start date, end date, target(s) 5 and/or 10, scope (Owned by default), play-count filter.
- *Calculation:* for each game, B = `counts_at(start − 1 day)` and E = `counts_at(end)`.
  A game **reached** target t in the period when `B < t ≤ E`. Games already at t before the
  start don't count again.
- *Output:* games that reached 5 and games that reached 10 in the period (with the date of the
  play that got them there), and the games **closest** to 5 or 10 (smallest `t − E` with `E < t`).
- With the toggle **off** the tab works as before: plays between the start and end dates against the target.
- *Code:* `milestones_in_period()` and `closest_to_targets()` in `bgg_logic.py` (Deep Dive reuses them).
- The past-years bonus (games used in earlier years' challenges) **won't be built** (T38).

**Intro** (every BGG post): an *Intro* text box, empty by default. When it's empty the post has no
intro line; nothing is filled in for you.

**BGG post export** (request: Luis). A **📋 BGG post** expander under the results gives
geeklist / forum BBCode to paste on BGG and then keep updating by hand (copy button + .txt download).
- *Format:* matches `docs/examples/five_and_dime_2025.txt`. Header `[b]<Level> level completed[/b]`
  (or `in progress`), a blank line, the optional Intro (e.g. `I will aim for the normal level.`) and a blank line, then
  the legend: `[microbadge=54118]: Plays from 2025.`, `[microbadge=54120]: Plays from before 2025.`,
  `[microbadge=54126]: New game in 2025.` and `The number next to the game name is the number of plays
  at the start of the year.` (for a period that isn't one calendar year: "in the period" / "the start of
  the period"). The slot badge has no legend line. Each section is `[b]Fives[/b]`, a blank line,
  `[b]Progress: x/y[/b]`, the rows, with a blank line between completed games and candidates.
- *Badges* (editable in **🏷️ BGG post badges**): before the period 54120, in the period 54118,
  new game 54126, slot to play 54116, written as `[microbadge=ID]` separated by spaces.
- *Sections:* `[b]Fives[/b]` / `[b]Dimes[/b]` (selected targets only), each with `[b]Progress: x/y[/b]`
  (y = the level's game count). Row = strip of t badges (min(S, t) before, then min(P, t − that) in period,
  the rest slots) + TAB + name + TAB + S, or the new-game badge when S = 0 (S = plays before the start,
  P = plays in the period).
- *Order:* completed games in the order they reached t, a blank line, then candidates: new games first,
  then S ascending, then name. Uses the tab's scope, exclusions and play-count filter.
- *One section per game* (`five_and_dime_sections()`): a game counts for Fives **or** Dimes, never both.
  Fives completed = S < 5 ≤ E; Dimes completed = S < 10 ≤ E. With both targets, Fives keeps only the
  first *y* games to reach 5, and later ones move up to the Dimes candidates. A game that went from under
  5 to 10+ counts for Dimes, unless Fives is short and Dimes has more than *y*. Fives candidates: E < 5.
  Dimes candidates: S < 10 and E < 10 that started at 5+ **or** reached 5+ by the end date (e.g. Sky Team
  at 4 → 9 in the 2025 post), and aren't already listed under Fives.
- *Code:* `build_five_and_dime_post()` and the reusable `badge_strip()` in `bgg_logic.py`.

#### Deep Dive
**Rules.** Get chosen games to high **lifetime** play counts. A milestone counts in
the year it's **first** reached, even if most of the plays came earlier.
- **Quarter:** 25 lifetime plays. **Century:** 100. **Millennium:** 1000.
- **Zero to Hero:** reaching 100 plays in the same year as the game's first-ever play.
  It counts as a Quarter as well as a Century.

| Level | Quarters | Centuries | Millennia |
|---|:-:|:-:|:-:|
| Easy | 3 | 1 | — |
| Normal | 5 | 2 | — |
| Hard | 10 | 3 (one of them Zero to Hero) | — |
| Ultimate | 15 | 5 (one of them Zero to Hero) | 1 |
| Custom | user's own | user's own | user's own |

**Score (optional):** 1 point per Quarter, 5 per Century, 50 per Millennium.
**Custom option:** count every 25 plays (50, 75, …) as another Quarter, and every 100 (200, 300, …) as another Century.

**Calculation.** For each game: plays before the start date (B) and plays at the end
date (E). A milestone m is reached in the period if B < m ≤ E. Zero to Hero means B = 0
and E ≥ 100. Show the games closest to their next milestone.

**Output:** cards (Q / C / M / Zero to Hero compared with the level target, plus score)
and a table (game, plays at start, plays now, milestones reached, next milestone, plays to go).

**Built (T18):** sub-tab 🤿 Deep Dive, built on `milestones_in_period()`. The *Count every 25 / 100
plays* checkbox is the Custom scoring option (50, 75, … are more Quarters, 200, 300, … more Centuries);
the Custom level lets you set your own Q / C / M / Zero to Hero targets. Code: `deep_dive()`,
`deep_dive_totals()`, `deep_dive_goal()` and `DEEP_DIVE_LEVELS` in `bgg_logic.py`.

---

### Variety challenges

#### Diversity
**Rules.** Play as many **different** games as you can this year. Base games and
standalone expansions count once each. Only plays from this year count, even if you join late.

| Level | Goal |
|---|---|
| Entry | just sign up |
| Easy | as many as you can, plus 3 |
| Normal | 100 different games |
| Hard | Normal + 50, or tougher restrictions |
| Extreme | +50 to +100, or tougher restrictions |
| Obsessed | 250+ games, at least 100 of them new or dusty (365 or more is the stretch goal) |

**Optional restrictions (filters):** owned only · **NTM** (New To Me: first-ever play is
in the period) · **Dusty** (not played in the 3 years before the start) · cap the target at 150, 200, 365 or 500.

**Calculation.** Count distinct `objectid` in the period, then tag each game as
NTM, Dusty, or Owned using the play history before the start date.

**Output:** distinct-games count against the target, a split by tag, a cumulative line chart by date, and a list of games.

**Built (T16):** sub-tab 🌈 Diversity. Levels: Entry 1, **Easy = a number the user types** (prefilled
with the different games in the previous period of the same length + 3), Normal 100, Hard 150, Extreme 200, Obsessed 250 (plus a check for 100
NTM or Dusty games); Custom for any other target (e.g. a 365 or 500 cap). Restrictions: All games,
Owned only, NTM only, Dusty only, NTM or Dusty. Dusty = played before, but not in the 3 years before
the start (a play exactly 3 years before still counts as recent). **Expansion plays are left out by
default** (a *Count expansion plays* checkbox adds them), because standalone expansions can't be told
apart without extra `/thing` calls. Code: `diversity_games()`, `diversity_filter()`,
`cumulative_distinct()`, `diversity_levels()` in `bgg_logic.py`.

#### Centuries
**Exists:** 100-rank bands, using live ranks and collection games only.

**Rules (20 Centuries).** In the year, play one game from each 100-rank band of the
BGG ranking (1–100, 101–200, …) down to rank 2000, which makes 20 bands.
**Extras:** *Decades* (10-rank bands within the top 100) and *Millennia*
(1,000-rank bands below 2000).

**Built (T26):** sub-tab 🗂️ Centuries with a **Bands** choice:
- *Centuries:* 100-rank bands down to rank 2000 by default (20 bands; *Down to rank* changes it, e.g. 3000).
- *Decades:* 10-rank bands in the top 100.
- *Millennia:* 1,000-rank bands from 1,001 down to 10,000, plus one open band for everything deeper.
  This **is the Archaeologist challenge**, which no longer has its own sub-tab.
Every band is listed even when no game in scope falls in it. **Games per band** (default 1; 2 for
Millennia, the Junior Archaeologist) sets how many different games each band needs. A game counts for
its band when it has a play in the period; each band lists its played games (in the order of their
first play) and the unplayed options in scope. Scope defaults to *All played games*, which fetches
`/thing` ranks for played games you don't own (T20). Ranks are live ranks until the ranking snapshot (T27)
exists. Code: `rank_bands()`, `centuries_progress()`, `centuries_summary()` in `bgg_logic.py`.

**BGG post (T51):** a 📋 BGG post expander, formatted like `docs/examples/centuries_2026.txt` (Centuries
and Decades: `:star:` TAB `(1,100]` TAB `[thing=ID][/thing]`, `:nostar:` for a band with no game yet,
`[b][i][c]Challenge completed[/c][/i][/b]` once every band is covered) and `docs/examples/archeology_2026.txt`
(Millennia: one star per game needed, `(1000, 2000]`, bands separated by blank lines). Progress counts games
placed from the data. An optional intro goes first. Code: `build_centuries_post()`.

#### Through the Years
**Rules.** Play a game published in **every year** from a chosen start year up to now.
Expansions count with their own year. Digital plays count with the original game's year.
A major new edition can count with its own year. All plays from this year count, even before you join.

**Setup:** start year, period, whether expansions count.

**Calculation.** Group distinct games played in the period by year published.
A year is covered when it has at least one game.

**Output:** a grid of years (covered or not), each with its games, and a list of missing years.
For each missing year, suggest owned games published that year.

**Built (T24):** sub-tab 📆 Through the Years. First year (default 1995) to last year (default the
end date's year); every year is listed. Scope defaults to *All played games* (years of unowned games come
from `/thing`, T20). *Count expansion plays* (on) counts expansions with their own year. A game counts
with the year BGG lists for it. Code: `through_the_years()` in `bgg_logic.py`.

**BGG post (T49):** like `docs/examples/through_the_years_2026.txt`: `[b]Progress: covered/years[/b]` (with
`: Complete!` once every year is covered), then `:star: 1995 [thing=ID][/thing]` per covered year (the first game
played that year) and `:nostar: 1996 [i]candidates[/i]` (up to 3 owned games) per missing year.
Code: `build_through_the_years_post()`.

#### Old but Good
**Rules.** Pick a cutoff year. Play **different** games published *before* that year
during the challenge year. Digital plays count.

| Easy | Normal | Hard | Extreme | Obsessed |
|:-:|:-:|:-:|:-:|:-:|
| 9 | 18 | 27 | 54 | 81 |

**Calculation.** Count distinct games played in the period with year published < cutoff year.
**Output:** count against the level, a list of games, and owned old games not played yet.

**Built (T25):** sub-tab 🏛️ Old but Good. Cutoff year (default 2000), levels 9 / 18 / 27 / 54 / 81,
scope defaults to *All played games* (years of unowned games from `/thing`). Code: `old_but_good()` in `bgg_logic.py`.

#### Families / Categories / Mechanics
These are three separate BGG geeklists with the same rules, so the app needs **one tool
with a selector**: Family · Category · Mechanic.

**Rules.**
1. Each game can count only once (for one family, category or mechanic).
2. Only plays from this year count.
3. Up to 3 games can count for each family, category or mechanic.

| Easy | Normal | Hard | Insane |
|:-:|:-:|:-:|:-:|
| 25 | 50 | 75 | 100 |

(The level number is how many games are placed in a family, category or mechanic.)

**Setup:** type (Family / Category / Mechanic), scope (**owned only** or **all rated games**),
**games per item you're aiming for** (1, 2, 3…; the cap is 3), level, period.

**Calculation.**
- *Start view:* list every family, category or mechanic found in the chosen scope, with
  its games, so you can see your options.
- *Progress view:* for each item, the games played in the period.
- *Placing games:* a game usually belongs to several items but can count for only one.
  Placing games so the most count is a capacity-k matching problem, solved with a small
  max-flow (built: augmenting paths in `place_games()`).

**Output:** placed games against the level, items filled (k games each) against the total,
and a table that can be expanded per item (Item · Games played · Unplayed options in scope).

**Built (T22):** sub-tab 🧬 Families / Categories / Mechanics with a Type selector. Scope defaults to
*Owned only*; details come from `/thing` (cached 24 h). Placement = a **maximum matching** (augmenting
paths, no extra library; `place_games()`), cap 3 per item: as many games as possible are placed. It replaced
the v1 fewest-options-first fill (2026, Owned only: HoneyCake13 Categories 97 → 98 of 103; the rest unchanged). Code: `game_links()`, `place_games()`, `fcm_challenge()`, `fcm_summary()`.

#### Favorite Designer
**Rules.** Choose favorite designers and play several different games by each.
Online, offline and solo all count. Expansions can count as separate games.

| Level | x games each from… | or all (owned) games from… |
|---|---|---|
| Easy | 1–2 designers | — |
| Normal | 3 designers | — |
| Hard | 4 designers | 1 designer |
| Extreme | 5 designers | 2 designers |
| Obsessed | 7 designers | 3+ designers |

**Setup:** designers (pick from those in your collection), x games each, or "all owned", level, period.
**Calculation.** For each designer: distinct games played in the period, compared with x or with their owned games.
**Output:** a card for each designer (games played / target) and the games left to play.

**Built (T23):** sub-tab ✏️ Favorite Designer. **Load designers** reads the designers of the games in
scope from `/thing` (cached 24 h); then pick designers (sorted by different games played in the period, then
owned), the goal (*x games each*, with an editable number per designer for bonuses like 5x5 + 1, or *All owned
games*) and the level (Easy 1 · Normal 3 · Hard 4 or 1 all-owned · Extreme 5 or 2 · Obsessed 7 or 3 designers).
"(Uncredited)" is ignored. Code: `designer_options()`, `designer_progress()`, `designer_summary()` in `bgg_logic.py`.

**BGG post (T48):** like `docs/examples/designers_2026.txt`: `[b]Progress: counted/needed[/b]`,
`[i]Challenge completed![/i]` once every designer reached their number, the intro, then per designer one star per
game of their target, `[b]Name[/b]:` and the games played as `[thing=ID][/thing]`. A `[b]Candidates[/b]` block
lists the owned games not played yet for designers still short. Code: `build_designer_post()`.

#### Expansions
**Rules.** Get your owned expansions to the table: play base games that have at least one
expansion you own during the period. (Proposed by Luis; level numbers to be set.)

**Setup:** period, scope (owned expansions), whether a play of the base game alone counts or
only a logged play of the expansion itself, and the play-count filter.

**Data.**
- Owned expansions: `/collection?subtype=boardgameexpansion&own=1` (the T10 expansions call).
- Base game of each expansion: `/thing?id=<expansion>` → `link[@type="boardgameexpansion"][@inbound="true"]`
  gives the base game id. An expansion can link to more than one base game; count it once for each.

**Calculation.** Group owned expansions by base game. A base game is **covered** when it has
≥ 1 play in the period (`plays_in_period`). Optionally, an expansion is **played** when its own
`objectid` has ≥ 1 play in the period.

**Output:** cards (base games with owned expansions · covered · expansions played), a table
(Base game · Owned expansions · Base plays in period · Expansions played), and the base games
with expansions that haven't been played yet.

**Does `/plays` return expansion plays? Yes** (checked 2026-11-29 with HoneyCake13). A play logged
against an expansion is returned by `/plays?subtype=boardgame`, because its `<item>` carries both
subtypes (`boardgame` and `boardgameexpansion`): the total was 2,796 plays with and without the
subtype filter, and `subtype=boardgameexpansion` alone returned the 1 expansion play. The play is
logged under the expansion's own `objectid`, not the base game's. `fetch_plays` now stores
`is_expansion` from the subtypes, so challenges can keep or drop these plays.

**Built (T19):** sub-tab 🧩 Expansions. By default a play of the base game covers it; the
*Only count a logged play of the expansion itself* checkbox switches to requiring an expansion play.
The base games come from a cached `fetch_expansion_bases()` (inbound links, then a second `/thing`
call to keep only links that point at base games, not at other expansions; 20 ids per request).
Exclusions and the play-count filter apply to the base games. Code: `expansion_base_links()`,
`expansions_challenge()` in `bgg_logic.py`, `parse_thing_links()` in `bgg_api.py`.

**Levels and BGG post (T46):** levels count **owned expansions played** in the period: Easy 12 · Normal 25 ·
Hard 50 · Extreme 75 · Obsessed 125 · Insanity 250 (or Custom). An expansion counts when it has its own logged
play, or (unless *Only count a logged play of the expansion itself* is on) when one of its base games was played.
The 📋 BGG post follows `docs/examples/expansions_2025.txt`: intro, `[b]Progress: n/level[/b]`, `[b]Complete![/b]`
once reached, the counted expansions numbered in play order (`1. :star: [thing=ID][/thing]`), then
`[b]Candidates:[/b]` and the other owned expansions by name (`:nostar:  Name`).
Code: `EXPANSION_LEVELS`, `expansions_played()`, `build_expansions_post()`.

---

### Collection-health challenges

#### Magic Number
**Rules (12th year).** Your Magic Number is the number of games you **own but have never played**.
The goal is to reach 0 at some point in the year (you don't have to stay there).
**Other ways to take part:**
- **Priority List:** pick specific games and play them all.
- **Checkpoints:** cut the number by 25% (Easy), 50% (Normal) or 75% (Hard), or by a fixed number of games.

You can leave out expansions, games you've only played on someone else's copy, games you
don't have to hand, and DST games.

**Calculation.** Now = owned base games with 0 lifetime plays, minus exclusions.
At the start = owned games with no plays before the start date. This uses the
collection as it is today, because the API doesn't give past ownership.
Reduction % = 1 − now / at start.

**Output:** number now, number at start, reduction against the checkpoint level,
how many Priority List games are done, and the list of unplayed games
(oldest first if acquisition dates are entered).

**Built (T17):** sub-tab 🪄 Magic Number. Checkpoints: Reach 0, Easy −25 %, Normal −50 %, Hard −75 %
(target = floor(start × (1 − share))) or a fixed number of games. A Priority List game is done once it
has a play in the period. Exclusions cover DST, out-of-reach or pardoned games; "played only on
someone else's copy" isn't tracked (BGG plays don't say whose copy). The unplayed list is sorted by
name until acquisition dates exist (T28). Code: `magic_number()`, `magic_checkpoint()` in `bgg_logic.py`.

#### K-Index
**Rules.** K-Index (KI) = the **lowest** lifetime play count among your owned games.
Any unplayed game makes it 0, so the Magic Number has to reach 0 first.
**Options:** leave out expansions, leave out out-of-reach and DST games, a **grace period**
(new games don't count for 1–3 months), core collection only, or count components instead of games.

| Mode | Goal | Suggested grace period |
|---|---|---|
| Casual | keep KI (above 0) and add games to your KI base | 3 months |
| Lagom | raise the KI of a curated collection | 1 month |
| Hardcore | sell all but one game | none |
| Antithetical | sell everything, buy new, play back to your old KI | none |

Milestones are set by the user (e.g. KI 1 / 3 / 5 / 10).

**Calculation.** KI = min(lifetime plays) over owned games, after exclusions and the grace
period. The grace period needs acquisition dates (manual entry or CSV, see Data sources).
To raise KI to k+1, list every game below k+1 and how many plays it needs.

**Output:** KI now, at the start, and the target; games holding it down; plays needed for the next level; Magic Number shown alongside.

#### K-I Decathlon
**Rules (variant of the K-Index).** Group owned games by **acquisition year** (AY).
By the end of the year, games from the previous year need KI ≥ 1, the year before that
KI ≥ 2, and so on. Games owned longer than the oldest group need **KI = 12**
(an average of one play per year). Games bought this year are ignored.
Users can change the number of years, the targets, and exclusions.

**Calculation.** Target for AY = current year − AY, capped at 12 (or a custom table).
For each AY group: KI = the lowest lifetime plays in that group. Show which games are below target.

**Blocked by** acquisition dates. Use a CSV upload or manual entry (objectid, acquired date).

#### Cost Per Play
**Rules.** Choose underplayed games, record what you paid, and play them until the
cost per play drops below the level's limit.

| Easy | Normal | Hard | Extreme | Obsessed |
|:-:|:-:|:-:|:-:|:-:|
| 10 | 5 | 2.50 | 1 | 0.50 (any currency) |

Other ways to measure: cost per hour, or cost per player-hour.

**Calculation.** Cost per play = price / lifetime plays (plays until the game is played once).
Plays needed = ceil(price / limit) − plays.
**Blocked by** price paid, which is private on BGG. Use a CSV upload or manual entry.
**Low priority.**

#### Play to Unlock
**Rules.** You set your own rules: play X (N times, a campaign, every game by a designer,
the whole collection to N plays…) to unlock a purchase.

| Easy | Normal | Hard | Extreme | Obsessed |
|---|---|---|---|---|
| 1 unlock | 3 unlocks | 5 unlocks | ≥80% of purchases unlocked | all purchases unlocked |

**App support (minimal).** The user writes unlock rules in a fixed form, for example
"game G reaches N plays (lifetime or in the period)" or "every owned game by designer D played".
The app shows which rules are met. Scenario and campaign rules can't be tracked from BGG
and are checked off by hand.

---

### Community challenges

Both of these need **every user's plays for each game**, not just yours. The app can't fetch
that on demand, so they depend on a scheduled tally job (T34–T35). **Status: under study.**

**Tally job (shared).** `/plays?id=<game>&type=thing`, 100 plays per page, about 5 s between
calls. Skip games above a cap (e.g. 20,000 total plays). Incremental: read newest first and stop
at plays already stored. Start with about 15 participants' games. Needs a registered BGG app
token and a check of the XML API terms for bulk use (T34). Results are cached as
`objectid → {username → plays}`.

#### More/Most Plays
**Rules (request: Chuck Berry).** For each game you play, where do you rank among all BGG users
by number of logged plays? Aim to be the top logger, or in the top 10, for as many games as you can.
This brings back the old *Bootleby Report*.

**Calculation.** For each game in scope, rank = 1 + the number of users with more plays than you
(ties share a rank). Count games where rank = 1, rank ≤ 10, and so on.

**Output:** cards (games where you're #1 · top 10 · top 100), a table (Game · Your plays ·
Your rank · Top logger's plays · Plays to the next rank).

#### GHI Support
**Rules (request: Chuck Berry).** A game's **GHI** (Game H-Index) is the largest h where h users
have each logged at least h plays of it. You "support" a game when your plays ≥ its GHI.
The goal is to support as many games as you can.

**Calculation.** For each game: sort users' play counts descending; GHI = the largest h with
c_h ≥ h. Supported when your plays ≥ GHI. Plays to support = `max(0, GHI − your plays)`.

**Output:** supported games against the total in scope, and the unsupported games closest to their GHI.

---

### Tools already in the app

#### Play Calendar
Cover all 366 day–month dates in any year. Shows a heatmap and the missing dates.
Settings: a date range.

**BGG post** (like `docs/examples/play_calendar_2026.txt`, set up at the top of *📋 BGG post*): the challenge
lists your **missing dates**, every day-month (Feb 29 included, even in a non-leap year) with no play logged before
the challenge start, any year. ⭐ = a play on that date in the challenge, up to *Plays per date* (default 3); a date is
completed when it reaches that number. Goal = *% of missing dates* (default 50 %, rounded up). Post: intro,
`Progress: completed/goal`, two blank lines, then per missing date a badge + TAB + `jan-17` + TAB + the stars
(:nostar: for the rest), months separated by a blank line. Badges: 39148 completed, 39149 still missing (editable).
Code: `play_calendar_days()`, `play_calendar_goal()`, `build_play_calendar_post()`.

#### Archaeologist
1,000-rank bands below the top 1,000. **Merged into Centuries (T26)** as its *Millennia* option.

#### Play Purge
Owned games not played since a cutoff date, for playing again or selling.
Supports the play-count filter (e.g. "not played since 2024 **and** under 5 lifetime plays").
Cutoff: **Not played in the last N years** (default N = 1 → Dec 31 two years back, e.g. 2024-12-31 in 2026:
games not played last year; `purge_cutoff()`) or a **custom date**.

**BGG post** (like `docs/examples/play_purge_2026.txt`, set up at the top of *📋 BGG post*): exactly the list on
screen, i.e. the games in scope that pass the play-count filter (lifetime plays before the challenge start) and,
at the challenge start, haven't been played since the cutoff, grouped under the **year of their last play**
(`[b]2023[/b]`; never-played games under `[b]Never played[/b]` first), each `:star:` (played in the challenge) or
`:nostar:` + TAB + name. Header: the optional Intro and `[b][i]Progress: played/goal[/i][/b]` (goal typed, or half the list). Keep / Purge notes stay
manual. Code: `play_purge_list()`, `build_play_purge_post()`.

#### Played Each Year
A ✅/⬜ grid of years played for each owned game, and distinct games per year.

#### Tier list (Tiers tab)
Drag games into ranked tiers (S/A/B/C/D/F by default) and share the result. Not a challenge: no levels, no goal.
Code: `tierlist.py` (pure, tested in `tests/test_tierlist.py`), `tier_board.py` (the board), the Tiers tab in `app.py`.

**Sources.** Uses the data Load everything already fetched (no extra BGG calls except covers for Top N / by year):
1. *All games in collection* · 2. *Games I own* · 3. *All games I've played* (logged plays, in the collection or not).
4. *First played in a date range*: a game is in when its **earliest logged play of all time** falls in the range.
   A game first played before the range and replayed inside it is **out**. Incomplete plays count as plays.
5. *BGG Top N* (20 / 50 / 100) from the newest monthly snapshot `data/ranks/monthly/YYYY-MM-01.csv` (a note says its date).
6. *By year published*: one year or a range, the top N of those years by rank in the same snapshot; unranked games
   are not in the snapshot, so they are left out.
Options on 1–4: *Include expansions* (off), *Minimum plays* (lifetime logged plays, 0), *Year published* (from–to),
*Designer* (any of the picked designers; from the `/thing` details). The username is checked with `/user` first.

**Board.** Tiers can be renamed, recoloured, added, deleted (their games go back to the pool) and reordered.
The × on a game (or Delete) takes it off the list; *Put them back* or *Reset* returns it to the pool.
Undo / redo / reset (Reset also brings back the games taken off). Loading again (sidebar, *Refresh from BGG*)
keeps every placement; new games go to the pool, games no longer in the source are dropped. Saved per username + source in the browser (localStorage).

**Share.** The link carries the list in `?tl=` (JSON → zlib → base64url): tier names, colours and game ids, plus a title.
Opening it shows a read-only board; covers and names are read from `/thing` (cached).

**Export** (in this order). A PNG drawn on the server like the board in the app, light or dark (covers fetched and
cached there), a BGG post (`[b][bgcolor=#ff7f7f] S [/bgcolor][/b]` then the games, as
`[thing=ID][/thing]` links or plain names), text (`S: Ra, Azul`), and the share link. The PNG credits BoardGameGeek
under the board.

### BGG posts for the play-count and variety challenges (Part 2)

Every one (Deep Dive included) has a **📋 BGG post** under its results, with the post's own settings at its top: *Intro* (empty by
default: no intro line), *Game names as BGG links* (off = plain names, on = `[thing=ID][/thing]`), and the
*Done* / *To-do* symbols (`:star:` / `:nostar:` by default; an emoji code or a microbadge id). Shape: optional
Intro, `[b]Progress: x/y[/b]`, then one row per game = symbols + TAB + extra info + TAB + name; sections in
`[b]…[/b]`. Progress always shows the real count, even past the target (e.g. `[b]Progress: 21/18[/b]`). Builders in `bgg_logic.py` (pure, tested in `tests/test_challenge_posts.py`):

| Challenge | Rows (symbols · extra · name) | Progress | Builder |
|---|---|---|---|
| NxN | N stars · plays · game; unpicked games = N to-do | counted plays / N² | `build_nxn_post` |
| Staircase | s stars · `step s` · game, from the top | counted / N(N+1)/2 | `build_staircase_post` |
| Lifetime Staircase | one symbol · `step s (p plays[, n to go])` · game (italics on a gap) | steps filled / top step | `build_lifetime_staircase_post` |
| H-Index | top-h games, below h first (fewest missing plays first): to-do · game · missing plays (`[microbadge=ID] N` with the *Missing plays microbadge* setting, else `N to go`); then done · game for the games at h | games at h / h | `build_h_index_post` |
| Diversity | done · NTM / Dusty / nothing · game, by first play; *Slots left* in rows of 10 | games / target | `build_diversity_post` |
| Magic Number | done · first play · game, then to-do · game for the still unplayed | first plays / start − checkpoint | `build_magic_number_post` |
| Old but Good | done · year · game, then a to-do row per open slot | games / target | `build_old_but_good_post` |
| Families / Categories / Mechanics | `[b]item[/b]` sections: done · game, to-do slots up to games per item; the first lists up to 3 options in italics | games placed / level | `build_fcm_post` |
| Played Each Year | `[b]k years (from–to)[/b]` sections, longest streak first: done / to-do · game | played this year / M (or all) | `build_played_each_year_post` |

---

## 5. Suggested build order

1. **Shared building blocks:** the global settings panel; `plays_in_period()` and
   `counts_at(date)`; the `incomplete` column; the scope filter.
2. **Quick wins using data the app already has:** NxN, Staircase, H-Index, Diversity,
   Magic Number, Deep Dive, Five and Dime date filter and level presets, Expansions.
3. **More `/thing` data** (categories, families, designers, plus details for unowned played games):
   Families / Categories / Mechanics, Favorite Designer, Through the Years, Old but Good,
   the Centuries extension.
4. **Ranking snapshot** (CSV saved and loaded).
5. **Manual or CSV entry of acquisition date and price:** K-Index grace period,
   K-I Decathlon, Cost Per Play.
6. Lifetime Staircase, Play to Unlock.
7. **All users' plays** (app token + scheduled tally job): More/Most Plays, GHI Support.

---

## 6. Adding a challenge: checklist

1. Write the rules, settings and calculation in this file first.
2. Add it to `challenge_list.py`: an entry in `CHALLENGES` (emoji, name, one-line rule, widget-key
   prefixes), its id in one of the `CHALLENGE_KINDS` (Play-count · Variety · Collection health · Tools)
   and its Load button key in `LOAD_BUTTONS`. Then add an `if ch == "<id>":` block in
   **TAB 4 — Challenges**: only the challenge whose card is picked runs (cards are listed in `CHALLENGE_KINDS` order).
3. Give every widget a unique `key=` that starts with one of the challenge's prefixes (`nxn_`, `sc_`,
   `hi_`, …): `keep_challenge_state()` uses them to hold its settings while another challenge is open.
4. Follow the shared layout, in this order:
   1. `challenge_header(ch)`: the title and one-line rule;
   2. `challenge_settings(prefix, ..., note="<full rules>")` (⚙️ Settings), with the challenge's own
      settings drawn inside `with settings_box(prefix):`;
   3. the Load button, with **all** of the logic inside the guard's `else`:
   ```python
   if load_button("Load X", "btn_x"):
       _problem = plays_problem(
           st.session_state.get("all_plays"), st.session_state.get("plays_error")
       )
       if _problem:
           getattr(st, _problem[0])(_problem[1])  # not loaded / failed / no plays logged
       else:
           ...
   ```
   4. a `metric_cards([...])` row, then the results;
   5. `post_box(lambda cfg: build_x_post(..., cfg), file_name, key, settings=lambda: post_settings(key))`
      last: the post's own settings (intro, links, symbols, badges) are drawn inside 📋 BGG post.
   `test_every_challenge_has_the_same_five_parts` checks the order.
5. Use the shared look: `THEME[...]` / `INK[...]` colours, `_chart_axes(fig)`,
   and a `LinkColumn` to `boardgamegeek.com/boardgame/<id>`.
6. Update the overview table here and the Challenges list in `README.md`.
