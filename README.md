# 🎲 BGG Tools

A Streamlit web app for exploring your BoardGameGeek collection.

## Features

- **Collection** — browse your games with ratings, play counts, and summary stats; charts for rating distribution, most-played games, and owned games by publication year
- **Compatibility** — compare your collection with a friend's, including rating correlation, taste match score, and a shared games breakdown
- **Mechanics Explorer** — pick a game and find others in your collection that share its mechanics; sort results by weight, playing time, BGG rating, or least played
- **Tiers** — drag games into an S/A/B/C/D/F tier list (your collection, owned or played games, games first played in a date range, BGG Top N, or the best games of a year); copy it as text or a BGG post, download a PNG, or share a read-only link. Saved in your browser only
- **Challenges** — track your progress on several BGG community challenges (see the [BGG Challenges Guild](https://boardgamegeek.com/guild/3835)):
  - 📅 **No Date Without Play** (was Play Calendar) — cover all 366 day-month combinations across any year
  - 🗂️ **Centuries** — play a game from every band of the BGG ranking: Centuries (100-rank bands down to 2000), Decades (10-rank bands in the top 100) or Millennia (1,000-rank bands, the 🏺 Archaeologist challenge), including played games you don't own
  - 🔥 **Play Purge** — find owned games not played since a cutoff date, candidates to revisit or sell
  - 🎯 **Five and Dime** — track games reaching 5 or 10 plays between a start and end date, or which games *reached* 5 or 10 lifetime plays in that period (and which are closest), with Easy / Normal / Hard / Extreme / Obsessed levels and a copy-ready BGG post (BBCode microbadges)
  - 📊 **Played Each Year** — see a year-by-year breakdown of every game you've played
  - 🔟 **NxN** — play N different games N times each (e.g. 10x10), auto-picked or declared, with an N×N grid
  - 🪜 **Staircase** — 1 play of game A, 2 of game B … up to N, in Casual / Intermediate / Hardcore / Antithetical mode, with a triangle view and your largest completed staircase
  - 📐 **H-Index** — your h-index now and at the start, the cheapest plays to reach the next h (or a target), and a plays-by-rank chart
  - 🌈 **Diversity** — different games played in the period against a level, tagged New To Me / Dusty / Owned, with a cumulative chart
  - 🪄 **Magic Number** — owned games never played, now and at the start, against a checkpoint (reach 0, −25/50/75 %, or a fixed number), plus a priority list
  - 🤿 **Deep Dive** — Quarters (25), Centuries (100), Millennia (1000) and Zero to Hero reached in the period, with levels, a score and the games closest to their next milestone
  - 🧩 **Expansions** — base games with at least one owned expansion: which were played in the period, and which expansions got their own plays
  - 🧬 **Families / Categories / Mechanics** — play games from as many families, categories or mechanics as you can; each game counts once, up to 3 per item
  - 📆 **Through the Years** — a game published in every year from a start year, with owned candidates for the missing years
  - 🏛️ **Old but Good** — different games published before a cutoff year, against Easy 9 … Obsessed 81
  - ✏️ **Favorite Designer** — different games by your favorite designers, x each or all you own
  - Shared filters: **play-count filter** (min/max lifetime plays) in Play Purge and Five and Dime, and an **Include expansions** checkbox on the Collection tab (display only)
  - Planned challenges and their rules are in [CHALLENGES.md](CHALLENGES.md); the task list is in [docs/TASKS.csv](docs/TASKS.csv)

## Setup

### Runtime

The live app runs on **Streamlit Cloud with Python 3.14** (the Python version is chosen in the app's
deploy settings on Streamlit Cloud). `requirements.txt` pins **pandas 3.1.1** and
**numpy 2.5.5**, which work on Python 3.14, so local runs match the Cloud. Use Python 3.11 or newer
locally (the tests also pass on 3.13).

### 1. Clone & install

```bash
git clone https://github.com/YOUR_USERNAME/bgg-tools.git
cd bgg-tools
pip install -r requirements.txt
```

### 2. Run locally

```bash
streamlit run app.py
```

Then open http://localhost:8501 in your browser.

### 3. Enter your BGG API token

Put your BGG application token in `.streamlit/secrets.toml` (this file is git-ignored):

```toml
BGG_TOKEN = "your_token_here"
```

It's only sent to the BGG API. If there's no token, or BGG rejects it, the sidebar shows an error when you click **Load everything**.

You can also set it as an environment variable instead:

```bash
export BGG_TOKEN="your_token_here"
streamlit run app.py
```

## Deploy to Streamlit Community Cloud (free)

1. Push this repo to GitHub
2. Go to [share.streamlit.io](https://share.streamlit.io) and connect your GitHub account
3. Select this repo, set **Main file path** to `app.py`, and click **Deploy**
4. Add your `BGG_TOKEN` under **Settings → Secrets**:

```toml
BGG_TOKEN = "your_token_here"
```

## BGG API Token

This app uses the [BGG XML API2](https://boardgamegeek.com/wiki/page/BGG_XML_API2), which requires a registered application token. You can register at [boardgamegeek.com/using_the_xml_api](https://boardgamegeek.com/using_the_xml_api).
