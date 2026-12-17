# 문제 형식

문제 하나가 `data/scenarios/` 아래 YAML 파일 하나다. 파일 이름은 `id`와 같게 한다.
채점 기준은 [scoring.md](scoring.md)에 있다.

## 공통

```yaml
id: tree-meeting-minutes      # 파일 이름과 같게. 선택 트리는 tree-, 실패 진단은 diag-로 시작
type: tree                    # tree 또는 diagnose
domain: general               # general(일반) 또는 dev(개발)
title: 주간 회의록 정리

situation:
  task: 무엇을 맡기는가
  context: Claude에게 무엇을 주었는가(지시문, 자료, 연결한 도구)
  constraints:
    time: 얼마나 급한가
    cost: 비용이 얼마나 중요한가
    risk: 틀리면 어떤 피해가 있는가

start: pick                   # 처음 보여 줄 노드
nodes:
  pick: ...                   # 아래 두 가지 가운데 하나
lesson: 문제를 다 풀고 보여 줄 한두 문장
```

글 안에서 모델 이름과 기본값은 자리표시로 쓴다. `{haiku}`, `{sonnet}`, `{opus}`, `{fable}`은 모델 이름으로,
`{opus_default}` 같은 것은 그 모델의 기본 추론도로 바뀐다. 값은 `data/facts.yaml`에서 온다.

## 노드 1: 모델과 추론도 고르기 (`kind: model_effort`)

모델 4개와 추론도 5단계의 20가지 조합 모두에 결과가 있어야 한다. 결과가 같은 조합은 `when`으로 묶는다.

```yaml
pick:
  kind: model_effort
  outcomes:
    - when: {model: [haiku], effort: [medium]}     # effort에 default를 쓰면 그 모델의 기본값
      grade: best           # best, fine, over, under, miss
      points: 10
      quality: good         # wrong, weak, good, great
      time: low             # low, medium, high, very_high. 같은 문제 안에서 견준 상대 단계
      cost: low
      result: 이 조합으로 맡기면 무슨 일이 벌어지는가
      why: 왜 이 점수인가. 어느 기준에 따른 것인가
      basis: [routine_smaller, default_effort]     # data/facts.yaml의 rules에 있는 이름
      habits: [over_model]  # 없어도 된다. best와 fine에는 달지 않는다
      next: retry           # 없어도 된다. 있으면 그 노드로 이어진다
```

## 노드 2: 하나 고르기 (`kind: choice`)

결과가 틀렸을 때의 다음 수나, 실패 진단 문제의 물음에 쓴다.

```yaml
retry:
  kind: choice
  prompt: 무엇이 어떻게 틀렸는지 적고 묻는다. 다음에 무엇을 바꾸겠는가?
  options:
    - id: context
      label: 맥락과 지시를 고친다
      unless: {effort: [max]}   # 없어도 된다. 마지막으로 고른 설정이 이러면 이 선택지를 숨긴다
      grade: best
      points: 5
      quality: good
      time: low
      cost: low
      result: ...
      why: ...
      basis: [context_first]
```

선택지는 화면에서 순서를 섞는다.

## 실패 진단 문제 (`type: diagnose`)

`situation`에 두 가지가 더 들어가고, `choice` 노드 하나로 시작한다.

```yaml
situation:
  ...
  used: {model: sonnet, effort: low}   # 틀린 결과가 나왔을 때 쓰고 있던 설정
  outcome: 어떤 결과가 나왔고 어떻게 틀렸는가
```

## 버릇 표시 (`habits`)

| 표시 | 뜻 |
|---|---|
| `over_model` | 일에 비해 큰 모델 |
| `over_effort` | xhigh나 max를 까닭 없이 씀 |
| `under_model` | 어려운 일에 작은 모델 |
| `under_effort` | 기본값 아래로 낮춰서 틀림 |
| `skipped_context` | 맥락이 원인인데 설정을 바꿈 |

## 검사

```bash
.venv/bin/python scripts/check_data.py                       # 모든 문제
.venv/bin/python scripts/check_data.py data/scenarios/내문제.yaml   # 한 문제만
```

검사기는 다음을 본다. 빠진 항목, 모르는 값, 결과가 없거나 겹치는 조합, `facts.yaml`에 없는 근거,
어느 길로도 닿지 않는 노드, 가장 좋은 길이 정확히 10점인지.

## 쓸 때 지킬 것

- 가지마다 근거(`basis`)를 단다. `facts.yaml`의 기준으로 설명할 수 없는 판단은 문제로 만들지 않는다.
- 결과는 예시다. 토큰 수나 걸린 시간을 숫자로 적지 않는다.
- 실제 사람 이름이나 특정 단체의 내부 사정을 쓰지 않는다.
- 개발자가 아닌 사람도 읽는다. 전문 용어는 처음 나올 때 괄호 안에 한 줄로 푼다.
- 같은 조합이 늘 만점이 되지 않게 한다. 지금 문제들의 최적 조합을 `check_data.py`로 보고 겹치지 않는 쪽으로 쓴다.
