# quest-lab

**게임 세이브를 읽어 그 캐릭터만의 퀘스트를 만들고, 세이브를 정답 데이터로 삼아 코드로 검증하는 생성·검증 루프** (Crusader Kings III)

### [▶ 데모 직접 해 보기 (Hugging Face Space)](https://huggingface.co/spaces/Iremos/quest-lab)
API 키 없이 바로 됩니다. 퀘스트를 플레이하고, v1(첫 생성)과 v2(검증 후 재생성)를 비교하고, 결함을 넣어 검증기가 잡는지 볼 수 있습니다.

![퀘스트 플레이와 검증 화면](docs/img/play_v1.png)

| | |
|---|---|
| **입력** | CK3 세이브 1개 (평문, 160MB, 생존 인물 3만 4천여 명) → 7초 만에 캐릭터 상태 추출 |
| **생성** | 콘셉트 5개+확률을 받아(Verbalized Sampling) 전형적인 것을 피하고, 퀘스트를 JSON으로 생성 |
| **검증** | 코드 4단계: 구조 · 세이브 대조 · 경로별 상태 시뮬레이션 · AI 성격. 실패 사유로 재생성 |
| **출력** | CK3 모드 파일 (이벤트 스크립트, 한국어 텍스트, 수정치, 디시전) |
| **결과** | 첫 생성 **0/2** 통과 → 재생성 1회 후 **2/2**. 생성 중 실제로 나온 결함 3건을 코드가 모두 잡음 |

---

## 왜 만들었나
[webnovel-planner](https://github.com/Iremos/webnovel-planner)(웹소설 기획 에이전트)의 결함 주입 평가에서, LLM 판정은 **인물 나이·관계 모순을 0/3** 잡았습니다. 이야기 밖에 대조할 정답이 없었기 때문입니다.
게임은 다릅니다. **세이브 파일이 곧 정답**입니다. 이 루프는 세계 사실을 LLM에게 묻지 않고 세이브와 코드로 대조합니다.

실제로 이번 생성에서 퀘스트 본문이 기르스를 "마흔셋"으로 썼고(세이브는 34세), 검증기 S2가 바로 잡았습니다.

## 어떻게 동작하나

**1. 세이브에서 캐릭터와 세계를 읽는다** — 특성, 능력치, 아내·연줄·청구권, 진행 중인 전쟁. 퀘스트는 여기 있는 인물만 부를 수 있습니다.
![세이브에서 읽은 상태](docs/img/state.png)

**2. 생성하고, 검증하고, 실패 사유로 고친다** — 검증기는 플레이어 상태 복사본에 경로별로 효과를 적용해 봅니다. 그래서 "음모 8 이상이면 고를 수 있는 선택지가 아무 대가 없이 더 좋다"(지배 선택지) 같은 설계 결함도 잡습니다.
![v2: 검증 통과와 고친 내역](docs/img/play_v2.png)

**3. 결함을 넣어 검증기를 시험한다** — 17개 유형을 넣어 34/34 탐지, 깨끗한 원본 오탐 0/2.
![결함 주입](docs/img/inject.png)
> 주입기와 검증기를 같은 쪽이 만들었으므로 이 숫자는 "설계한 검사가 의도대로 작동한다"는 확인입니다. 실제 성능의 근거는 2번의 실제 결함입니다.

## 검증 단계
| 단계 | 방법 | 잡는 것 |
|---|---|---|
| S1 구조 | 그래프 | 끊긴 링크, 도달 불가, 무한 순환, 조건 없는 선택지 부재(소프트락) |
| S2 참조 | 세이브·게임 키 대조 | 없는 인물·특성·수정치, **선언한 나이·칭호·배우자가 세이브와 다름** |
| S3 시뮬레이션 | 경로별 상태 적용 | 진입 불가, 의미 없는 선택, **지배 선택지**, 보상 한도, 플래그·디시전 수명 |
| S4 AI 성격 | 특성으로 AI 선택 계산 | 성격과 모순되는 AI 1순위 (복수심 강한데 자비를 고름) |
| S5 서사 | 생성자와 다른 LLM | 앞뒤 사실 모순 (Finding Flawed Fictions 방식) — 판정 묶음만 준비, 실행 대기 |

설계 원칙: **결정적인 일은 코드, 판단은 에이전트, 검증은 다른 AI.** LLM 프레임워크 없이 작업 파일을 주고받으므로 Claude Code 같은 에이전트가 그대로 작업자가 됩니다. 핵심 루프는 파이썬 표준 라이브러리만 씁니다.

## 실행
```bash
# 데모 (http://localhost:7860)
pip install fastapi uvicorn
uvicorn web.main:app --port 7860

# 루프
python -m qlab.extract <save.ck3> state/<run>.json
python -m qlab validate <quest.json> state/<run>.json
python -m qlab.inject state/<run>.json runs/<run>/eval <quest.json ...>
python -m qlab.export state/<run>.json runs/<run>/mod/<name> <quest.json ...>
```
에이전트용 절차는 [`skills/ck3-quest-loop/SKILL.md`](skills/ck3-quest-loop/SKILL.md), 생성 지침은 [`prompts/`](prompts/), 실행 기록은 [`runs/hereward_1066/REPORT.md`](runs/hereward_1066/REPORT.md).

## 구조
```
qlab/        추출 · 검증(S1~S4) · 결함 주입 · CK3 내보내기
web/         데모 서버(FastAPI)와 화면
skills/      에이전트 절차 (Claude 스킬)
prompts/     VS 생성 지침, 서사 판정 지침
docs/        퀘스트 스키마, 게임에서 미확인인 키 목록
state/       세이브에서 추출한 상태
runs/        콘셉트 · 퀘스트 버전별 JSON · 검증 리포트 · 주입 평가 · 내보낸 모드
deploy/      Hugging Face Space 배포
```

## 아직 안 된 것
- 내보낸 모드를 게임에 넣어 `error.log`로 확인하지 않았습니다. 미확인 키는 [`docs/UNVERIFIED.md`](docs/UNVERIFIED.md).
- S5 서사 판정은 판정 묶음(블라인드)과 정답 키만 만들었고, 다른 모델로 아직 돌리지 않았습니다.
- 퀘스트 2개, 세이브 1개(게임 시작 직후)로 돈 결과입니다. 몇 년 플레이한 세이브와 VS 끔/켬 비교가 다음 단계입니다.

## 참고
- Zhang et al. (2025). *Verbalized Sampling: How to Mitigate Mode Collapse and Unlock LLM Diversity.* arXiv:2510.01171
- Ahuja, Sclar, Tsvetkov (2025). *Finding Flawed Fictions: Evaluating Complex Reasoning in Language Models via Plot Hole Detection.* arXiv:2504.11900
- 게임 파일(`ref/`)과 세이브(`*.ck3`)는 저장소에 올리지 않습니다. 확인한 키 이름만 `qlab/vocab_cache.json`에 둡니다.
