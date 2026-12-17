"""결과와 선택 트리를 HTML 조각으로 만든다.

이 모듈은 Streamlit을 import하지 않는다. 문제 글은 누구나 고쳐 보낼 수 있는 파일에서 오므로
화면에 넣기 전에 모두 escape한다. 빈 줄이나 들여쓰기가 있으면 마크다운이 HTML을 코드로 읽으므로
한 줄로 이어 붙인다.
"""
from __future__ import annotations

from html import escape
from typing import Any, Dict, List, Optional

from . import content
from .labels import GRADE_KO, LEVEL_KO, QUALITY_KO

Pick = Dict[str, str]

CSS = """
<style>
.wm-badge{display:inline-block;padding:.15rem .6rem;border-radius:999px;font-weight:600;font-size:.9rem;white-space:nowrap}
.wm-best{background:rgba(26,127,55,.16);color:#1a7f37}
.wm-fine{background:rgba(9,105,218,.14);color:#0969da}
.wm-over{background:rgba(188,76,0,.16);color:#bc4c00}
.wm-under{background:rgba(207,34,46,.14);color:#cf222e}
.wm-miss{background:rgba(110,119,129,.22);color:#57606a}
.wm-meters{display:flex;gap:.5rem;margin:.6rem 0}
.wm-meter{flex:1;min-width:0;border:1px solid rgba(128,128,128,.35);border-radius:.6rem;padding:.4rem .3rem;text-align:center}
.wm-meter small{display:block;opacity:.7;font-size:.75rem}
.wm-meter b{font-size:.95rem}
.wm-note{font-size:.8rem;opacity:.7;margin:.2rem 0 .6rem}
.wm-basis{font-size:.85rem;margin:.3rem 0 0;padding-left:1.1rem}
.wm-basis li{margin:.2rem 0}
.wm-grid{width:100%;border-collapse:collapse;table-layout:fixed;margin:.4rem 0 .2rem;font-size:.8rem}
.wm-grid th,.wm-grid td{border:1px solid rgba(128,128,128,.3);padding:.35rem 0;text-align:center;overflow:hidden}
.wm-grid th{font-weight:500;opacity:.8}
.wm-grid th:first-child{width:22%}
.wm-grid td{font-weight:600}
.wm-grid td.wm-mine{outline:3px solid currentColor;outline-offset:-3px}
.wm-grid td.wm-default{text-decoration:underline}
details.wm-branch{border:1px solid rgba(128,128,128,.35);border-radius:.6rem;margin:.4rem 0;padding:0 .7rem}
details.wm-branch[open]{padding-bottom:.6rem}
details.wm-branch>summary{cursor:pointer;padding:.7rem 0;min-height:44px;line-height:1.5;list-style-position:outside;margin-left:1rem}
details.wm-branch.wm-mine{border-width:2px;border-color:currentColor}
.wm-you{font-size:.75rem;font-weight:700;border:1px solid currentColor;border-radius:.3rem;padding:0 .3rem;margin-left:.3rem;white-space:nowrap}
.wm-label{font-size:.8rem;font-weight:700;opacity:.7;margin:.6rem 0 .1rem}
.wm-prompt{border-left:3px solid rgba(128,128,128,.5);padding-left:.6rem;margin:.6rem 0}
.wm-score{font-size:2.6rem;font-weight:700;line-height:1.1}
.wm-score small{font-size:1.1rem;font-weight:500;opacity:.7}
.wm-row{display:flex;justify-content:space-between;gap:.6rem;padding:.45rem 0;border-bottom:1px solid rgba(128,128,128,.25)}
.wm-row span:last-child{white-space:nowrap;font-weight:600}
@media (prefers-color-scheme: dark){
.wm-best{color:#4ac26b}.wm-fine{color:#58a6ff}.wm-over{color:#f0883e}.wm-under{color:#ff7b72}.wm-miss{color:#9ea7b3}
}
</style>
"""


def _short(model: Dict[str, Any]) -> str:
    """표의 좁은 칸에 넣을 모델 이름. 'Haiku 5.5'에서 'Haiku'."""
    return model["name"].split()[0]


def setting_label(pick: Pick, facts: content.Facts) -> str:
    return "%s · %s" % (facts.model(pick["model"])["name"], pick["effort"])


def pick_label(node: Dict[str, Any], pick: Pick, facts: content.Facts) -> str:
    """고른 것을 사람이 읽는 말로."""
    if "model" in pick:
        return setting_label(pick, facts)
    return content.resolve(node, pick, facts)["label"]


def badge(outcome: Dict[str, Any], points: bool = True) -> str:
    text = GRADE_KO[outcome["grade"]]
    if points:
        text = "%d점 · %s" % (outcome["points"], text)
    return '<span class="wm-badge wm-%s">%s</span>' % (outcome["grade"], escape(text))


def meters(outcome: Dict[str, Any]) -> str:
    cells = [
        ("품질", QUALITY_KO[outcome["quality"]]),
        ("걸린 시간", LEVEL_KO[outcome["time"]]),
        ("비용", LEVEL_KO[outcome["cost"]]),
    ]
    return '<div class="wm-meters">%s</div>' % "".join(
        '<div class="wm-meter"><small>%s</small><b>%s</b></div>' % (name, value) for name, value in cells
    )


def basis(outcome: Dict[str, Any], facts: content.Facts) -> str:
    """이 가지의 점수가 어느 기준에 따른 것인지. 기준마다 출처 문서로 가는 링크를 단다."""
    items = []
    for rule_id in outcome["basis"]:
        rule = facts.rules[rule_id]
        links = []
        for source in rule["sources"]:
            doc = facts.sources[source["src"]]
            link = '<a href="%s" target="_blank" rel="noopener">%s</a>' % (escape(doc["url"]), escape(doc["title"]))
            if link not in links:
                links.append(link)
        items.append("<li>%s <small>(%s)</small></li>" % (escape(facts.render(rule["text"])), ", ".join(links)))
    return '<ul class="wm-basis">%s</ul>' % "".join(items)


def outcome_body(outcome: Dict[str, Any], facts: content.Facts) -> str:
    return "".join([
        meters(outcome),
        '<div class="wm-label">결과</div><div>%s</div>' % escape(facts.render(outcome["result"])),
        '<div class="wm-label">왜 이 점수인가</div><div>%s</div>' % escape(facts.render(outcome["why"])),
        '<div class="wm-label">근거가 된 기준</div>',
        basis(outcome, facts),
    ])


def grid(node: Dict[str, Any], facts: content.Facts, mine: Optional[Pick] = None) -> str:
    """모델 × 추론도 점수표. 내가 고른 칸에는 테두리를, 모델의 기본 추론도에는 밑줄을 친다."""
    head = "<tr><th></th>%s</tr>" % "".join("<th>%s</th>" % e for e in facts.effort_ids)
    rows = []
    for model in facts.models:
        cells = []
        for effort in facts.effort_ids:
            pick = {"model": model["id"], "effort": effort}
            outcome = content.resolve(node, pick, facts)
            classes = ["wm-" + outcome["grade"]]
            if mine == pick:
                classes.append("wm-mine")
            if effort == model["default_effort"]:
                classes.append("wm-default")
            cells.append('<td class="%s">%d</td>' % (" ".join(classes), outcome["points"]))
        rows.append("<tr><th>%s</th>%s</tr>" % (escape(_short(model)), "".join(cells)))
    return '<table class="wm-grid">%s%s</table>' % (head, "".join(rows))


def _branch(summary: str, outcome: Dict[str, Any], mine: bool, body: str) -> str:
    you = '<span class="wm-you">내가 간 길</span>' if mine else ""
    return '<details class="wm-branch%s"%s><summary>%s %s%s</summary>%s</details>' % (
        " wm-mine" if mine else "",
        " open" if mine else "",
        escape(summary),
        badge(outcome),
        you,
        body,
    )


def _when_label(when: Dict[str, List[str]], facts: content.Facts) -> str:
    models = ", ".join(facts.model(m)["name"] for m in when.get("model", facts.model_ids))
    efforts = ", ".join("기본값" if e == "default" else e for e in when.get("effort", facts.effort_ids))
    return "%s × %s" % (models, efforts)


def _node(scenario: Dict[str, Any], node_id: str, picks: Optional[List[Pick]], facts: content.Facts) -> str:
    """노드 하나와 그 아래 가지들. picks가 None이면 내가 가지 않은 쪽이다."""
    node = scenario["nodes"][node_id]
    mine = picks[0] if picks else None
    rest = picks[1:] if picks else None
    parts = []
    if node["kind"] == "model_effort":
        chosen = content.resolve(node, mine, facts) if mine else None
        parts.append('<div class="wm-label">모델과 추론도 고르기</div>')
        parts.append(grid(node, facts, mine))
        parts.append('<div class="wm-note">칸의 숫자는 점수, 밑줄은 그 모델의 기본 추론도, 굵은 테두리는 내가 고른 칸.</div>')
        for outcome in node["outcomes"]:
            on_path = outcome is chosen
            summary = _when_label(outcome["when"], facts)
            if on_path:
                summary = "%s (%s)" % (summary, setting_label(mine, facts))
            body = outcome_body(outcome, facts)
            if outcome.get("next"):
                body += _node(scenario, outcome["next"], rest if on_path else None, facts)
            parts.append(_branch(summary, outcome, on_path, body))
    else:
        parts.append('<div class="wm-prompt">%s</div>' % escape(facts.render(node["prompt"])))
        for option in node["options"]:
            on_path = bool(mine) and mine.get("option") == option["id"]
            body = outcome_body(option, facts)
            if option.get("next"):
                body += _node(scenario, option["next"], rest if on_path else None, facts)
            parts.append(_branch(option["label"], option, on_path, body))
    return "".join(parts)


def tree(scenario: Dict[str, Any], picks: List[Pick], facts: content.Facts) -> str:
    """문제의 전체 트리. 고르지 않은 가지도 펼쳐 볼 수 있고 내가 간 길은 표시된다."""
    return _node(scenario, scenario["start"], list(picks), facts)
