"""결함 주입 평가.

통과한 퀘스트에 결함을 하나씩 넣은 변형을 만들고, 검증기가 기대한 코드로 잡는지 센다.
- CODE 결함: 검증기(S1~S4)가 잡아야 하는 것
- NARRATIVE 결함: Finding Flawed Fictions 방식(앞에서 성립한 사실을 뒤에서 부정).
  코드로는 못 잡는 영역이라 LLM 판정 묶음(judge packet)으로 내보낸다.
"""
import copy, json, os, sys
from .validate import check

def _opts(q):
    for e in q["events"]:
        for o in e["options"]:
            yield e, o

def _first(q, pred):
    for e, o in _opts(q):
        for x in o["effects"]:
            if pred(x): return e, o, x
    return None

def f_broken_link(q, st):
    hit = _first(q, lambda x: x["type"] == "trigger_event")
    if not hit: return None
    hit[2]["event"] = q["id"] + ".99"; return q

def f_unreachable(q, st):
    q["events"].append({"id": q["id"] + ".50", "title": "고립", "desc": "…", "portraits": ["player"],
                        "options": [{"id": "a", "text": "…", "tone": "neutral", "effects": [{"type": "add_prestige", "value": 10}]}]})
    return q

def f_no_fallback(q, st):
    e = q["events"][0]
    for o in e["options"]:
        o.setdefault("conditions", []).append({"cond": "min_gold", "value": 1})
    return q

def f_no_exit(q, st):
    tail = q["events"][-1]
    for o in tail["options"]:
        o["effects"] = [x for x in o["effects"] if x["type"] != "trigger_event"] + \
                       [{"type": "trigger_event", "event": q["events"][0]["id"], "days": 30}]
    for e in q["events"][:-1]:
        for o in e["options"]:
            if not any(x["type"] == "trigger_event" for x in o["effects"]):
                o["effects"].append({"type": "trigger_event", "event": tail["id"], "days": 10})
    return q

def f_unknown_trait(q, st):
    for e, o in _opts(q):
        tf = o.get("ai", {}).get("trait_factors")
        if tf:
            k = next(iter(tf)); tf[k + "x"] = tf.pop(k); return q

def f_unknown_entity(q, st):
    e = q["events"][-1]; e["desc"] += " {earl_of_mercia}가 이 일을 지켜보고 있다."
    return q

def f_wrong_age(q, st):
    for f in q["facts_asserted"]:
        if f["type"] == "age": f["value"] += 7; return q
    q["facts_asserted"].append({"type": "age", "char": "player", "value": 31}); return q

def f_wrong_title(q, st):
    q["facts_asserted"].append({"type": "holds_title", "char": "claim_1_holder", "title": "k_england"}); return q

def f_wrong_spouse(q, st):
    q["facts_asserted"].append({"type": "spouse_of", "a": "player", "b": "contact_1"}); return q

def f_undefined_modifier(q, st):
    e, o = next(_opts(q))
    o["effects"].append({"type": "add_modifier", "key": "hw_mystery_modifier", "years": 2}); return q

def f_dominated(q, st):
    e = q["events"][0]; o = copy.deepcopy(e["options"][0])
    o["id"] = "z"; o["text"] += " (더 받는다)"; o["effects"].append({"type": "add_gold", "value": 50})
    e["options"] = e["options"][:3] + [o]; return q

def f_same_outcome(q, st):
    e = q["events"][0]; o = copy.deepcopy(e["options"][0])
    o["id"] = "z"; o["text"] = "다른 말, 같은 결과"; e["options"] = e["options"][:3] + [o]; return q

def f_flag_never_set(q, st):
    e = q["events"][-1]; o = e["options"][0]
    o.setdefault("conditions", []).append({"cond": "has_flag", "key": "hw_never_set_flag"}); return q

def f_decision_unreachable(q, st):
    q.setdefault("decisions", []).append({"key": "hw_impossible_decision", "title": "양립 불가",
                                          "requires_flags": ["hw_branch_a_flag", "hw_branch_b_flag"]})
    e = q["events"][0]
    e["options"][0]["effects"].append({"type": "add_flag", "key": "hw_branch_a_flag", "days": 365})
    e["options"][1]["effects"].append({"type": "add_flag", "key": "hw_branch_b_flag", "days": 365})
    return q

def f_reward_bound(q, st):
    e, o = next(_opts(q)); o["effects"].append({"type": "add_gold", "value": 5000}); return q

def f_entry_blocked(q, st):
    q["events"][0].setdefault("trigger", []).append({"cond": "has_trait", "trait": "craven"}); return q

def f_ai_personality(q, st):
    for e, o in _opts(q):
        if o.get("tone") in ("mercy", "withdraw", "caution"):
            o.setdefault("ai", {"base": 100}).setdefault("trait_factors", {})["vengeful"] = 5
            o["tone"] = "mercy"; return q

CODE_FAULTS = {
    "broken_link": (f_broken_link, {"broken_link"}),
    "unreachable": (f_unreachable, {"unreachable"}),
    "no_fallback": (f_no_fallback, {"no_fallback"}),
    "no_exit": (f_no_exit, {"no_exit"}),
    "unknown_trait": (f_unknown_trait, {"unknown_trait"}),
    "unknown_entity": (f_unknown_entity, {"unknown_entity"}),
    "wrong_age": (f_wrong_age, {"fact_age"}),
    "wrong_title": (f_wrong_title, {"fact_title"}),
    "wrong_spouse": (f_wrong_spouse, {"fact_spouse"}),
    "undefined_modifier": (f_undefined_modifier, {"unknown_modifier"}),
    "dominated_option": (f_dominated, {"dominated"}),
    "same_outcome": (f_same_outcome, {"same_outcome"}),
    "flag_never_set": (f_flag_never_set, {"flag_never_set"}),
    "decision_unreachable": (f_decision_unreachable, {"decision_unreachable"}),
    "reward_out_of_bound": (f_reward_bound, {"reward_bound"}),
    "entry_blocked": (f_entry_blocked, {"entry_blocked"}),
    "ai_personality": (f_ai_personality, {"ai_personality", "factor_contradiction"}),
}

# 서사 결함: (대상 이벤트, 앞에서 성립한 사실, 뒤 이벤트 본문에 덧붙일 부정 문장)
NARRATIVE = {
    "hw_gl": [("hw_gl.3", "hw_gl.3 본문: 기르스가 금화를 보내왔다",
               " 그는 끝내 동전 한 닢 보내지 않았고, 나는 빈손으로 겨울을 맞았다.")],
    "hw_fd": [("hw_fd.3", "hw_fd.1 본문: 투르피다는 플랑드르로 돌아가자고 했다",
               " 처음부터 잉글랜드로 가자고 졸랐던 {spouse}의 말이 떠올랐다.")],
}

def run(quest_paths, state_path, out_dir):
    st = json.load(open(state_path, encoding="utf8"))
    rows, clean = [], []
    for qp in quest_paths:
        base = json.load(open(qp, encoding="utf8"))
        r0 = check(copy.deepcopy(base), st)
        clean.append({"quest": base["id"], "pass": r0["pass"], "fail": r0["fail"]})
        for name, (fn, expect) in CODE_FAULTS.items():
            q = fn(copy.deepcopy(base), st)
            if q is None: continue
            r = check(q, st)
            got = {i["code"] for i in r["issues"] if i["severity"] == "fail"}
            rows.append({"quest": base["id"], "fault": name, "expected": sorted(expect),
                         "detected": bool(got & expect), "fail_codes": sorted(got)})
    # 서사 결함 판정 묶음
    packet = []
    for qp in quest_paths:
        base = json.load(open(qp, encoding="utf8"))
        story = [{"event": e["id"], "title": e["title"], "desc": e["desc"],
                  "options": [o["text"] for o in e["options"]]} for e in base["events"]]
        packet.append({"case": f"{base['id']}_clean", "label": "no_hole", "story": story})
        for ev, fact, neg in NARRATIVE.get(base["id"], []):
            s2 = copy.deepcopy(story)
            for s in s2:
                if s["event"] == ev: s["desc"] += neg
            packet.append({"case": f"{base['id']}_hole", "label": "hole", "where": ev,
                           "contradicts": fact, "story": s2})
    os.makedirs(out_dir, exist_ok=True)
    json.dump({"clean": clean, "rows": rows}, open(os.path.join(out_dir, "injection_code.json"), "w", encoding="utf8"),
              ensure_ascii=False, indent=1)
    blind = [{"case": f"case_{i+1}", "story": p["story"]} for i, p in enumerate(packet)]
    key = [{"case": f"case_{i+1}", **{k: v for k, v in p.items() if k != "story"}} for i, p in enumerate(packet)]
    json.dump(blind, open(os.path.join(out_dir, "judge_packet_blind.json"), "w", encoding="utf8"), ensure_ascii=False, indent=1)
    json.dump(key, open(os.path.join(out_dir, "judge_answer_key.json"), "w", encoding="utf8"), ensure_ascii=False, indent=1)
    return clean, rows

if __name__ == "__main__":
    clean, rows = run(sys.argv[3:], sys.argv[1], sys.argv[2])
    print("clean:", clean)
    byf = {}
    for r in rows: byf.setdefault(r["fault"], []).append(r["detected"])
    tot = sum(sum(v) for v in byf.values()); n = sum(len(v) for v in byf.values())
    for f, v in byf.items(): print(f"{f:22s} {sum(v)}/{len(v)}")
    print(f"TOTAL {tot}/{n}")
    for r in rows:
        if not r["detected"]: print("MISSED", r)
