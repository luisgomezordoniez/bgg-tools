"""Every AppTest uses the shared APP_TIMEOUT (the old 60 s made the suite flaky)."""
import configparser
import glob
import os
import re

from apptest_timeout import APP_TIMEOUT

HERE = os.path.dirname(os.path.abspath(__file__))


def test_every_apptest_uses_app_timeout():
    calls = []
    for path in glob.glob(os.path.join(HERE, "test_*.py")):
        src = open(path, encoding="utf-8").read()
        calls += [(os.path.basename(path), m) for m in re.findall(r"AppTest\.from_\w+\([^\n]*", src)]
    assert calls, "no AppTest found"
    assert [c for c in calls if "default_timeout=APP_TIMEOUT" not in c[1]] == []
    assert APP_TIMEOUT >= 300


def test_hangs_print_stacks_before_the_timeout():
    ini = configparser.ConfigParser()
    ini.read(os.path.join(os.path.dirname(HERE), "pytest.ini"))
    assert 0 < int(ini["pytest"]["faulthandler_timeout"]) < APP_TIMEOUT
