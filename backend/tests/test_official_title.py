"""For a confirmed O*NET code, occupation.onetTitle must be the official title from the engine's table,
not the text the user typed. inputTitle keeps what the user typed."""
from types import SimpleNamespace

import pandas as pd

from tests.test_native_engine_ml import ML_OK, NativePipeline, post

CODE = "47-2152.00"
OFFICIAL = "Plumbers, Pipefitters, and Steamfitters"
TABLE = pd.DataFrame({"O*NET-SOC Code": [CODE, "35-1011.00"],
                      "Title": [OFFICIAL, "Chefs and Head Cooks"]})


class EchoTitlePipeline(NativePipeline):
    """Mimics the engine for a confirmed code: it echoes the typed title as onet_title."""

    def analyze(self, **kw):
        r = super().analyze(**kw)
        res = {**r.resolution, "input_title": "Plumber", "onet_title": "Plumber", "onet_code": CODE}
        return SimpleNamespace(**{**r.__dict__, "resolution": res})


def make(table=TABLE):
    pipe = EchoTitlePipeline(2.47, ML_OK)
    pipe.datasets = SimpleNamespace(occupation_data=table) if table is not None else SimpleNamespace()
    return pipe


def test_confirmed_code_shows_the_official_title_and_keeps_the_typed_one():
    occ = post(make(), {"jobTitle": "Plumber", "confirmedOnetCode": CODE})[2].json()["occupation"]
    assert occ["onetTitle"] == OFFICIAL
    assert occ["inputTitle"] == "Plumber"
    assert occ["onetCode"] == CODE


def test_scores_are_not_affected_by_the_title_fix():
    j = post(make(), {"jobTitle": "Plumber", "confirmedOnetCode": CODE})[2].json()
    assert j["overall"]["score"] == 2.47 and j["overall"]["source"] == "model" and j["engineScore"] == 41.56


def test_code_missing_from_the_table_keeps_the_engine_title():
    r = post(make(), {"jobTitle": "Plumber", "confirmedOnetCode": "99-9999.00"})[2]
    assert r.status_code == 200 and r.json()["occupation"]["onetTitle"] == "Plumber"


def test_no_title_table_does_not_break_the_analysis():
    r = post(make(table=None), {"jobTitle": "Plumber", "confirmedOnetCode": CODE})[2]
    assert r.status_code == 200 and r.json()["occupation"]["onetTitle"] == "Plumber"


def test_unexpected_table_columns_do_not_break_the_analysis():
    bad = pd.DataFrame({"code": [CODE], "name": [OFFICIAL]})
    r = post(make(bad), {"jobTitle": "Plumber", "confirmedOnetCode": CODE})[2]
    assert r.status_code == 200 and r.json()["occupation"]["onetTitle"] == "Plumber"


def test_no_confirmed_code_leaves_the_engine_resolution_untouched():
    r = post(make(), {"jobTitle": "Plumber"})[2]
    assert r.json()["occupation"]["onetTitle"] == "Plumber"