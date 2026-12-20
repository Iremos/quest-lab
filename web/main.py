"""quest-lab 데모 서버 (FastAPI).

LLM 없이 돌아간다: 미리 생성·기록된 퀘스트를 보여 주고, 검증기와 결함 주입은 서버에서 실시간 실행한다.
실행: uvicorn web.main:app --port 7860
"""
import copy, glob, json, os
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from qlab.validate import check
from qlab.inject import CODE_FAULTS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUN = os.environ.get("QLAB_RUN", "hereward_1066")
RUN_DIR = os.path.join(ROOT, "runs", RUN)
STATE = json.load(open(os.path.join(ROOT, "state", f"{RUN}.json"), encoding="utf8"))

DISPLAY = {  # 화면 표시용 한국어 이름 (세이브의 first_name은 영문 키)
    "Hereweard": "헤러워드", "Turfida": "투르피다", "Boudewijn": "보두앵", "Gyrth": "기르스",
    "Harold": "해럴드", "William": "윌리엄", "Haraldr": "하랄",
}
FAULT_LABELS = {
    "wrong_age": ("세계 사실", "인물 나이를 틀리게 선언"),
    "wrong_title": ("세계 사실", "엉뚱한 칭호 보유를 선언"),
    "wrong_spouse": ("세계 사실", "배우자가 아닌 인물을 배우자로"),
    "unknown_entity": ("참조", "세이브에 없는 인물을 본문에 등장"),
    "unknown_trait": ("참조", "존재하지 않는 특성 키"),
    "undefined_modifier": ("참조", "정의하지 않은 수정치 사용"),
    "broken_link": ("구조", "없는 이벤트로 연결"),
    "unreachable": ("구조", "도달할 수 없는 이벤트 추가"),
    "no_fallback": ("구조", "모든 선택지에 조건 (소프트락)"),
    "no_exit": ("구조", "끝나지 않는 순환"),
    "dominated_option": ("선택 설계", "모든 면에서 나은 선택지 추가"),
    "same_outcome": ("선택 설계", "말만 다르고 결과가 같은 선택지"),
    "reward_out_of_bound": ("선택 설계", "금화 5000 보상"),
    "entry_blocked": ("시뮬레이션", "이 캐릭터에게 뜨지 않는 진입 조건"),
    "flag_never_set": ("시뮬레이션", "어디서도 안 세우는 플래그를 조건으로"),
    "decision_unreachable": ("시뮬레이션", "서로 다른 분기의 플래그를 동시에 요구하는 디시전"),
    "ai_personality": ("AI 성격", "복수심 강한 캐릭터가 자비를 1순위로"),
}

def _quest_files():
    out = {}
    for p in sorted(glob.glob(os.path.join(RUN_DIR, "quests", "*.json"))):
        q = json.load(open(p, encoding="utf8"))
        out.setdefault(q["id"], {})[q["version"]] = q
    return out

QUESTS = _quest_files()

app = FastAPI(title="quest-lab demo")

@app.get("/api/overview")
def overview():
    ents = {}
    for a, e in STATE["entities"].items():
        d = dict(e)
        if d.get("name"): d["display"] = DISPLAY.get(d["name"], d["name"])
        ents[a] = d
    load = lambda n: json.load(open(os.path.join(RUN_DIR, n), encoding="utf8"))
    inj = load("eval/injection_code.json")
    return {"save_date": STATE["save_date"], "entities": ents, "wars": STATE["wars"],
            "facts": STATE["facts"], "concepts": load("concepts.json"), "loop": load("loop_log.json"),
            "injection": inj,
            "quests": {qid: {"title": vs[max(vs)]["title"], "versions": sorted(vs)} for qid, vs in QUESTS.items()},
            "faults": [{"key": k, "group": FAULT_LABELS[k][0], "label": FAULT_LABELS[k][1]}
                       for k in CODE_FAULTS if k in FAULT_LABELS]}

@app.get("/api/quest/{qid}/{ver}")
def quest(qid: str, ver: int):
    q = QUESTS.get(qid, {}).get(ver)
    if not q: raise HTTPException(404)
    return {"quest": q, "report": check(copy.deepcopy(q), STATE)}

class InjectReq(BaseModel):
    qid: str
    ver: int
    fault: str

@app.post("/api/inject")
def inject(r: InjectReq):
    q = QUESTS.get(r.qid, {}).get(r.ver)
    if not q or r.fault not in CODE_FAULTS: raise HTTPException(404)
    fn, expect = CODE_FAULTS[r.fault]
    mq = fn(copy.deepcopy(q), STATE)
    if mq is None: raise HTTPException(400, "이 퀘스트에는 적용할 수 없는 결함")
    rep = check(copy.deepcopy(mq), STATE)
    got = {i["code"] for i in rep["issues"] if i["severity"] == "fail"}
    return {"quest": mq, "report": rep, "expected": sorted(expect), "detected": bool(got & expect),
            "label": FAULT_LABELS.get(r.fault, ("", r.fault))[1]}

class ValidateReq(BaseModel):
    quest: dict

@app.post("/api/validate")
def validate(r: ValidateReq):
    return check(copy.deepcopy(r.quest), STATE)

STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
app.mount("/static", StaticFiles(directory=STATIC), name="static")

@app.get("/")
def index():
    return FileResponse(os.path.join(STATIC, "index.html"))
