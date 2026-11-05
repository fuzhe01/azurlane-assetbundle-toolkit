#!/usr/bin/env python3
"""第 1 层：映射的**静态签名比对** —— 自动找出明显不等价的映射。

## 判据（四道，全部机械可判）
```
① 参数个数：真源函数收 N 个形参；本页 impl 若是函数，形参个数应在 N-1..N+2 之间
   （差太多 ⇒ 不是同一个东西）
② 出口语义：真源是否 return 值；impl 是否 return 值
   真源 return 东西、impl 是纯副作用函数 ⇒ 可疑
③ impl 形态：impl 是**字段名 / 状态变量 / 诊断出口**时，几乎一定不是「机制等价」
   （§280 踩过：param/_tw/dragDown 这种是数据形状，不是方法）
④ 时机关键词：真源函数名里含 Drag/Update/Trigger/Reset/Change 这类
   ⇒ 本页 impl 必须出现在事件回调或每帧钩子里（否则时机错）
```
## 输出
`docs/spec/l2d_map_suspects.json`：每条映射附「可疑理由」，供人工裁决。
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
OUT = ROOT + r'\docs\spec\l2d_map_suspects.json'

# 明显是「字段/状态变量/诊断出口」的 impl 形态（几乎一定不是机制等价）
SHAPE_BAD = re.compile(r'^(__|_)(?!l2Re|ro)|^[a-z]+$|\.(last|length)$')
# 明确的诊断出口前缀
DBG_EXPORT = re.compile(r'^(__l2|__costume|__L2|__state|__hit)')

# 时机敏感的真源函数名
TIMING_SENSITIVE = re.compile(
    r'(onPoint|onDrag|onListener|onEvent|update|Update|step|trigger|Trigger|'
    r'change|Change|check|Check|reset|Reset|start|Start|stop|Stop|set|Set|'
    r'load|Load|save|Save|enable|Enable|apply|Apply)')


def strip_comments(t):
    out = []
    i, n, q = 0, len(t), None
    while i < n:
        c = t[i]
        if q:
            out.append(c)
            if c == '\\' and i + 1 < n:
                out.append(t[i + 1])
                i += 2
                continue
            if c == q:
                q = None
            i += 1
            continue
        if c in ('"', "'", '`'):
            q = c
            out.append(c)
            i += 1
            continue
        if c == '/' and i + 1 < n and t[i + 1] == '*':
            j = t.find('*/', i + 2)
            if j < 0:
                break
            out.append('\n' * t.count('\n', i, j))
            i = j + 2
            continue
        if c == '/' and i + 1 < n and t[i + 1] == '/':
            j = t.find('\n', i)
            if j < 0:
                break
            i = j
            continue
        out.append(c)
        i += 1
    return ''.join(out)


def lua_funcs():
    """真源函数名 → {arity, has_return, body_lines}"""
    out = {}
    for f in os.listdir(LUA):
        if not (f.startswith('live2d') or f == 'l2dboundsui.lua'):
            continue
        p = os.path.join(LUA, f)
        if not os.path.isfile(p):
            continue
        lines = open(p, encoding='utf-8', errors='ignore').read().split('\n')
        for i, l in enumerate(lines):
            m = re.search(r'slot0\.(\w+)\s*=\s*function\s*(.*)', l)
            if not m:
                continue
            name, args = m.group(1), m.group(2)
            # 形参个数：`function(slot0, slot1, slot2)` → 除 self 外
            am = re.match(r'\(\s*(.*?)\s*\)', args)
            params = []
            if am and am.group(1):
                params = [x.strip() for x in am.group(1).split(',') if x.strip()]
            arity = max(0, len(params) - 1)   # 去掉 self(slot0)
            # 函数体与 return
            depth, body, has_ret = 0, [], False
            for k in range(i, len(lines)):
                depth += len(re.findall(r'\bfunction\b', lines[k]))
                depth -= len(re.findall(r'\bend\b', lines[k]))
                body.append(lines[k])
                if re.search(r'\breturn\s+[^n]', lines[k]):   # return 后跟东西
                    has_ret = True
                if depth <= 0 and k > i:
                    break
                if depth <= 1 and k > i and re.match(r'\s*end\s*$', lines[k]):
                    break
            if name not in out:
                out[name] = {'arity': arity, 'has_return': has_ret,
                             'lines': len(body), 'file': f}
    return out


def js_impl_info(impl, code):
    """本页 impl 的形态信息"""
    n = len(re.findall(r'(?<![A-Za-z0-9_])' + re.escape(impl) + r'(?![A-Za-z0-9_])', code))
    if n == 0:
        return {'hits': 0, 'kind': 'missing'}
    # 是否是函数定义
    isfn = bool(re.search(r'(?:const|let|function)\s+' + re.escape(impl) + r'\s*(?:=|\()', code)) \
        or bool(re.search(r'function\s+' + re.escape(impl) + r'\s*\(', code))
    # 形参个数（只取第一个定义）
    arity = None
    m = re.search(r'(?:const|let)\s+' + re.escape(impl) + r'\s*=\s*\(([^)]*)\)\s*=>', code)
    if not m:
        m = re.search(r'function\s+' + re.escape(impl) + r'\s*\(([^)]*)\)', code)
    if m:
        ps = [x.strip() for x in m.group(1).split(',') if x.strip()]
        arity = len([x for x in ps if not x.startswith('...')])
    # 是否 return 值
    has_ret = bool(re.search(
        r'(?:const|let)\s+' + re.escape(impl) + r'\s*=\s*\([^)]*\)\s*=>\s*(?:[^{(]|\{)', code))
    return {'hits': n, 'kind': 'function' if isfn else 'value',
            'arity': arity, 'has_return': has_ret}


def main():
    code = strip_comments(open(JS, encoding='utf-8').read())
    nm = json.load(open(NM, encoding='utf-8'))
    lf = lua_funcs()

    suspects = []
    ok = []
    for name, v in sorted(nm.items()):
        impl = v.get('impl')
        if not impl or v.get('kind') == 'skip':
            continue
        src = lf.get(name)
        ji = js_impl_info(impl, code)
        reasons = []

        if ji['hits'] == 0:
            reasons.append('impl 在代码里不存在')
        # ① 参数个数
        if src and ji.get('arity') is not None and ji['kind'] == 'function':
            if not (src['arity'] - 1 <= ji['arity'] <= src['arity'] + 2):
                reasons.append(f"形参个数差太多：真源 {src['arity']} vs 本页 {ji['arity']}")
        # ② 出口语义
        if src and src['has_return'] and ji['kind'] == 'function' and not ji['has_return']:
            reasons.append('真源 return 值、本页 impl 无返回值（疑似纯副作用）')
        # ③ impl 形态：字段/状态变量/诊断出口
        if DBG_EXPORT.match(impl):
            reasons.append(f'impl 是**诊断出口**（{impl}），不是机制实现')
        elif ji['kind'] == 'value':
            reasons.append(f'impl 是**值/字段**（{impl}），不是函数（数据形状 ≠ 机制）')
        # ④ 时机
        if TIMING_SENSITIVE.search(name):
            # impl 是否出现在事件/帧钩子里
            ev = re.search(
                r'(addEventListener|ticker\.add|beforeModelUpdate|onDown|onMove|onUp|'
                r'stateApply|fireTrigger)',
                code[max(0, code.find(impl) - 800):code.find(impl) + 800] or '')
            if not ev:
                reasons.append('真源是时机敏感函数，但 impl 不在事件回调/帧钩子附近')

        rec = {'impl': impl, 'hits': ji['hits'], 'kind': ji['kind'],
               'src_arity': src['arity'] if src else None,
               'js_arity': ji.get('arity'),
               'src_return': src['has_return'] if src else None,
               'why': v.get('why', '')[:80],
               'reasons': reasons}
        if reasons:
            suspects.append((name, rec))
        else:
            ok.append((name, rec))

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump({'suspects': dict(suspects), 'passed': dict(ok)}, f,
                  ensure_ascii=False, indent=1)

    print('=' * 92)
    print('第 1 层：静态签名比对')
    print('=' * 92)
    print(f'  比对 {len(suspects)+len(ok)} 条 → 可疑 {len(suspects)} 条 / 通过 {len(ok)} 条')
    print()
    print('【可疑清单】（每条附机械理由）')
    for name, r in suspects:
        print(f'\n  ⊘ {name}  →  {r["impl"]}')
        for x in r['reasons']:
            print(f'      · {x}')
    print()
    print(f'  产物: {OUT}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
