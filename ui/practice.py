"""연습 화면: 시작, 문제 풀기, 한 회의 결과."""
from __future__ import annotations

import random
from html import escape

import streamlit as st

from whichmodel import content, quiz, render
from whichmodel.labels import DOMAIN_KO, TYPE_KO
from whichmodel.store import NICKNAME_MAX, clean_nickname

from .common import get_facts, get_scenarios, get_store, html, link_to, scroll_to_top, setup_page

DOMAINS = ["all", "general", "dev"]
EXAMPLE_NOTE = "문서의 기준에 따라 미리 써 둔 예시 결과다. 실제로 재 본 값이 아니다."


def page() -> None:
    setup_page()
    scroll_to_top()
    rnd = st.session_state.get("round")
    if rnd is None:
        start_screen()
    elif rnd["finished"]:
        summary_screen()
    else:
        question_screen()


# ── 시작 화면 ────────────────────────────────────────────────


def start_screen() -> None:
    facts = get_facts()
    store = get_store()
    st.title("which-model")
    st.markdown(
        "**이 일에는 어떤 Claude 모델을, 어떤 추론도로 쓸까?** 상황을 읽고 직접 골라 본 뒤 "
        "그 선택의 결과와 고르지 않은 길의 결과를 견주어 보는 연습이다. 한 회는 %d문제다." % quiz.ROUND_SIZE
    )
    with st.expander("처음이라면: 모델과 추론도"):
        st.markdown(
            "- **모델**은 Claude의 종류다. 큰 모델일수록 어려운 일을 잘하지만 느리고 비싸다. "
            "작은 것부터 %s 순서다.\n"
            "- **추론도**(effort)는 Claude가 한 가지 일에 얼마나 공을 들일지 정하는 설정이다. "
            "높을수록 더 오래 생각하고 더 많이 읽고 더 확인한다. 낮은 것부터 %s 순서다.\n"
            "- **맥락**은 Claude에게 준 지시문, 자료, 연결해 둔 도구를 통틀어 이르는 말이다.\n"
            "- 정답 하나를 맞히는 시험이 아니다. 고른 길마다 점수가 있고, 한 문제는 10점이다. "
            "과하게 고르면 비용 때문에, 부족하게 고르면 품질 때문에 깎인다."
            % (", ".join(m["name"] for m in facts.models), ", ".join(facts.effort_ids))
        )
        st.caption(
            "기준은 Anthropic이 공개한 문서(%s 확인)를 풀어 쓴 것이고, 모델과 추론도를 고르는 방식은 "
            "Claude Code와 API를 기준으로 했다. Anthropic의 공식 도구가 아니다." % facts.raw["checked_on"]
        )

    nickname = st.text_input(
        "별명",
        value=st.session_state.get("nickname", ""),
        max_chars=NICKNAME_MAX,
        placeholder="기록을 이어 갈 이름",
        help="로그인은 없다. 같은 별명을 적으면 지난 기록과 이어진다.",
    )
    domain = st.radio(
        "분야",
        DOMAINS,
        index=DOMAINS.index(st.session_state.get("domain", "all")),
        format_func=lambda d: {"all": "둘 다", "general": "일반 (글, 문서, 자료)", "dev": "개발 (코드)"}[d],
    )
    name = clean_nickname(nickname)
    if name:
        rounds = store.finished_rounds(name)
        if rounds:
            last = rounds[-1]
            st.caption("%s 님은 %d회를 끝냈다. 지난 회차는 %d / %d점." % (name, len(rounds), last["score"], last["max_score"]))
    if st.session_state.pop("start_error", None):
        st.warning("별명을 적어야 시작할 수 있다.")
    st.button("시작하기", type="primary", width="stretch", on_click=begin_round, args=(nickname, domain))
    link_to("stats", "통계 보기")


def begin_round(nickname: str, domain: str) -> None:
    name = clean_nickname(nickname)
    if not name:
        st.session_state["start_error"] = True
        return
    store = get_store()
    ids = quiz.pick_round(list(get_scenarios().values()), domain, store.play_counts(name))
    st.session_state["nickname"] = name
    st.session_state["domain"] = domain
    st.session_state["round"] = {
        "id": store.start_round(name, domain),
        "nickname": name,
        "domain": domain,
        "ids": ids,
        "index": 0,
        "answers": [],
        "finished": False,
        "before": store.finished_rounds(name),  # 이번 회차와 견줄 지난 회차들
    }
    st.session_state["cur"] = new_question()
    st.session_state["scroll_top"] = True


def new_question() -> dict:
    return {"picks": [], "model": None, "reveal": False}


# ── 문제 풀기 ────────────────────────────────────────────────


def question_screen() -> None:
    facts = get_facts()
    rnd = st.session_state["round"]
    cur = st.session_state["cur"]
    scenario = get_scenarios()[rnd["ids"][rnd["index"]]]
    walk = content.walk(scenario, cur["picks"], facts)

    st.progress((rnd["index"] + (1 if walk["done"] else 0)) / len(rnd["ids"]))
    st.caption(
        "문제 %d / %d · %s · %s"
        % (rnd["index"] + 1, len(rnd["ids"]), TYPE_KO[scenario["type"]], DOMAIN_KO[scenario["domain"]])
    )
    st.subheader(scenario["title"])

    if cur["reveal"]:
        outcome_view(scenario, walk)
        return
    node_id = walk["next_node"]
    node = scenario["nodes"][node_id]
    first = not cur["picks"] and cur["model"] is None
    if first:
        situation(scenario)
    else:
        with st.expander("상황 다시 보기"):
            situation(scenario)
    key = "pick_%d_%d_%s" % (rnd["id"], rnd["index"], node_id)
    if node["kind"] == "model_effort":
        model_effort_view(key)
    else:
        choice_view(scenario, node, walk, key)


def situation(scenario: dict) -> None:
    facts = get_facts()
    s = scenario["situation"]
    rows = [
        ("맡길 일" if scenario["type"] == "tree" else "맡긴 일", s["task"]),
        ("Claude에게 준 것", s["context"]),
        ("시간", s["constraints"]["time"]),
        ("비용", s["constraints"]["cost"]),
        ("틀렸을 때", s["constraints"]["risk"]),
    ]
    if "used" in s:
        rows.append(("쓴 설정", render.setting_label(s["used"], facts) + default_mark(s["used"])))
    if "outcome" in s:
        rows.append(("나온 결과", s["outcome"]))
    html(
        '<dl class="wm-situation">%s</dl>'
        % "".join("<dt>%s</dt><dd>%s</dd>" % (name, escape(facts.render(text))) for name, text in rows)
    )


def default_mark(pick: dict) -> str:
    facts = get_facts()
    if pick["effort"] == facts.default_effort(pick["model"]):
        return " (이 모델의 기본 추론도)"
    return " (이 모델의 기본 추론도는 %s)" % facts.default_effort(pick["model"])


def model_effort_view(key: str) -> None:
    facts = get_facts()
    cur = st.session_state["cur"]
    if cur["model"] is None:
        st.radio(
            "어떤 모델에 맡기겠는가?",
            facts.model_ids,
            index=None,
            key=key + "_model",
            format_func=lambda m: facts.model(m)["name"],
            captions=[m["summary"] for m in facts.models],
        )
        chosen = st.session_state.get(key + "_model")
        st.button(
            "다음: 추론도 고르기",
            type="primary",
            width="stretch",
            disabled=chosen is None,
            on_click=set_model,
            args=(chosen,),
        )
        return

    model = facts.model(cur["model"])
    st.markdown("모델: **%s**" % model["name"])
    labels = {
        e["id"]: "%s (%s)%s" % (e["id"], e["label"], " · 이 모델의 기본값" if e["id"] == model["default_effort"] else "")
        for e in facts.efforts
    }
    st.radio(
        "추론도는 어느 단계로 하겠는가?",
        facts.effort_ids,
        index=None,
        key=key + "_effort",
        format_func=labels.get,
        captions=[e["summary"] for e in facts.efforts],
    )
    chosen = st.session_state.get(key + "_effort")
    st.button(
        "이 설정으로 맡기기",
        type="primary",
        width="stretch",
        disabled=chosen is None,
        on_click=submit,
        args=({"model": cur["model"], "effort": chosen},),
    )
    st.button("모델 다시 고르기", width="stretch", on_click=set_model, args=(None,))


def choice_view(scenario: dict, node: dict, walk: dict, key: str) -> None:
    facts = get_facts()
    options = content.available_options(node, walk["setting"])
    # 문제 파일에 적힌 순서가 답을 알려 주지 않게 섞는다. 다시 그려도 같은 순서가 되게 씨앗을 고정한다.
    random.Random(key).shuffle(options)
    labels = {o["id"]: o["label"] for o in options}
    st.radio(facts.render(node["prompt"]), list(labels), index=None, key=key, format_func=labels.get)
    chosen = st.session_state.get(key)
    st.button(
        "이렇게 한다",
        type="primary",
        width="stretch",
        disabled=chosen is None,
        on_click=submit,
        args=({"option": chosen},),
    )


def set_model(model_id) -> None:
    st.session_state["cur"]["model"] = model_id
    st.session_state["scroll_top"] = True


def submit(pick: dict) -> None:
    """고른 것을 적고 결과 화면으로 넘어간다. 문제가 끝났으면 답을 저장한다."""
    rnd = st.session_state["round"]
    cur = st.session_state["cur"]
    scenario = get_scenarios()[rnd["ids"][rnd["index"]]]
    cur["picks"].append(pick)
    cur["model"] = None
    cur["reveal"] = True
    st.session_state["scroll_top"] = True
    walk = content.walk(scenario, cur["picks"], get_facts())
    if walk["done"] and len(rnd["answers"]) == rnd["index"]:
        answer = {
            "scenario_id": scenario["id"],
            "type": scenario["type"],
            "picks": list(cur["picks"]),
            "points": walk["points"],
            "max_points": content.MAX_POINTS,
            "habits": walk["habits"],
        }
        rnd["answers"].append(answer)
        get_store().save_answer(rnd["id"], rnd["index"], **answer)


def outcome_view(scenario: dict, walk: dict) -> None:
    facts = get_facts()
    rnd = st.session_state["round"]
    step = walk["steps"][-1]
    node = scenario["nodes"][step["node"]]
    outcome = step["outcome"]
    html(
        '<div class="wm-label">내가 고른 것</div><div><b>%s</b> %s</div><div class="wm-note">%s</div>%s'
        % (
            escape(render.pick_label(node, step["pick"], facts)),
            render.badge(outcome),
            EXAMPLE_NOTE,
            render.outcome_body(outcome, facts),
        )
    )
    if not walk["done"]:
        st.button("다음 수 고르기", type="primary", width="stretch", on_click=continue_question)
        return

    st.divider()
    html(
        '<div class="wm-score">%d <small>/ %d점</small></div><div class="wm-label">정리</div><div>%s</div>'
        % (walk["points"], content.MAX_POINTS, escape(facts.render(scenario["lesson"])))
    )
    with st.expander("전체 트리 펼쳐 보기: 고르지 않은 길의 결과"):
        html(render.tree(scenario, st.session_state["cur"]["picks"], facts))
    learn_more()
    last = rnd["index"] + 1 == len(rnd["ids"])
    st.button(
        "이번 회 결과 보기" if last else "다음 문제",
        type="primary",
        width="stretch",
        on_click=next_question,
    )


def learn_more() -> None:
    facts = get_facts()
    links = " · ".join("[%s](%s)" % (item["title"], item["url"]) for item in facts.raw.get("learn_more", []))
    if links:
        st.caption("더 배우기: " + links)


def continue_question() -> None:
    st.session_state["cur"]["reveal"] = False
    st.session_state["scroll_top"] = True


def next_question() -> None:
    rnd = st.session_state["round"]
    rnd["index"] += 1
    st.session_state["cur"] = new_question()
    st.session_state["scroll_top"] = True
    if rnd["index"] >= len(rnd["ids"]):
        get_store().finish_round(rnd["id"])
        rnd["finished"] = True


# ── 한 회의 결과 ─────────────────────────────────────────────


def summary_screen() -> None:
    facts = get_facts()
    scenarios = get_scenarios()
    rnd = st.session_state["round"]
    summary = quiz.summarize(rnd["answers"])

    st.caption("%s 님의 %d번째 회차 · %s" % (rnd["nickname"], len(rnd["before"]) + 1, DOMAIN_KO[rnd["domain"]]))
    html('<div class="wm-score">%d <small>/ %d점</small></div>' % (summary["points"], summary["max_points"]))

    compared = quiz.compare(rnd["before"], summary)
    if compared is None:
        st.caption("첫 회차다. 다음 회차부터 지난 점수와 견주어 보여 준다.")
    else:
        change = compared["change"]
        trend = "지난 회차와 같다" if change == 0 else "지난 회차보다 %d점 %s" % (abs(change), "올랐다" if change > 0 else "내렸다")
        st.markdown(
            "100점으로 치면 **%d점**, %s. 지난 %d회의 평균은 %d점, 가장 높았던 점수는 %d점이다.%s"
            % (
                compared["now"],
                trend,
                compared["rounds_before"],
                compared["average_before"],
                compared["best_before"],
                " **지금까지 가장 높은 점수다.**" if compared["is_best"] else "",
            )
        )

    st.markdown("#### 유형별 점수")
    html(
        "".join(
            '<div class="wm-row"><span>%s (%d문제)</span><span>%d / %d</span></div>'
            % (TYPE_KO[kind], entry["count"], entry["points"], entry["max_points"])
            for kind, entry in summary["by_type"].items()
        )
    )

    st.markdown("#### 버릇 진단")
    for message in quiz.habit_messages(summary):
        st.markdown("**%s.** %s" % (message["title"], message["text"]))

    st.markdown("#### 문제별로 다시 보기")
    st.caption("문제를 누르면 전체 트리가 펼쳐진다. 내가 간 길은 굵은 테두리로 표시된다.")
    for answer in rnd["answers"]:
        scenario = scenarios[answer["scenario_id"]]
        mark = "" if answer["points"] == answer["max_points"] else " · 다시 볼 문제"
        with st.expander("%s — %d / %d점%s" % (scenario["title"], answer["points"], answer["max_points"], mark)):
            situation(scenario)
            html(render.tree(scenario, answer["picks"], facts))
            st.markdown("**정리.** " + facts.render(scenario["lesson"]))

    if len(rnd["before"]) >= 1:
        st.markdown("#### 지난 회차")
        rows = [
            ("%d회차 · %s" % (i + 1, r["finished_at"][:10]), "%d / %d" % (r["score"], r["max_score"]))
            for i, r in enumerate(rnd["before"])
        ][-5:]
        rows.append(("이번 회차", "%d / %d" % (summary["points"], summary["max_points"])))
        html("".join('<div class="wm-row"><span>%s</span><span>%s</span></div>' % row for row in rows))

    learn_more()
    st.button(
        "한 회 더 풀기", type="primary", width="stretch", on_click=begin_round, args=(rnd["nickname"], rnd["domain"])
    )
    st.button("처음 화면으로", width="stretch", on_click=leave_round)
    link_to("stats", "통계 보기")


def leave_round() -> None:
    st.session_state["round"] = None
    st.session_state["scroll_top"] = True
