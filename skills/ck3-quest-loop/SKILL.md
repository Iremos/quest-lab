---
name: ck3-quest-loop
description: CK3 세이브에서 플레이어 상태를 읽어 그 캐릭터만의 퀘스트를 생성하고, 코드 검증 4단계와 LLM 서사 판정으로 걸러 모드 스크립트로 내보낸다. 퀘스트 생성·검증·결함 주입 평가를 할 때 쓴다.
---

# CK3 개인화 퀘스트 루프

원칙: **결정적인 일은 코드, 판단은 에이전트, 검증은 다른 AI.** 단계마다 파일로 증거를 남긴다.

## 절차
1. **상태 추출** — `python -m qlab.extract <save.ck3> state/<run>.json`
   - 평문 세이브만 받는다 (자동저장, 또는 수동저장 ZIP 안의 gamestate). 아이언맨은 `-debug_mode`로 다시 저장.
   - 민감한 기억 유형은 내보내지 않는다 (`MEMORY_ALLOW`).
2. **콘셉트 (VS)** — `prompts/generate_vs.md` 1단계대로 콘셉트 5개+확률을 `runs/<run>/concepts.json`에 쓴다. 규칙 통과분 중 p 낮은 순으로 고른다.
3. **생성** — 고른 콘셉트마다 `runs/<run>/quests/<id>.v1.json` (스키마: `docs/schema.md`).
4. **검증** — `./run.sh validate <quest.json> state/<run>.json`
   - fail이 있으면 사유를 그대로 읽고 v2, v3…로 고친다. `changelog`에 한 줄씩. 최대 3회.
   - warn은 리포트에 남기고, 고칠지 판단해 changelog에 적는다.
5. **결함 주입 평가** — `python -m qlab.inject state/<run>.json runs/<run>/eval <통과한 퀘스트들>`
   - 코드 결함 탐지율은 `eval/injection_code.json`.
   - 서사 결함은 `eval/judge_packet_blind.json`을 **생성자와 다른 모델**에 `prompts/judge_plot_hole.md`와 함께 준다. 정답 키는 주지 않는다.
6. **내보내기** — `python -m qlab.export state/<run>.json runs/<run>/mod/<name> <통과한 퀘스트들>`
   - `docs/UNVERIFIED.md`의 키를 게임 파일로 확인하기 전에는 "문법 수준 점검만 통과"라고 적는다.
7. **리포트** — 첫 생성 통과율, 재생성 후 통과율, 실제로 잡힌 결함, 주입 탐지율(자기 평가임을 명시), 미검증 항목.

## 하지 말 것
- 검증기가 잡은 결함을 리포트에서 빼지 않는다. 첫 초안의 실패가 루프의 근거다.
- 주입 탐지율만으로 성능을 주장하지 않는다 (주입기와 검증기를 같은 쪽이 만들었다).
- 세이브의 실행 ID를 스크립트에 쓰지 않는다. `history_id`(character:N)만 쓴다.
