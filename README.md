# quest-lab — 세이브 기반 개인화 퀘스트 생성·검증 루프 (CK3)

플레이어의 실제 게임 상태를 읽어 **그 캐릭터가 아니면 성립하지 않는 퀘스트**를 만들고,
코드 검증으로 걸러 낸 뒤 Crusader Kings III 모드 스크립트로 내보낸다.

```
세이브(.ck3) ─▶ 상태 추출 ─▶ 콘셉트 5개+확률(VS) ─▶ 퀘스트 JSON ─▶ 검증 S1~S4 ─┬▶ 내보내기(CK3 모드)
                                                         ▲                    │
                                                         └── 실패 사유로 재생성 ◀┘
                                       통과본 ─▶ 결함 주입 평가 (코드) / 서사 판정 묶음 (다른 LLM)
```

설계 원칙: **결정적인 일은 코드, 판단은 에이전트, 검증은 다른 AI.**
LLM 호출은 프레임워크 없이 작업 파일을 주고받는 방식이라 API 키 없이 Claude Code 같은 에이전트가 작업자가 된다.
의존성은 파이썬 표준 라이브러리뿐이다.

## 왜 만들었나
웹소설 기획 에이전트([webnovel-planner](https://github.com/Iremos/webnovel-planner))의 결함 주입 평가에서
LLM 판정은 인물 나이·관계 모순을 0/3 잡았다. 이야기 밖에 대조할 정답이 없었기 때문이다.
게임은 다르다. 세이브 파일이 곧 정답이다. 이 루프는 세계 사실을 LLM이 아니라 **세이브와 코드로 대조**한다.

## 검증 단계
| 단계 | 방법 | 잡는 것 |
|---|---|---|
| S1 구조 | 그래프 | 끊긴 링크, 도달 불가, 무한 순환, 조건 없는 선택지 부재(소프트락) |
| S2 참조 | 세이브·게임 키 대조 | 없는 인물·특성·수정치, **선언된 나이·칭호·배우자가 세이브와 다름** |
| S3 시뮬레이션 | 플레이어 상태 복사본에 경로별 효과 적용 | 진입 불가, 의미 없는 선택, **지배 선택지**, 보상 한도, 플래그·디시전 수명 |
| S4 AI 가중치 | 특성으로 AI 선택 계산 | 성격과 모순되는 AI 1순위 |
| S5 서사 | 다른 LLM (Finding Flawed Fictions 방식) | 앞뒤 사실 모순, 위치 지정 |

## 사용법
```bash
python -m qlab.extract <save.ck3> state/<run>.json
python -m qlab validate <quest.json> state/<run>.json
python -m qlab.inject state/<run>.json runs/<run>/eval <quest.json ...>
python -m qlab.export state/<run>.json runs/<run>/mod/<name> <quest.json ...>
```
절차 전체는 `skills/ck3-quest-loop/SKILL.md`, 스키마는 `docs/schema.md`, 미확인 게임 키는 `docs/UNVERIFIED.md`.

## 결과
`runs/hereward_1066/REPORT.md`

## 참고
- Zhang et al. (2025). Verbalized Sampling: How to Mitigate Mode Collapse and Unlock LLM Diversity. arXiv:2510.01171
- Ahuja, Sclar, Tsvetkov (2025). Finding Flawed Fictions: Evaluating Complex Reasoning in Language Models via Plot Hole Detection. arXiv:2504.11900
- 게임 파일(`ref/`)과 세이브(`*.ck3`)는 저장소에 올리지 않는다. 확인한 키 이름만 `qlab/vocab_cache.json`에 둔다.
