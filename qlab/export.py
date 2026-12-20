"""퀘스트 JSON → CK3 모드 파일 (이벤트 스크립트, 한국어 텍스트, 수정치, 디시전).

문법은 ref/의 바닐라 이벤트에서 확인한 형태를 따른다.
인물은 역사 ID(character:N)로 불러 진입 이벤트에서 save_scope_as로 저장하고,
본문의 {alias}는 [alias.GetFirstName]으로 바꾼다.
게임 안 로드 검증은 아직 하지 않았다 → check_export()는 문법 수준(괄호·텍스트 키)만 본다.
"""
import json, os, re, sys

STRESS = {"minor": "minor", "medium": "medium", "major": "major"}

def _scope(alias):
    return "root" if alias == "player" else f"scope:{alias}"

def _cond(c):
    k = c["cond"]
    if k == "has_trait":
        inner = f"has_trait = {c['trait']}"
        return inner if c.get("char", "player") == "player" else f"{_scope(c['char'])} = {{ {inner} }}"
    if k == "not_trait": return "NOT = { " + _cond({**c, "cond": "has_trait"}) + " }"
    if k == "min_gold": return f"gold >= {c['value']}"
    if k == "min_prestige": return f"prestige >= {c['value']}"
    if k == "min_skill": return f"{c['skill']} >= {c['value']}"
    if k == "has_flag": return f"has_character_flag = {c['key']}"
    if k == "not_flag": return f"NOT = {{ has_character_flag = {c['key']} }}"
    if k == "has_relation": return f"has_relation_{c['relation']} = {_scope(c['target'])}"
    raise ValueError(k)

def _effect(x, ind):
    t = x["type"]; p = "\t" * ind
    if t == "add_gold": return f"{p}add_gold = {x['value']}"
    if t == "add_prestige": return f"{p}add_prestige = {x['value']}"
    if t == "add_piety": return f"{p}add_piety = {x['value']}"
    if t == "add_trait": return f"{p}add_trait = {x['trait']}"
    if t == "remove_trait": return f"{p}remove_trait = {x['trait']}"
    if t == "add_modifier":
        dur = f" years = {x['years']}" if x.get("years") else ""
        return f"{p}add_character_modifier = {{ modifier = {x['key']}{dur} }}"
    if t == "remove_modifier": return f"{p}remove_character_modifier = {x['key']}"
    if t == "add_flag":
        dur = f" days = {x['days']}" if x.get("days") else ""
        return f"{p}add_character_flag = {{ flag = {x['key']}{dur} }}"
    if t == "remove_flag": return f"{p}remove_character_flag = {x['key']}"
    if t == "add_opinion":
        mod = "pleased_opinion" if x["value"] >= 0 else "annoyed_opinion"
        return (f"{p}reverse_add_opinion = {{\n{p}\ttarget = {_scope(x['target'])}\n"
                f"{p}\tmodifier = {mod}\n{p}\topinion = {x['value']}\n{p}}}")
    if t == "add_hook":
        return f"{p}add_hook = {{ target = {_scope(x['target'])} type = {x['hook']} }}"
    if t == "set_relation":
        return (f"{p}{_scope(x['target'])} = {{\n{p}\tset_relation_{x['relation']}_effect = {{\n"
                f"{p}\t\tTARGET = root\n{p}\t\tREASON = {x.get('reason', 'rival_historical')} # TODO: 유효한 REASON 키 확인\n{p}\t}}\n{p}}}")
    if t == "trigger_event":
        return f"{p}trigger_event = {{ id = {x['event']} days = {x.get('days', 1)} }}"
    raise ValueError(t)

def _stress(options_effects, ind):
    lv = [x["level"] for x in options_effects if x["type"] == "stress"]
    if not lv: return []
    lvl, d = lv[0].split("_"); p = "\t" * ind
    return [f"{p}stress_and_fulfillment_impact = {{", f"{p}\tbase = {lvl}_stress_impact_{d}", f"{p}}}"]

def _loc_text(s, ents):
    def rep(m):
        a = m.group(1)
        return "[ROOT.Char.GetFirstName]" if a == "player" else f"[{a}.GetFirstName]"
    return re.sub(r"\{(\w+)\}", rep, s).replace('"', '\\"')

def export(q, st, out):
    ents = st["entities"]; ns = q["id"]
    ev_lines = [f"# 생성: quest-lab ({q['id']} v{q.get('version')}) — 세이브 {st['save_date']} 기준", f"namespace = {ns}", ""]
    loc = ["l_korean:"]
    used_chars = [a for a in q["uses"] if a != "player" and ents.get(a, {}).get("history_id")]
    for e in q["events"]:
        eid = e["id"]
        ev_lines += [f"{eid} = {{", "\ttype = character_event",
                     f"\ttitle = {eid}.t", f"\tdesc = {eid}.desc", f"\ttheme = {e.get('theme', 'laamp')}"]
        ports = e.get("portraits", [])
        if ports: ev_lines.append(f"\tleft_portrait = {{ character = {_scope(ports[0])} }}")
        if len(ports) > 1: ev_lines.append(f"\tright_portrait = {{ character = {_scope(ports[1])} }}")
        if e.get("trigger"):
            ev_lines += ["\ttrigger = {"] + [f"\t\t{_cond(c)}" for c in e["trigger"]] + ["\t}"]
        if e.get("entry"):
            ev_lines.append("\timmediate = {")
            for a in used_chars:
                ev_lines.append(f"\t\tcharacter:{ents[a]['history_id']} = {{ save_scope_as = {a} }}")
            ev_lines.append("\t}")
        loc += [f' {eid}.t: "{_loc_text(e["title"], ents)}"', f' {eid}.desc: "{_loc_text(e["desc"], ents)}"']
        for o in e["options"]:
            key = f"{eid}.{o['id']}"
            ev_lines += ["\toption = {", f"\t\tname = {key}"]
            if o.get("conditions"):
                ev_lines += ["\t\ttrigger = {"] + [f"\t\t\t{_cond(c)}" for c in o["conditions"]] + ["\t\t}"]
            for x in o["effects"]:
                if x["type"] != "stress": ev_lines.append(_effect(x, 2))
            ev_lines += _stress(o["effects"], 2)
            ai = o.get("ai", {"base": 100})
            ev_lines += ["\t\tai_chance = {", f"\t\t\tbase = {ai.get('base', 100)}"]
            for t, f in (ai.get("trait_factors") or {}).items():
                ev_lines += ["\t\t\tmodifier = {", f"\t\t\t\tfactor = {f}", f"\t\t\t\thas_trait = {t}", "\t\t\t}"]
            ev_lines += ["\t\t}", "\t}"]
            loc.append(f' {key}: "{_loc_text(o["text"], ents)}"')
        ev_lines += ["}", ""]
    mods = [f"{m['key']} = {{"] if False else []
    for m in q.get("modifiers", []):
        mods += [f"{m['key']} = {{"] + [f"\t{k} = {v}" for k, v in m["effects"].items()] + ["}", ""]
        loc.append(f' {m["key"]}: "{m["desc"]}"')
    decs = []
    for d in q.get("decisions", []):
        cond = "\n".join(f"\t\thas_character_flag = {f}" for f in d["requires_flags"])
        decs += [f"{d['key']} = {{", "\tis_shown = {", cond, "\t}",
                 "\teffect = {", f"\t\t# TODO: 디시전 결과는 기획 확정 후 작성", "\t}",
                 "\tai_check_interval = 0", "}", ""]
        loc += [f' {d["key"]}: "{d["title"]}"', f' {d["key"]}_desc: "{d["title"]}"']
    files = {
        f"events/{ns}_events.txt": "\n".join(ev_lines),
        f"localization/korean/{ns}_l_korean.yml": "\ufeff" + "\n".join(loc) + "\n",
        f"common/modifiers/{ns}_modifiers.txt": "\n".join(mods),
        f"common/decisions/{ns}_decisions.txt": "\n".join(decs),
    }
    files["descriptor.mod"] = 'version="1.0"\ntags={ "Events" }\nname="Hereward Quest Lab"\nsupported_version="1.21.*"\n'
    for rel, txt in files.items():
        path = os.path.join(out, rel); os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, "w", encoding="utf-8").write(txt)
    return files

def check_export(files):
    """문법 수준 점검: 괄호 균형, 스크립트가 부르는 텍스트 키가 yml에 있는지."""
    issues = []
    loc = "".join(v for k, v in files.items() if k.endswith(".yml"))
    for k, v in files.items():
        if k.endswith(".txt"):
            body = re.sub(r"#.*", "", v)
            if body.count("{") != body.count("}"):
                issues.append(f"{k}: 괄호 불균형 {body.count('{')}/{body.count('}')}")
            for key in re.findall(r"(?:title|desc|name) = ([\w.]+)", body):
                if f" {key}:" not in loc:
                    issues.append(f"{k}: 텍스트 키 없음 {key}")
    return issues

if __name__ == "__main__":
    st = json.load(open(sys.argv[1], encoding="utf8")); out = sys.argv[2]
    allfiles = {}
    for qp in sys.argv[3:]:
        q = json.load(open(qp, encoding="utf8"))
        allfiles.update(export(q, st, out))
    issues = check_export(allfiles)
    print("export files:", len(allfiles), "| issues:", issues or "없음")
