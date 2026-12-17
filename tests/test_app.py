"""화면을 실제로 돌려 본다. 방문 집계가 다시 그릴 때마다 늘지 않는지, 한 회가 끝까지 가는지."""
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from whichmodel import content
from whichmodel.store import Store

APP = "app.py"


@pytest.fixture
def db(tmp_path, monkeypatch):
    path = tmp_path / "app.db"
    monkeypatch.setenv("WHICHMODEL_DB", str(path))
    st.cache_resource.clear()  # 앞선 테스트가 열어 둔 저장소를 버린다
    yield path
    st.cache_resource.clear()


def open_app():
    return AppTest.from_file(APP, default_timeout=30).run()


def best_picks(scenario, facts):
    return max(content.all_paths(scenario, facts), key=lambda picks: content.walk(scenario, picks, facts)["points"])


def test_visit_is_counted_once_per_session(db):
    at = open_app()
    assert Store(db).totals()["visits"] == 1
    at.run()
    at.text_input[0].set_value("집계").run()
    at.button[0].click().run()
    at.run()
    assert not at.exception
    assert Store(db).totals()["visits"] == 1

    open_app()  # 다른 브라우저 세션
    assert Store(db).totals()["visits"] == 2


def test_round_needs_a_nickname(db):
    at = open_app()
    at.button[0].click().run()
    assert "round" not in at.session_state
    assert any("별명" in w.value for w in at.warning)
    assert Store(db).totals()["rounds_started"] == 0


def test_full_round_on_the_best_path_scores_seventy(db, facts, scenarios):
    at = open_app()
    at.text_input[0].set_value("만점").run()
    at.button[0].click().run()
    for _ in range(7):
        rnd = at.session_state["round"]
        scenario = scenarios[rnd["ids"][rnd["index"]]]
        for pick in best_picks(scenario, facts):
            if "model" in pick:
                at.radio[0].set_value(pick["model"]).run()
                at.button[0].click().run()
                at.radio[0].set_value(pick["effort"]).run()
            else:
                at.radio[0].set_value(pick["option"]).run()
            at.button[0].click().run()  # 맡기기 → 결과 화면
            assert not at.exception
            at.button[0].click().run()  # 다음 수, 다음 문제, 결과 보기
        assert not at.exception

    assert at.session_state["round"]["finished"]
    assert any("70" in m.value for m in at.markdown)
    store = Store(db)
    assert [(r["score"], r["max_score"]) for r in store.finished_rounds("만점")] == [(70, 70)]
    assert store.totals() == {"visits": 1, "users": 1, "rounds_started": 1, "rounds_finished": 1}

    at.button[0].click().run()  # 한 회 더 풀기
    assert not at.exception
    assert at.session_state["round"]["index"] == 0
    assert len(at.session_state["round"]["before"]) == 1
