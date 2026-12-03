"""The Challenges tab's list: which challenges exist, their kind and one-line rule.

Plain data, so app.py and the tests share it. See CHALLENGES.md §3 for the kinds.
"""

# id: (emoji, name, one-line rule, widget-key prefixes). The rule is on the challenge's
# card in the picker and the line under its title. The prefixes cover every widget
# key the challenge draws, so keep_challenge_state() can hold them while hidden.
CHALLENGES = {
    "nxn":        ("🔟", "NxN", "Play N different games N times each.", ("nxn_",)),
    "stair":      ("🪜", "Staircase", "Play one game once, another twice, and so on up to N.", ("sc_",)),
    "hindex":     ("📐", "H-Index", "Reach h games with at least h plays each.", ("hi_",)),
    "fivedimes":  ("🎯", "Five and Dime", "Bring underplayed owned games up to 5 or 10 plays.", ("fd_",)),
    "deepdive":   ("🤿", "Deep Dive", "Take chosen games to high lifetime play counts.", ("dd_",)),
    "diversity":  ("🌈", "Diversity", "Play as many different games as you can.", ("dv_",)),
    "centuries":  ("🗂️", "Centuries", "Play a game from every 100-rank band of the BGG ranking.", ("cen_",)),
    "tty":        ("📆", "Through the Years", "Play a game published in every year of a range.", ("tty_",)),
    "obg":        ("🏛️", "Old but Good", "Play different games published before a cutoff year.", ("obg_",)),
    "fcm":        ("🧬", "Families / Categories / Mechanics",
                   "Play up to 3 games for each family, category or mechanic.", ("fcm_",)),
    "fdz":        ("✏️", "Favorite Designer", "Play several different games by each chosen designer.", ("fdz_",)),
    "expansions": ("🧩", "Expansions", "Play base games with an owned expansion in.", ("ex_",)),
    "magic":      ("🪄", "Magic Number", "Get your owned-but-unplayed count down to 0.", ("mn_",)),
    "calendar":   ("📅", "No Date Without Play", "Log a play on every day of the calendar.", ("cal_", "calp_")),
    "purge":      ("🔥", "Play Purge", "Play or let go of owned games you haven't played lately.", ("purge_", "pp_")),
    "byyear":     ("📊", "Played Each Year", "See which owned games you played in each year.", ("py_",)),
}
# The picker lists the cards in this order (kinds: CHALLENGES.md §3).
CHALLENGE_KINDS = {
    "Play-count": ["nxn", "stair", "hindex", "fivedimes", "deepdive"],
    "Variety": ["diversity", "centuries", "tty", "obg", "fcm", "fdz", "expansions"],
    "Collection health": ["magic"],
    "Tools": ["calendar", "purge", "byyear"],
}
PICKER_KEYS = ("ch_pick",)
# Each challenge's Load button key.
LOAD_BUTTONS = {
    "nxn": "btn_nxn", "stair": "btn_sc", "hindex": "btn_hi", "fivedimes": "btn_fd", "deepdive": "btn_dd",
    "diversity": "btn_dv", "centuries": "btn_centuries", "tty": "btn_tty", "obg": "btn_obg", "fcm": "btn_fcm",
    "fdz": "btn_fdz", "expansions": "btn_ex", "magic": "btn_mn", "calendar": "btn_calendar",
    "purge": "btn_purge", "byyear": "btn_peryear",
}


def kind_of(cid: str) -> str:
    """The kind a challenge is listed under."""
    return next(k for k, ids in CHALLENGE_KINDS.items() if cid in ids)


def challenge_of_key(key: str) -> str | None:
    """The challenge that draws the widget ``key`` (its Load button or a prefixed setting)."""
    for cid, btn in LOAD_BUTTONS.items():
        if key == btn:
            return cid
    for cid, c in CHALLENGES.items():
        if key.startswith(c[3]):
            return cid
    return None
