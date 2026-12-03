"""Open a challenge in an AppTest: the Challenges tab runs only the picked one."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from challenge_list import CHALLENGES, CHALLENGE_KINDS, LOAD_BUTTONS, challenge_of_key, kind_of  # noqa: E402,F401


def open_challenge(at, cid: str):
    """Pick challenge ``cid`` (Kind + Challenge) and rerun."""
    if not ("ch_kind" in at.session_state and at.session_state["ch_kind"] == kind_of(cid)):
        at.session_state["ch_kind"] = kind_of(cid)
        at.run()
    at.selectbox(key="ch_pick").set_value(cid).run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def show(at, key: str):
    """Open the challenge that draws widget ``key``, unless it's already open."""
    cid = challenge_of_key(key)
    if cid and not ("ch_pick" in at.session_state and at.session_state["ch_pick"] == cid):
        open_challenge(at, cid)
    return at
