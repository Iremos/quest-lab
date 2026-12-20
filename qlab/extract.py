"""세이브(평문 .ck3) → 퀘스트 생성·검증용 상태 파일(state/*.json).

- player: 플레이어 캐릭터 요약 (특성은 세이브의 traits_lookup으로 이름 변환)
- entities: 퀘스트가 참조해도 되는 인물·칭호 (이 목록 밖 참조는 검증에서 실패)
- facts: 코드로 대조할 세계 사실 (나이, 칭호 보유, 배우자, 전쟁)
- vocab.traits: 유효한 특성 키 전체 (세이브에 포함된 목록)
민감한 기억(성관계 등)은 아예 내보내지 않는다: MEMORY_ALLOW 목록만 통과.
"""
import json, re, sys
from qlab.pdx import Save

SKILL_NAMES = ["diplomacy", "martial", "stewardship", "intrigue", "learning", "prowess"]
MEMORY_ALLOW = {"became_rivals", "became_friends", "became_nemesis", "won_war", "lost_war",
                "inherited_title", "was_imprisoned_by", "was_rescued_by"}

def _year(date): return int(str(date).split(".")[0])

def title_index(S):
    """landed_titles 구간에서 id → {key, holder}. 칭호 블록은 0열에서 시작한다."""
    start = S.top["landed_titles"]; end = S.top["dynasties"]
    idx = {}; cur = None
    for n in range(start + 1, end):
        l = S.lines[n]
        m = re.match(r"(\d+)=\{$", l)
        if m:
            cur = {"id": m.group(1)}; idx[m.group(1)] = cur; continue
        if cur is None: continue
        k = re.search(r"\tkey=([\w]+)", l)
        if k and "key" not in cur: cur["key"] = k.group(1)
        h = re.match(r"\tholder=(\d+)", l)
        if h and "holder" not in cur: cur["holder"] = h.group(1)
        nm = re.match(r'\t\tname="([^"]+)"', l)
        if nm and "name" not in cur and not nm.group(1).startswith(("c_", "d_", "k_", "e_", "b_")):
            cur["name"] = nm.group(1)
    return idx

def build(save_path):
    S = Save(save_path); S.index_living()
    lookup = S.lines[S.top["traits_lookup"]].split("{", 1)[1].rsplit("}", 1)[0].split()
    today = S.lines[S.top["meta_data"] + 4].split("=")[1].strip()  # meta_date
    year = _year(today)
    pid = S.lines[S.top["currently_played_characters"]].split("{")[1].split("}")[0].strip()
    titles = title_index(S)
    # 역사 ID(스크립트의 character:N) ← 실행 ID(세이브) 역참조
    rev = {}
    n = S.top["character_lookup"] + 1
    while n < len(S.lines) and not S.lines[n].startswith("}"):
        m = re.match(r"\t(\d+)=(\d+)", S.lines[n])
        if m: rev[m.group(2)] = m.group(1)
        n += 1
    by_key = {t["key"]: t for t in titles.values() if "key" in t}

    def person(cid, role):
        c = S.char(cid)
        if not c: return None
        return {"id": str(cid), "history_id": rev.get(str(cid)), "role": role, "name": c.get("first_name"),
                "birth": c.get("birth"), "age": year - _year(c.get("birth")),
                "alive": True,
                "traits": [lookup[int(t)] for t in (c.get("traits") or [])],
                "skills": dict(zip(SKILL_NAMES, [int(x) for x in c.get("skill", [])]))}

    p = S.char(pid); ad = p.get("alive_data", {}) or {}; ld = p.get("landed_data", {}) or {}
    fam = p.get("family_data", {}) or {}
    ents = {}
    def add(alias, obj):
        if obj: ents[alias] = obj
    add("player", person(pid, "player"))
    ents["player"]["nickname"] = p.get("nickname_text")
    ents["player"]["gold"] = float((ad.get("gold") or {}).get("value", 0))
    ents["player"]["prestige"] = float((ad.get("prestige") or {}).get("currency", 0))
    ents["player"]["piety"] = float((ad.get("piety") or {}).get("currency", 0))
    ents["player"]["government"] = ld.get("government")
    if fam.get("primary_spouse"): add("spouse", person(fam["primary_spouse"], "spouse"))
    for i, c in enumerate((p.get("playable_data") or {}).get("contacts") or []):
        add(f"contact_{i+1}", person(c, "contact"))
    facts = []
    claims = ad.get("claim") or []
    if isinstance(claims, dict): claims = [claims]
    for i, cl in enumerate(claims):
        t = titles.get(str(cl.get("title")), {})
        alias = f"claim_{i+1}"
        ents[alias] = {"type": "title", "id": t.get("id"), "key": t.get("key"), "name": t.get("name"),
                       "holder": t.get("holder"), "pressed": cl.get("pressed") == "yes"}
        if t.get("holder"):
            add(f"claim_{i+1}_holder", person(t["holder"], "holder of " + str(t.get("key"))))
            facts.append({"type": "holds_title", "char": t["holder"], "title": t.get("key")})
    for key in ["k_england", "d_flanders", "d_normandy", "k_norway"]:
        t = by_key.get(key)
        if t and t.get("holder"):
            ents[key] = {"type": "title", "id": t["id"], "key": key, "name": t.get("name"), "holder": t["holder"]}
            add(key + "_holder", person(t["holder"], "holder of " + key))
            facts.append({"type": "holds_title", "char": t["holder"], "title": key})
    # 전쟁
    w = S.section("wars"); wars = []
    for k, v in ((w.get("active_wars") or {}).items() if isinstance(w, dict) else []):
        if not isinstance(v, dict): continue
        att = re.search(r"attacker=(\d+)", str(v.get("attacker"))) or re.search(r"'character': '(\d+)'", str(v.get("attacker")))
        dfn = re.search(r"'character': '(\d+)'", str(v.get("defender")))
        war = {"name": v.get("name"), "attacker": att.group(1) if att else None, "defender": dfn.group(1) if dfn else None}
        wars.append(war)
        for side in ("attacker", "defender"):
            if war[side] and not any(e.get("id") == war[side] for e in ents.values()):
                add(f"war{k}_{side}", person(war[side], f"{side} in {war['name']}"))
    for alias, e in ents.items():
        if e.get("type") != "title" and e.get("age") is not None:
            facts.append({"type": "age", "char": e["id"], "value": e["age"]})
    if "spouse" in ents:
        facts.append({"type": "spouse_of", "a": pid, "b": ents["spouse"]["id"]})
    return {"save_date": today, "player_id": pid, "entities": ents, "wars": wars,
            "facts": facts, "vocab": {"traits": lookup},
            "privacy": {"memory_types_allowed": sorted(MEMORY_ALLOW), "note": "그 외 기억 유형은 내보내지 않음"}}

if __name__ == "__main__":
    out = build(sys.argv[1])
    json.dump(out, open(sys.argv[2], "w", encoding="utf8"), ensure_ascii=False, indent=1)
    print("entities:", len(out["entities"]), "facts:", len(out["facts"]), "wars:", len(out["wars"]))
