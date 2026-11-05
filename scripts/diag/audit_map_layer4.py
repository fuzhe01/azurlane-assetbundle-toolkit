#!/usr/bin/env python3
"""第 4 层：对「仅静态通过」的 44 条逐条复核。

## 复核方式（每条打印真源要点 + 本页实现位置，人工判「语义是否等价」）
人工判据三档：
```
等价    本页做的**确实是同一件事**（同语义、可证）
形态差  同一需求、不同实现形态（可接受，需标注）
不等价  只是「相关」⇒ 退回 todo
```
"""
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
LUA = r'D:\AzurLaneLuaScripts\CN\view\ship'
JS = ROOT + r'\gallery_src\index.html'
NM = ROOT + r'\docs\spec\l2d_name_map.json'
EV = ROOT + r'\docs\spec\l2d_map_evidence.json'


def lua_body(fn):
    """返回真源函数体（最多 14 行）"""
    for f in os.listdir(LUA):
        if not (f.startswith('live2d') or f == 'l2dboundsui.lua'):
            continue
        p = os.path.join(LUA, f)
        if not os.path.isfile(p):
            continue
        lines = open(p, encoding='utf-8', errors='ignore').read().split('\n')
        for i, l in enumerate(lines):
            if re.search(r'slot0\.' + re.escape(fn) + r'\s*=\s*function', l):
                depth, out = 0, []
                for k in range(i, min(i + 20, len(lines))):
                    depth += len(re.findall(r'\bfunction\b', lines[k])) - len(re.findall(r'\bend\b', lines[k]))
                    out.append(lines[k].rstrip())
                    if depth <= 0 and k > i:
                        break
                return f, i + 1, out
    return None, None, None


def js_snippet(impl, code):
    """本页 impl 的定义片段（最多 10 行）"""
    m = re.search(r'(?:const|let|function)\s+' + re.escape(impl) + r'\s*(?:=|\()', code)
    if not m:
        return None
    line = code[:m.start()].count('\n') + 1
    lines = code.split('\n')
    s = max(0, line - 1)
    return line, [x.rstrip() for x in lines[s:s + 10]]


def main():
    ev = json.load(open(EV, encoding='utf-8'))
    nm = json.load(open(NM, encoding='utf-8'))
    code = open(JS, encoding='utf-8').read()

    print('=' * 100)
    print('第 4 层：仅静态通过的映射逐条复核（真源 vs 本页并排）')
    print('=' * 100)

    for item in ev.get('static_only', []):
        fn, impl = item['fn'], item['impl']
        f, ln, body = lua_body(fn)
        js_r = js_snippet(impl, code)
        jl, js = js_r if js_r else (None, None)
        print(f'\n── {fn}  →  {impl} ──')
        if body:
            print(f'  真源 {f}:{ln}')
            for x in body[:8]:
                print(f'    {x[:96]}')
        else:
            print('  真源: 未找到')
        if js:
            print(f'  本页第 {jl} 行')
            for x in js[:8]:
                print(f'    {x[:96]}')
        else:
            print('  本页: 未找到定义')
    return 0


if __name__ == '__main__':
    sys.exit(main())
