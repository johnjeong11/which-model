# which-model

Claude 모델과 추론도 선택을 연습하는 도구다. Anthropic의 공식 도구가 아니다.

"이 일에는 어떤 모델을, 어떤 추론도(effort, Claude가 한 가지 일에 얼마나 공을 들일지 정하는 설정)로 쓸까?"
상황을 읽고 직접 고른 뒤, 그 선택의 결과와 고르지 않은 길의 결과를 트리로 펼쳐 견주어 본다.
아는 것을 묻는 퀴즈가 아니라 판단을 연습하는 도구다.

- 한 회는 7문제, 한 문제는 10점이다. 정답 하나를 맞히는 방식이 아니라 고른 길마다 점수가 있다.
  과하게 고르면 비용 때문에, 부족하게 고르면 품질 때문에 깎인다.
- 끝나면 총점, 유형별 점수, 버릇 진단(과하게 고름, 부족하게 고름, 맥락 점검을 건너뜀)을 보여 주고
  지난 회차와 견준다.
- Claude API를 부르지 않는다. API 키가 필요 없다. 결과는 문서의 기준에 따라 미리 써 둔 예시이고
  실제로 재 본 값이 아니다.

## 5분 안에 띄우기

Python 3.9 이상이 있으면 된다.

```bash
git clone https://github.com/johnjeong11/which-model.git
cd which-model
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/streamlit run app.py
```

브라우저에서 <http://localhost:8501>을 연다. 별명을 적고 분야(일반, 개발, 둘 다)를 고르면 시작된다.
로그인은 없고, 같은 별명을 적으면 지난 기록과 이어진다.

### 아이폰에서 열기

휴대폰 화면(폭 390px)에서 한 손으로 쓸 수 있게 만들었다. 앱을 띄운 컴퓨터와 아이폰이 같은
[Tailscale](https://tailscale.com) 네트워크에 있으면 어디서든 열 수 있다.

1. 컴퓨터에서 `.venv/bin/streamlit run app.py`로 앱을 띄워 둔다.
2. 컴퓨터의 Tailscale 이름이나 주소를 확인한다. Tailscale 앱의 기기 목록에 있고, 터미널에서는
   `tailscale status`의 첫 줄이다.
3. 아이폰 Safari에서 `http://<컴퓨터의 Tailscale 이름>:8501`을 연다. 예: `http://my-mac:8501`

같은 와이파이에 있다면 Tailscale 없이, 앱을 띄울 때 터미널에 나오는 Network URL로도 열 수 있다.

## 문제

`data/scenarios/`에 YAML 파일로 있다. 지금은 두 유형, 22문제다. 개발 문제와 그 밖의 문제가 반씩이다.

| 유형 | 문제 수 | 하는 일 |
|---|---|---|
| 선택 트리 `tree` | 12 | 상황을 읽고 모델과 추론도를 고른다. 일부 문제는 결과가 틀렸을 때 다음 수를 한 번 더 고른다 |
| 실패 진단 `diagnose` | 10 | 틀린 결과와 경위를 보고 추론도, 모델, 맥락 가운데 무엇을 바꿀지 고른다 |

모델 이름, 추론도 단계, 기본값, 판단 기준은 `data/facts.yaml` 한 파일에 모여 있고 문제는 그 값을
참조한다. 모델이 바뀌면 이 파일만 고치면 된다. 기준은 Anthropic이 공개한 아래 문서를
2026-12-17에 읽고 풀어 쓴 것이다.

- [Choosing a Claude model and effort level in Claude Code](https://claude.com/blog/claude-model-and-effort-level-in-claude-code)
- [Choosing the right model](https://platform.claude.com/docs/en/about-claude/models/choosing-a-model)
- [Effort](https://platform.claude.com/docs/en/build-with-claude/effort)
- [Models overview](https://platform.claude.com/docs/en/models/overview)

모델과 추론도를 고르는 방식은 Claude Code와 API를 기준으로 했다. 점수를 매긴 기준은
[docs/scoring.md](docs/scoring.md)에, 근거가 약하거나 문서에서 찾지 못한 판단은
[docs/basis-notes.md](docs/basis-notes.md)에 적어 두었다.

### 문제를 고치거나 더하기

문제는 코드가 아니라 글이다. 누구나 고치고 더할 수 있다.

1. [docs/scenario-format.md](docs/scenario-format.md)에서 형식을 본다. 기존 문제 하나를 복사해 시작하면 쉽다.
2. `data/scenarios/`에 파일을 더하거나 고친다. 가지마다 `data/facts.yaml`의 기준을 근거로 단다.
   근거를 댈 수 없는 판단은 문제로 만들지 않는다.
3. 검사한다. 형식, 빠진 조합, 가장 좋은 길이 10점인지를 본다.
   ```bash
   .venv/bin/python scripts/check_data.py
   ```
4. 끌어오기 요청(pull request)을 보낸다. 실제 사람 이름이나 특정 단체의 내부 사정은 쓰지 않는다.
   토큰 수나 걸린 시간 같은 지어낸 수치도 쓰지 않는다.

`.venv/bin/python scripts/check_data.py --review 검토.md`는 모든 문제의 점수표와 해설을 한 문서로 만든다.
문제를 통째로 읽어 볼 때 쓴다.

## 기록과 통계

이용 기록은 `var/whichmodel.db`(SQLite)에 쌓이고 저장소에는 올라가지 않는다. 다른 곳에 두려면
환경 변수 `WHICHMODEL_DB`에 경로를 적는다.

통계 화면(`/stats`)은 방문 수, 이용자 수(별명 기준), 날짜별 추이, 끝낸 회차 수, 문제별 평균 점수,
가장 많이 틀리는 문제를 보여 준다. 방문은 브라우저 세션마다 한 번 센다.

## 구조

```
app.py                 Streamlit 시작점. 방문을 세고 화면을 고른다
ui/                    화면(Streamlit). 아래 모듈을 부르기만 한다
whichmodel/content.py  사실 파일과 문제 읽기, 검증, 채점
whichmodel/quiz.py     한 회 문제 고르기, 결과 정리, 버릇 진단
whichmodel/store.py    기록 저장과 통계(SQLite)
whichmodel/render.py   결과와 트리를 HTML로
data/                  사실 파일과 문제
scripts/check_data.py  문제 검사기
tests/                 채점, 문제 고르기, 방문 집계, 화면 테스트
```

`whichmodel/`은 Streamlit을 import하지 않는다. 나중에 웹서버로 옮길 때 그대로 쓰기 위해서다.

테스트는 이렇게 돌린다.

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest
```

## 이용 조건

- 코드: [MIT](LICENSE)
- 문제와 해설(`data/`): [CC BY 4.0](data/LICENSE). 출처를 밝히면 고쳐 쓰고 다시 나눌 수 있다.

Claude는 Anthropic의 상표다. 이 프로젝트는 Anthropic과 관계가 없다.
