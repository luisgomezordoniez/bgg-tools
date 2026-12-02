"""One timeout for every AppTest script run.

A run takes 0.2-4 s here, but on a busy machine (the whole suite, other apps,
Streamlit's first import) a run sometimes went past the old 60 s and failed one
random test. 300 s is only a ceiling: passing runs don't wait for it. If a run
really hangs, pytest.ini's faulthandler_timeout prints every thread's stack
first, so the hang can be found.
"""
APP_TIMEOUT = 300
