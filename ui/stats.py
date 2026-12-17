"""통계 화면: 방문과 이용, 문제별 점수."""
from __future__ import annotations

from html import escape

import pandas as pd
import streamlit as st

from .common import get_scenarios, get_store, html, link_to, setup_page

MIN_PLAYS = 3  # 이보다 적게 푼 문제는 평균을 믿기 어렵다


def page() -> None:
    setup_page()
    store = get_store()
    scenarios = get_scenarios()
    st.title("통계")
    link_to("practice", "연습으로 돌아가기")
    st.caption("이 컴퓨터에 쌓인 기록이다. 방문은 브라우저를 새로 열거나 새로 고칠 때마다 한 번 센다.")

    totals = store.totals()
    html(
        '<div class="wm-meters">%s</div>'
        % "".join(
            '<div class="wm-meter"><small>%s</small><b>%d</b></div>' % cell
            for cell in [
                ("방문", totals["visits"]),
                ("이용자(별명)", totals["users"]),
                ("끝낸 회차", totals["rounds_finished"]),
            ]
        )
    )
    unfinished = totals["rounds_started"] - totals["rounds_finished"]
    if unfinished:
        st.caption("시작하고 끝내지 않은 회차가 %d개 있다." % unfinished)

    st.markdown("#### 날짜별 추이")
    daily = store.daily()
    if daily:
        frame = pd.DataFrame(daily).rename(
            columns={"date": "날짜", "visits": "방문", "users": "이용자", "rounds_finished": "끝낸 회차"}
        )
        st.bar_chart(frame, x="날짜", y=["방문", "이용자", "끝낸 회차"], stack=False, height=260)
    else:
        st.caption("아직 기록이 없다.")

    st.markdown("#### 문제별 평균 점수")
    stats = store.scenario_stats()
    if not stats:
        st.caption("아직 푼 문제가 없다.")
        return
    st.caption("평균이 낮은 문제부터다. 여럿이 틀리는 문제는 어려운 문제일 수도, 글이 헷갈리는 나쁜 문제일 수도 있다.")
    rows = []
    for stat in stats:
        scenario = scenarios.get(stat["scenario_id"])
        title = scenario["title"] if scenario else stat["scenario_id"]
        rows.append(
            '<div class="wm-row"><span>%s<br><small>%d번 풂 · 만점을 못 받은 비율 %d%%</small></span>'
            "<span>%.1f / %d</span></div>"
            % (escape(title), stat["plays"], round(100 * stat["missed"]), stat["average"], round(stat["max_points"]))
        )
    html("".join(rows))

    st.markdown("#### 가장 많이 틀리는 문제")
    enough = [s for s in stats if s["plays"] >= MIN_PLAYS]
    if not enough:
        st.caption("문제마다 %d번 넘게 풀린 뒤에 보여 준다." % MIN_PLAYS)
        return
    worst = sorted(enough, key=lambda s: (-s["missed"], s["average"]))[:3]
    for stat in worst:
        scenario = scenarios.get(stat["scenario_id"])
        st.markdown(
            "- **%s** — %d번 가운데 %d%%가 만점을 받지 못했다. 평균 %.1f점."
            % (
                scenario["title"] if scenario else stat["scenario_id"],
                stat["plays"],
                round(100 * stat["missed"]),
                stat["average"],
            )
        )
