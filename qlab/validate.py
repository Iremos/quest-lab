"""퀘스트 JSON을 코드로 검증한다 (4단계). LLM 판정(5단계)은 judge.py가 지침 파일을 만든다.

단계
  S1 구조   : 링크, 도달성, 끝나는지, 조건 없는 선택지(소프트락 방지)
  S2 참조   : 인물·칭호는 상태 파일에, 특성은 세이브 목록에, 수정치·약점은 정의/확인 목록에 있는가.
              퀘스트가 선언한 세계 사실(나이·칭호 보유·배우자)을 세이브와 대조
  S3 시뮬레이션: 플레이어 상태 복사본에 경로별 효과를 적용해
              진입 가능성, 소프트락, 의미 없는 선택, 지배 선택지, 보상 크기, 플래그·디시전 수명을 본다
  S4 AI 가중치: 플레이어 특성으로 계산한 AI 선택이 성격과 모순되지 않는가

결과: {"pass": bool, "issues": [{"stage","code","severity","where","msg"}], "paths": [...]}
severity: fail(루프에서 재생성 사유) / warn(리포트만)
"""
import copy, json, re, sys
from .vocab import harvest, RELATIONS, STRESS_UNITS

BOUNDS = {"gold": 500, "prestige": 1000, "piety": 500, "opinion": 60}
# 선택지 성향(tone) ↔ 특성. 플레이어가 왼쪽 특성을 가졌는데 AI가 오른쪽 성향을 1순위로 고르면 모순
TONE_CONFLICT = {
    "vengeful": {"mercy"}, "wrathful": {"mercy"}, "forgiving": {"vengeance"},
    "compassionate": {"cruelty"}, "sadistic": {"mercy"}, "callous": set(),
    "brave": {"caution"}, "craven": {"bold"}, "ambitious": {"withdraw"}, "content": {"ambition"},
    "greedy": {"generosity"}, "generous": {"greed"}, "honest": {"deceit"}, "deceitful": set(),
    "calm": {"rage"}, "zealous": {"impiety"}, "cynical": set(),
}
TONES = {"vengeance", "mercy", "cruelty", "caution", "bold", "ambition", "withdraw", "greed",
         "generosity", "deceit", "honesty", "rage", "piety", "impiety", "duty", "love", "neutral"}

class Checker:
    def __init__(self, quest, state):
        self.q, self.st = quest, state
        self.issues = []
        self.voc = harvest()
        self.traits = set(state["vocab"]["traits"])
        self.ents = state["entities"]
        self.events = {e["id"]: e for e in quest.get("events", [])}
        self.mod_defs = {m["key"] for m in quest.get("modifiers", [])}

    def add(self, stage, code, sev, where, msg):
        self.issues.append({"stage": stage, "code": code, "severity": sev, "where": where, "msg": msg})

    # ---------- 공통 순회 ----------
    def options(self):
        for e in self.q.get("events", []):
            for o in e.get("options", []):
                yield e, o

    @staticmethod
    def links(o):
        return [x for x in o.get("effects", []) if x.get("type") == "trigger_event"]

    # ---------- S1 구조 ----------
    def s1(self):
        ids = [e["id"] for e in self.q.get("events", [])]
        if len(ids) != len(set(ids)):
            self.add("S1", "dup_event_id", "fail", "-", "이벤트 id 중복")
        entries = [e["id"] for e in self.q.get("events", []) if e.get("entry")]
        if not entries:
            self.add("S1", "no_entry", "fail", "-", "진입 이벤트가 없음")
        for e, o in self.options():
            w = f"{e['id']}.{o['id']}"
            for l in self.links(o):
                if l.get("event") not in self.events:
                    self.add("S1", "broken_link", "fail", w, f"없는 이벤트로 연결: {l.get('event')}")
            if not o.get("effects"):
                self.add("S1", "empty_option", "fail", w, "효과가 하나도 없는 선택지")
        for e in self.q.get("events", []):
            opts = e.get("options", [])
            if not 1 <= len(opts) <= 4:
                self.add("S1", "option_count", "fail", e["id"], f"선택지 수 {len(opts)} (1~4)")
            if opts and all(o.get("conditions") for o in opts):
                self.add("S1", "no_fallback", "fail", e["id"], "모든 선택지에 조건이 걸려 있음 (소프트락 위험)")
        # 도달성
        seen, stack = set(), list(entries)
        while stack:
            x = stack.pop()
            if x in seen or x not in self.events: continue
            seen.add(x)
            for o in self.events[x].get("options", []):
                stack += [l["event"] for l in self.links(o)]
        for i in ids:
            if i not in seen:
                self.add("S1", "unreachable", "fail", i, "진입 이벤트에서 도달할 수 없음")
        # 모든 이벤트에서 끝(후속 없는 선택지)에 도달 가능한가
        can_end = {i for i in ids if any(not self.links(o) for o in self.events[i].get("options", []))}
        changed = True
        while changed:
            changed = False
            for i in ids:
                if i in can_end: continue
                if any(l["event"] in can_end for o in self.events[i].get("options", []) for l in self.links(o)):
                    can_end.add(i); changed = True
        for i in ids:
            if i not in can_end:
                self.add("S1", "no_exit", "fail", i, "이 이벤트에서 체인을 끝낼 길이 없음 (무한 순환)")

    # ---------- S2 참조 ----------
    def _ent(self, alias, where, need_char=False):
        if alias is None or alias == "player": return True
        e = self.ents.get(alias)
        if e is None:
            self.add("S2", "unknown_entity", "fail", where, f"상태 파일에 없는 인물/칭호: {alias}"); return False
        if need_char and e.get("type") == "title":
            self.add("S2", "entity_type", "fail", where, f"{alias}는 인물이 아니라 칭호"); return False
        return True

    def _trait(self, t, where):
        if t not in self.traits:
            self.add("S2", "unknown_trait", "fail", where, f"세이브의 특성 목록에 없는 키: {t}")

    def s2(self):
        for a in self.q.get("uses", []):
            self._ent(a, "uses")
        for e in self.q.get("events", []):
            for p in e.get("portraits", []):
                self._ent(p, e["id"], need_char=True)
            for c in e.get("trigger", []):
                self._cond_refs(c, e["id"])
            for a in re.findall(r"\{(\w+)(?:\.\w+)?\}", e.get("desc", "") + e.get("title", "")):
                self._ent(a, e["id"] + ".desc")
        for e, o in self.options():
            w = f"{e['id']}.{o['id']}"
            for a in re.findall(r"\{(\w+)(?:\.\w+)?\}", o.get("text", "")):
                self._ent(a, w)
            for c in o.get("conditions", []):
                self._cond_refs(c, w)
            for t in (o.get("ai", {}).get("trait_factors") or {}):
                self._trait(t, w + ".ai")
            if o.get("tone") not in TONES:
                self.add("S2", "unknown_tone", "warn", w, f"성향 태그 없음/미정의: {o.get('tone')}")
            for x in o.get("effects", []):
                t = x.get("type")
                if t in ("add_trait", "remove_trait"): self._trait(x.get("trait"), w)
                if t in ("add_modifier", "remove_modifier"):
                    if x.get("key") not in self.mod_defs and x.get("key") not in self.voc["modifiers"]:
                        self.add("S2", "unknown_modifier", "fail", w, f"정의되지 않은 수정치: {x.get('key')}")
                if t == "set_relation":
                    if x.get("relation") not in RELATIONS:
                        self.add("S2", "unknown_relation", "fail", w, f"관계 유형 미확인: {x.get('relation')}")
                    self._ent(x.get("target"), w, need_char=True)
                if t in ("add_opinion", "add_hook"):
                    self._ent(x.get("target"), w, need_char=True)
                if t == "add_hook" and x.get("hook") not in set(self.voc["hooks"]) | {"favor_hook", "weak_hook", "strong_hook"}:
                    self.add("S2", "unknown_hook", "warn", w, f"약점 유형 미확인: {x.get('hook')}")
                if t == "stress" and x.get("level") not in {f"{a}_{b}" for a in STRESS_UNITS for b in ("gain", "loss")}:
                    self.add("S2", "bad_stress", "fail", w, f"스트레스 단계 표기 오류: {x.get('level')}")
        # 선언된 세계 사실 대조
        facts = self.st["facts"]
        def eid(alias):
            return self.st["player_id"] if alias == "player" else (self.ents.get(alias) or {}).get("id")
        for f in self.q.get("facts_asserted", []):
            ft = f.get("type")
            if ft == "age":
                cid = eid(f.get("char"))
                truth = next((x["value"] for x in facts if x["type"] == "age" and x["char"] == cid), None)
                if truth is None or truth != f.get("value"):
                    self.add("S2", "fact_age", "fail", "facts", f"{f.get('char')} 나이 {f.get('value')} ≠ 세이브 {truth}")
            elif ft == "holds_title":
                cid = eid(f.get("char"))
                truth = any(x["type"] == "holds_title" and x["char"] == cid and x["title"] == f.get("title") for x in facts)
                if not truth:
                    self.add("S2", "fact_title", "fail", "facts", f"{f.get('char')}는 {f.get('title')}의 보유자가 아님")
            elif ft == "spouse_of":
                a, b = eid(f.get("a")), eid(f.get("b"))
                truth = any(x["type"] == "spouse_of" and {x["a"], x["b"]} == {a, b} for x in facts)
                if not truth:
                    self.add("S2", "fact_spouse", "fail", "facts", f"{f.get('a')}–{f.get('b')}는 배우자가 아님")
            else:
                self.add("S2", "fact_unknown", "warn", "facts", f"대조할 수 없는 사실 유형: {ft}")

    def _cond_refs(self, c, where):
        if c.get("cond") in ("has_trait", "not_trait"):
            self._trait(c.get("trait"), where)
            self._ent(c.get("char", "player"), where, need_char=True)

    # ---------- S3 시뮬레이션 ----------
    def _initial(self):
        p = self.ents["player"]
        return {"gold": p.get("gold", 0), "prestige": p.get("prestige", 0), "piety": p.get("piety", 0),
                "stress": 0, "traits": set(p.get("traits", [])), "flags": set(), "modifiers": {},
                "relations": {}, "opinion": {}, "hooks": set(), "decisions": set(),
                "skills": dict(p.get("skills", {}))}

    def _ok(self, c, s):
        k = c.get("cond")
        if k == "has_trait":
            if c.get("char", "player") != "player":
                return c["trait"] in self.ents.get(c["char"], {}).get("traits", [])
            return c["trait"] in s["traits"]
        if k == "not_trait": return not self._ok({**c, "cond": "has_trait"}, s)
        if k == "min_gold": return s["gold"] >= c["value"]
        if k == "min_prestige": return s["prestige"] >= c["value"]
        if k == "min_skill": return s["skills"].get(c["skill"], 0) >= c["value"]
        if k == "has_flag": return c["key"] in s["flags"]
        if k == "not_flag": return c["key"] not in s["flags"]
        if k == "has_relation": return s["relations"].get(c["target"]) == c["relation"]
        self.add("S3", "unknown_cond", "fail", "-", f"알 수 없는 조건: {k}")
        return False

    def _apply(self, x, s):
        t = x.get("type")
        if t in ("add_gold", "add_prestige", "add_piety"):
            s[t[4:]] += x["value"]
        elif t == "stress":
            lvl, d = x["level"].split("_")
            s["stress"] += STRESS_UNITS[lvl] * (1 if d == "gain" else -1)
        elif t == "add_trait": s["traits"].add(x["trait"])
        elif t == "remove_trait": s["traits"].discard(x["trait"])
        elif t == "add_modifier": s["modifiers"][x["key"]] = x.get("years")
        elif t == "remove_modifier": s["modifiers"].pop(x["key"], None)
        elif t == "add_flag": s["flags"].add(x["key"])
        elif t == "remove_flag": s["flags"].discard(x["key"])
        elif t == "set_relation": s["relations"][x["target"]] = x["relation"]
        elif t == "add_opinion": s["opinion"][x["target"]] = s["opinion"].get(x["target"], 0) + x["value"]
        elif t == "add_hook": s["hooks"].add((x["target"], x.get("hook")))
        elif t == "unlock_decision": s["decisions"].add(x["key"])

    @staticmethod
    def _vector(o):
        v = {"gold": 0, "prestige": 0, "piety": 0, "calm": 0, "opinion": 0}
        qual = set()
        for x in o.get("effects", []):
            t = x.get("type")
            if t in ("add_gold", "add_prestige", "add_piety"): v[t[4:]] += x["value"]
            elif t == "stress":
                lvl, d = x["level"].split("_"); v["calm"] += STRESS_UNITS[lvl] * (-1 if d == "gain" else 1)
            elif t == "add_opinion": v["opinion"] += x["value"]
            elif t != "trigger_event": qual.add(json.dumps(x, sort_keys=True, ensure_ascii=False))
            else: qual.add("→" + x["event"])
        return v, qual

    def s3(self):
        entries = [e for e in self.q.get("events", []) if e.get("entry")]
        s0 = self._initial()
        for e in entries:
            if not all(self._ok(c, s0) for c in e.get("trigger", [])):
                self.add("S3", "entry_blocked", "fail", e["id"], "이 캐릭터에게 진입 조건이 맞지 않음 (퀘스트가 뜨지 않음)")
        paths, set_flags, read_flags = [], set(), set()
        for e, o in self.options():
            for x in o.get("effects", []):
                if x.get("type") == "add_flag": set_flags.add(x["key"])
            for c in o.get("conditions", []):
                if c.get("cond") in ("has_flag", "not_flag"): read_flags.add(c["key"])
        for e in self.q.get("events", []):
            for c in e.get("trigger", []):
                if c.get("cond") in ("has_flag", "not_flag"): read_flags.add(c["key"])
        for d in self.q.get("decisions", []):
            read_flags |= set(d.get("requires_flags", []))
        removed = {x["key"] for _, o in self.options() for x in o.get("effects", []) if x.get("type") == "remove_flag"}
        # 경로 열거
        def walk(eid, s, trail, depth):
            if depth > 12:
                self.add("S3", "too_deep", "warn", eid, "경로가 12단계를 넘음"); return
            ev = self.events.get(eid)
            if not ev: return
            avail = [o for o in ev.get("options", []) if all(self._ok(c, s) for c in o.get("conditions", []))]
            if not avail:
                self.add("S3", "softlock", "fail", eid, f"경로 {' > '.join(trail)} 에서 고를 수 있는 선택지가 없음"); return
            for o in avail:
                s2 = copy.deepcopy(s)
                for x in o.get("effects", []): self._apply(x, s2)
                nxt = self.links(o)
                step = trail + [f"{eid}.{o['id']}"]
                if not nxt:
                    paths.append({"path": step, "end": s2})
                for l in nxt:
                    walk(l["event"], s2, step, depth + 1)
        for e in entries:
            walk(e["id"], s0, [], 0)
        # 선택지 비교: 같은 결과 / 지배
        for e in self.q.get("events", []):
            opts = e.get("options", [])
            vecs = [(o, *self._vector(o)) for o in opts]
            for i, (a, va, qa) in enumerate(vecs):
                for b, vb, qb in vecs[i + 1:]:
                    if va == vb and qa == qb:
                        self.add("S3", "same_outcome", "fail", e["id"], f"{a['id']}와 {b['id']}의 결과가 같음 (의미 없는 선택)")
                        continue
                    for x, vx, qx, y, vy, qy in ((a, va, qa, b, vb, qb), (b, vb, qb, a, va, qa)):
                        if qy <= qx and all(vx[k] >= vy[k] for k in vx) and any(vx[k] > vy[k] for k in vx):
                            if not y.get("conditions") or x.get("conditions") == y.get("conditions"):
                                self.add("S3", "dominated", "fail", e["id"],
                                         f"{x['id']}가 {y['id']}보다 모든 면에서 낫다 (정답이 있는 선택)")
        # 보상 크기
        for e, o in self.options():
            for x in o.get("effects", []):
                t = x.get("type")
                key = t[4:] if t in ("add_gold", "add_prestige", "add_piety") else ("opinion" if t == "add_opinion" else None)
                if key and abs(x["value"]) > BOUNDS[key]:
                    self.add("S3", "reward_bound", "fail", f"{e['id']}.{o['id']}", f"{key} {x['value']} (한도 ±{BOUNDS[key]})")
        # 수명
        for f in read_flags - set_flags:
            vanilla = f in self.voc["vanilla_flags"]
            if not vanilla:
                self.add("S3", "flag_never_set", "fail", "flags", f"조건에 쓰이지만 어디서도 설정되지 않는 플래그: {f}")
        for f in set_flags - read_flags:
            self.add("S3", "flag_never_read", "warn", "flags", f"설정만 되고 쓰이지 않는 플래그(끊긴 후속): {f}")
        for f in set_flags & read_flags:
            if f not in removed and not any(x.get("days") for _, o in self.options() for x in o.get("effects", []) if x.get("type") == "add_flag" and x["key"] == f):
                self.add("S3", "flag_leak", "warn", "flags", f"기한도 제거도 없는 플래그: {f}")
        for e, o in self.options():
            for x in o.get("effects", []):
                if x.get("type") == "add_modifier" and not x.get("years") and not x.get("permanent"):
                    self.add("S3", "modifier_no_duration", "warn", f"{e['id']}.{o['id']}", f"기간 없는 수정치: {x['key']}")
        perm = [x for _, o in self.options() for x in o.get("effects", []) if x.get("type") == "add_trait"]
        if len({x['trait'] for x in perm}) > 2:
            self.add("S3", "too_many_traits", "warn", "-", "영구 특성 부여가 2종을 넘음")
        for d in self.q.get("decisions", []):
            ok = any(set(d.get("requires_flags", [])) <= p["end"]["flags"] for p in paths)
            if not ok:
                self.add("S3", "decision_unreachable", "fail", d.get("key"), "어떤 경로로도 디시전 해금 조건을 채울 수 없음")
        self.paths = paths

    # ---------- S4 AI 가중치 ----------
    def s4(self):
        mine = set(self.ents["player"].get("traits", []))
        for e in self.q.get("events", []):
            scored = []
            for o in e.get("options", []):
                ai = o.get("ai", {"base": 100})
                w = ai.get("base", 100)
                for t, f in (ai.get("trait_factors") or {}).items():
                    if t in mine: w *= f
                scored.append((w, o))
                for t, f in (ai.get("trait_factors") or {}).items():
                    if o.get("tone") in TONE_CONFLICT.get(t, set()) and f > 1:
                        self.add("S4", "factor_contradiction", "fail", f"{e['id']}.{o['id']}",
                                 f"{t} 특성이 {o.get('tone')} 성향 선택지를 더 고르게 설정됨")
            if not scored: continue
            top = max(scored, key=lambda x: x[0])
            for t in mine:
                if top[1].get("tone") in TONE_CONFLICT.get(t, set()) and len(scored) > 1:
                    self.add("S4", "ai_personality", "fail", e["id"],
                             f"AI 헤러워드가 '{top[1].get('tone')}' 선택지({top[1]['id']})를 1순위로 고름 — {t} 특성과 모순")

    def run(self):
        self.paths = []
        self.s1(); self.s2()
        if not any(i["stage"] in ("S1",) and i["severity"] == "fail" for i in self.issues):
            self.s3()
        self.s4()
        fails = [i for i in self.issues if i["severity"] == "fail"]
        return {"quest": self.q.get("id"), "pass": not fails, "fail": len(fails),
                "warn": len(self.issues) - len(fails), "issues": self.issues,
                "paths": [{"path": p["path"], "end": {k: (sorted(v) if isinstance(v, set) else v) for k, v in p["end"].items()
                                                       if k in ("gold", "prestige", "piety", "stress", "flags", "modifiers", "relations", "decisions")}}
                          for p in self.paths]}

def check(quest, state):
    return Checker(quest, state).run()

if __name__ == "__main__":
    q = json.load(open(sys.argv[1], encoding="utf8")); st = json.load(open(sys.argv[2], encoding="utf8"))
    r = check(q, st)
    print(("PASS" if r["pass"] else "FAIL"), f"fail={r['fail']} warn={r['warn']} paths={len(r['paths'])}")
    for i in r["issues"]:
        print(f"  [{i['stage']}/{i['severity']}] {i['code']} @ {i['where']}: {i['msg']}")
