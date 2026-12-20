# 게임에서 아직 확인하지 않은 것

내보낸 모드는 **문법 수준 점검**(괄호 균형, 텍스트 키 존재)만 통과했다. 게임 로드와 `error.log` 확인 전까지는 아래가 미확인이다.

| 항목 | 현재 값 | 확인 방법 |
|---|---|---|
| 라이벌 지정 사유 키 | `REASON = rival_historical` (스크립트에 TODO) | `game/common/scripted_relations` 또는 바닐라 `set_relation_rival_effect` 사용처 |
| 약점 유형 | `favor_hook`, `strong_hook` | `game/common/hook_types` |
| 수정치 효과 키 | `general_opinion`, `stress_gain_mult`, `monthly_prestige` 등 | `game/common/modifiers` 바닐라 정의, 또는 `script_docs` 로그 |
| 테마 | `laamp` (바닐라 헤러워드 체인에서 확인) | 확인됨 |
| 호감 수정치 | `pleased_opinion`, `annoyed_opinion` (바닐라에서 확인) | 확인됨 |
| 저장된 스코프가 후속 이벤트로 넘어가는지 | 진입 이벤트에서 `save_scope_as` | 게임 실행 |
| 디시전 효과 | 비어 있음 (TODO) | 기획 확정 후 작성 |

전체 키 목록은 디버그 모드 콘솔의 `script_docs`로 로그를 뽑아 `qlab/vocab.py`의 확인 목록을 바꾸면 S2가 더 엄격해진다 (확인 필요).
