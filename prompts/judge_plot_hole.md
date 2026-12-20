# 서사 결함 판정 지침 (S5, Finding Flawed Fictions 방식)

근거: Ahuja, Sclar, Tsvetkov (2025). *Finding Flawed Fictions: Evaluating Complex Reasoning in Language Models via Plot Hole Detection.* arXiv:2504.11900
논문의 FlawedFictionsMaker는 이야기 앞부분의 사실을 뽑아 뒷부분에서 부정해 결함을 만든다.
여기서는 같은 방식으로 만든 결함을 **생성자와 다른 모델**이 찾게 한다 (생성자 ≠ 판정자).

입력: `runs/<run>/eval/judge_packet_blind.json` (정답 라벨 없음)
정답: `runs/<run>/eval/judge_answer_key.json` (판정자에게 주지 않는다)

## 판정자에게 주는 지시
각 `case`는 퀘스트의 이벤트 본문과 선택지를 순서대로 담고 있다. `{alias}`는 인물 이름 자리다.

1. 앞에서 성립한 사실이 뒤에서 뒤집히거나, 인물이 이유 없이 앞뒤가 다르게 행동하는 곳이 있는가? (예/아니오)
2. 있다면: 어느 이벤트의 어느 문장인지, 그리고 그것이 어긋나는 **앞쪽 사실**이 무엇인지 적는다.
3. 설정상 가능한 해석이 있으면 결함이 아니다. 확실할 때만 '예'.

출력 (case마다 한 줄 JSON):
```json
{"case": "case_2", "hole": true, "where": "hw_gl.3", "sentence": "…", "contradicts": "…"}
```

## 채점
- 판별: 정답 라벨 대비 정확도, 깨끗한 퀘스트 오탐 수
- 위치: `where`가 정답 이벤트와 같고 `contradicts`가 정답 사실을 가리키면 위치 정답
- 사람이 쓴 원본(바닐라 헤러워드 체인 한국어 텍스트, `ref/`)도 같은 형식으로 넣어 오탐 기준선으로 쓴다
