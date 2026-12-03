---
version: 1
slug: "app-py"
primary_target: "app.py"
related_targets: []
---

# Surface: BGG Tools app (app.py, all tabs)

Scope: whole-app look (theme, sidebar, tabs, stat strips, tables, charts, expanders). Screen element order stays as it is. Mode: Operate.
Audience and job: BGG challenge planners, mostly desktop, some phone, older eyes; decide what to play next, then copy the forum post.
Constraints: Streamlit 1.67 on Streamlit Cloud; light and dark themes both shipped ([theme.light] / [theme.dark]; custom CSS keyed on st.context.theme.type). Emoji in labels are the user's copy and stay. Not too dense: body 16px+.
Unresolved: none.

## Direction contract

THESIS: Progress kept the way a game table keeps score. Refuses the dark analytics dashboard with a gold accent and stat "cards".
OWN-WORLD: Light: white page, pale grey-blue sidebar (#e9eef4), ink #20242c, pen blue #2f5d8a for entries, active tab and primary buttons, score red #c2372f only for plays still needed. Dark: slate #16191f page, #1f232b panels, ink #e9ecf1, pen #7fa8d6, red #ef6b5e. Fira Sans everywhere; tabular numerals only where numbers are compared. Stats sit in a boxed score strip with 2px ink rules and uppercase header cells; tables are ruled score columns; needed plays circled in red.
STORY: The visitor loads their plays, opens a challenge, reads the score strip, sees which games to play next with the needed plays circled, and copies the post.
FIRST VIEWPORT: Sidebar left with username, pen-blue Load everything button, status note. Main: standard tabs underlined in pen blue, pill sub-tabs with the active one filled pen blue, challenge title, rule line, Settings expander, a 4-column boxed score strip with 56px numerals, then the play-next table.
FORM: pick card (my top-ranked grounded candidate, 1 of 7), seed:01045bef4401c9ce
FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
