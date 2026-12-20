"""참고 이벤트(바닐라)에서 쓰인 키를 모아 '확인된 어휘'로 쓴다.
script_docs 로그가 생기면 여기서 전체 목록으로 교체한다."""
import re, glob, os
REF = os.path.join(os.path.dirname(__file__), "..", "ref")
CACHE = os.path.join(os.path.dirname(__file__), "vocab_cache.json")
def harvest():
    """ref/(게임 파일, 저장소에 올리지 않음)가 있으면 거기서 뽑고 캐시를 갱신, 없으면 캐시(키 이름만)를 쓴다."""
    import json
    if not glob.glob(os.path.join(REF, "**", "*.txt"), recursive=True):
        return json.load(open(CACHE, encoding="utf8"))
    out = _harvest_ref()
    json.dump(out, open(CACHE, "w", encoding="utf8"), ensure_ascii=False, indent=1)
    return out
def _harvest_ref():
    txt = "\n".join(open(f, encoding="utf-8-sig").read() for f in glob.glob(os.path.join(REF, "**", "*.txt"), recursive=True))
    mods = set(re.findall(r"modifier\s*=\s*([a-z0-9_]+_modifier)\b", txt))
    hooks = set(re.findall(r"type\s*=\s*([a-z_]+_hook)\b", txt))
    stress = set(re.findall(r"\b((?:minor|medium|major)_stress_impact_(?:gain|loss))\b", txt))
    flags = set(re.findall(r"add_character_flag\s*=\s*\{?\s*(?:flag\s*=\s*)?([a-z0-9_]+)", txt))
    return {"modifiers": sorted(mods), "hooks": sorted(hooks), "stress": sorted(stress), "vanilla_flags": sorted(flags)}
RELATIONS = {"rival", "nemesis", "friend", "best_friend", "lover", "soulmate", "potential_rival", "potential_friend"}
STRESS_UNITS = {"minor": 1, "medium": 2, "major": 3}
