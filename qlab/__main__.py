import sys, json
from qlab import validate
if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "validate":
        q = json.load(open(sys.argv[2], encoding="utf8")); st = json.load(open(sys.argv[3], encoding="utf8"))
        r = validate.check(q, st)
        print(("PASS" if r["pass"] else "FAIL"), f"fail={r['fail']} warn={r['warn']} paths={len(r['paths'])}")
        for i in r["issues"]:
            print(f"  [{i['stage']}/{i['severity']}] {i['code']} @ {i['where']}: {i['msg']}")
