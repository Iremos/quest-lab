# 퀘스트 스키마

퀘스트는 게임에 종속되지 않는 JSON이다. CK3로 내보낼 때만 `qlab/export.py`가 스크립트로 바꾼다.
다른 RPG에 붙일 때는 상태 추출기와 내보내기기만 새로 만들면 된다.

```jsonc
{
  "id": "hw_gl", "version": 2, "concept": "c5", "title": "기르스의 밀서",
  "uses": ["player", "claim_1_holder"],              // 상태 파일의 엔티티 별칭만
  "facts_asserted": [                                 // 본문이 말하는 세계 사실 → 세이브와 대조
    {"type": "age", "char": "claim_1_holder", "value": 34},
    {"type": "holds_title", "char": "claim_1_holder", "title": "c_cambridgeshire"},
    {"type": "spouse_of", "a": "player", "b": "spouse"}
  ],
  "modifiers": [{"key": "..._modifier", "desc": "이름", "effects": {"martial": 2}}],
  "decisions": [{"key": "..._decision", "title": "이름", "requires_flags": ["flag"]}],
  "events": [{
    "id": "hw_gl.1", "entry": true, "title": "...", "desc": "본문. 인물은 {alias}",
    "portraits": ["player", "claim_1_holder"],
    "trigger": [{"cond": "has_trait", "trait": "adventurer"}],
    "options": [{
      "id": "a", "text": "...", "tone": "vengeance",
      "conditions": [{"cond": "min_skill", "skill": "intrigue", "value": 8}],
      "effects": [ ... ],
      "ai": {"base": 100, "trait_factors": {"vengeful": 2, "forgiving": 0.3}}
    }]
  }],
  "changelog": ["v2: 고친 내용"]
}
```

## 조건 (`cond`)
`has_trait` `not_trait` (char 생략 시 플레이어) · `min_gold` `min_prestige` · `min_skill` (diplomacy, martial, stewardship, intrigue, learning, prowess) · `has_flag` `not_flag` · `has_relation`

## 효과 (`type`)
| 효과 | 필드 | CK3 대응 |
|---|---|---|
| add_gold / add_prestige / add_piety | value | 같은 이름 |
| stress | level: minor/medium/major + _gain/_loss | stress_and_fulfillment_impact |
| add_trait / remove_trait | trait | 같은 이름 |
| add_modifier / remove_modifier | key, years | add/remove_character_modifier |
| add_flag / remove_flag | key, days | add/remove_character_flag |
| set_relation | relation, target | set_relation_<rel>_effect |
| add_opinion | target, value | reverse_add_opinion |
| add_hook | target, hook | add_hook |
| trigger_event | event, days | trigger_event |

## 성향 (`tone`)
vengeance, mercy, cruelty, caution, bold, ambition, withdraw, greed, generosity, deceit, honesty, rage, piety, impiety, duty, love, neutral.
검증기 S4가 플레이어 특성과 AI 1순위 선택지의 성향이 모순되는지 본다.
