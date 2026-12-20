"""CK3 평문 세이브용 최소 파서: 필요한 블록만 잘라 dict로 변환."""
import re
TOK = re.compile(r'"(?:[^"\\]|\\.)*"|[{}=]|[^\s{}="]+')
def parse_text(txt):
    toks = TOK.findall(txt); i = 0
    def val():
        nonlocal i
        t = toks[i]; i += 1
        if t == '{': return block()
        return t.strip('"')
    def block():
        nonlocal i
        d = {}; lst = []
        while i < len(toks) and toks[i] != '}':
            if i+1 < len(toks) and toks[i+1] == '=':
                k = toks[i].strip('"'); i += 2; v = val()
                if k in d:
                    if not isinstance(d[k], list) or not getattr(d[k], '_multi', False):
                        m = Multi([d[k]]); d[k] = m
                    d[k].append(v)
                else: d[k] = v
            else: lst.append(val())
        i += 1
        if lst and not d: return lst
        if lst: d['_list'] = lst
        return d
    toks.append('}')
    return block()
class Multi(list): _multi = True

class Save:
    def __init__(self, path):
        self.lines = open(path, encoding='utf8', errors='replace').read().split('\n')
        self.top = {}
        for n, l in enumerate(self.lines):
            m = re.match(r'([A-Za-z_][A-Za-z_0-9]*)=', l)
            if m and m.group(1) not in self.top: self.top[m.group(1)] = n
    def block_at(self, start):
        depth = 0; out = []
        for l in self.lines[start:]:
            out.append(l); depth += l.count('{') - l.count('}')
            if depth <= 0 and '{' in ''.join(out): break
        txt = '\n'.join(out); return parse_text(txt[txt.index('=')+1:].strip()[1:])
    def section(self, name): return self.block_at(self.top[name])
    def index_living(self):
        s = self.top['living']; idx = {}; n = s + 1
        while n < len(self.lines):
            l = self.lines[n]
            m = re.match(r'(\d+)=\{', l)
            if m: idx[m.group(1)] = n
            elif re.match(r'[A-Za-z_]', l): break
            n += 1
        self.living = idx; return idx
    def char(self, cid):
        cid = str(cid)
        return self.block_at(self.living[cid]) if cid in self.living else None
