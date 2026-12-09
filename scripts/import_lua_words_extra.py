#!/usr/bin/env python3
"""把游戏 lua 的 `ship_skin_words_extra` / `ship_skin_expression` 转成项目用的 json。

## 为什么需要（S1086 深查结论）
```
好感度追加台词的**真源**是 `sharecfg/ship_skin_words_extra.lua`（不是 main_extra 字段）
  真源读取点：`view/helper/shipwordhelper.lua:4`  `slot3 = pg.ship_skin_words_extra`
  池容量算法：`shipwordhelper.lua:313-331 GetMainSceneWordCnt`
    slot3 = #split(main,"|")            基础
    slot4,slot5 = uv3(skinId,intimacy)  好感度追加
    slot3 += getCount(slot5)

表情的真源是 `sharecfg/ship_skin_expression.lua`（2.29 MB）
  建议 §5.3 要求"按 painting 名查，不能全局统一"

## 本机路径
```
D:\\AzurLaneLuaScripts\\CN\\sharecfg\\ship_skin_words_extra.lua   882 KB / 478 条目
D:\\AzurLaneLuaScripts\\CN\\sharecfg\\ship_skin_expression.lua   2.29 MB
```

## 输出
```
inputs/gamecfg/ship_skin_words_extra.json    {皮肤行id: {字段: [[阈值, "台词"], ...]}}
inputs/gamecfg/ship_skin_expression.json     {皮肤行id: {"default": 0, "touch": 2, ...}}
```
"""
import io
import json
import os
import re
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))

if _HERE not in sys.path:

    sys.path.insert(0, _HERE)

import paths as P  # noqa: E402

ROOT = P.ROOT
LUA = r'D:\AzurLaneLuaScripts\CN\sharecfg'
OUT = os.path.join(ROOT, 'inputs', 'gamecfg')


def _read(p):
    s = io.open(p, encoding='utf-8', errors='replace').read()
    # 去掉 BOM / 注释行
    s = re.sub(r'^\ufeff', '', s)
    return s


def _unescape(t):
    return (t.replace('\\n', '\n').replace('\\"', '"')
             .replace('\\t', '\t').replace('\\\\', '\\'))


def parse_words_extra(path):
    """`pg.base.ship_skin_words_extra[<id>] = { 字段 = "" | {{阈值,"台词"},...} }`"""
    s = _read(path)
    out = {}
    # 按条目切
    for m in re.finditer(r'pg\.base\.ship_skin_words_extra\[(\d+)\] = \{', s):
        sid = m.group(1)
        # 从 { 起做括号配对找匹配的 }
        i = s.index('{', m.end() - 1)
        depth, j = 0, i
        while j < len(s):
            if s[j] == '{':
                depth += 1
            elif s[j] == '}':
                depth -= 1
                if depth == 0:
                    break
            j += 1
        body = s[i + 1:j]
        ent = {}
        # 字段：空串
        for fm in re.finditer(r'(\w+)\s*=\s*"((?:[^"\\]|\\.)*)"', body):
            ent[fm.group(1)] = _unescape(fm.group(2))
        # 字段：数组 {{阈值,"台词"},...}
        for fm in re.finditer(r'(\w+)\s*=\s*\{', body):
            name = fm.group(1)
            k = body.index('{', fm.end() - 1)
            depth2, e2 = 0, k
            while e2 < len(body):
                if body[e2] == '{':
                    depth2 += 1
                elif body[e2] == '}':
                    depth2 -= 1
                    if depth2 == 0:
                        break
                e2 += 1
            arrbody = body[k + 1:e2]
            items = []
            for im in re.finditer(r'\{\s*(\d+)\s*,\s*"((?:[^"\\]|\\.)*)"\s*\}', arrbody):
                items.append([int(im.group(1)), _unescape(im.group(2))])
            if items:
                ent[name] = items
        out[sid] = ent
    return out


def parse_expression(path):
    """`pg.base.ship_skin_expression.<painting> = { default="", touch="2", ... }`

    ⚠️ 键是 **painting 名**（字符串，如 `dunkeerke` / `A2_2`），**不是数字 id**
       ⇒ 印证建议 §5.3：「必须按 painting 名查，不能全局统一」
       实测 2094 条目，字段含 painting/touch2/lose/feeling1..5/hp_warning/propose/main_N
    """
    s = _read(path)
    out = {}
    for m in re.finditer(r'pg\.base\.ship_skin_expression\.(\w+) = \{', s):
        sid = m.group(1)
        i = s.index('{', m.end() - 1)
        depth, j = 0, i
        while j < len(s):
            if s[j] == '{':
                depth += 1
            elif s[j] == '}':
                depth -= 1
                if depth == 0:
                    break
            j += 1
        body = s[i + 1:j]
        ent = {}
        for fm in re.finditer(r'(\w+)\s*=\s*"((?:[^"\\]|\\.)*)"', body):
            v = _unescape(fm.group(2))
            if v.strip():                    # 空串无意义，不存
                ent[fm.group(1)] = v
        if ent:
            out[sid] = ent
    return out


def main():
    we = os.path.join(LUA, 'ship_skin_words_extra.lua')
    ex = os.path.join(LUA, 'ship_skin_expression.lua')
    for p in (we, ex):
        if not os.path.isfile(p):
            print('⊘ 缺文件: %s' % p)
            return 2

    d1 = parse_words_extra(we)
    print('words_extra: %d 条目' % len(d1))
    n_th = sum(1 for v in d1.values() for k, x in v.items()
               if isinstance(x, list) for _ in x)
    print('  含阈值台词条数: %d' % n_th)
    ths = sorted({t for v in d1.values() for k, x in v.items()
                  if isinstance(x, list) for t, _ in x})
    print('  阈值取值: %s' % ths[:10])
    json.dump(d1, open(os.path.join(OUT, 'ship_skin_words_extra.json'), 'w',
                       encoding='utf-8'), ensure_ascii=False)

    d2 = parse_expression(ex)
    print('expression: %d 条目' % len(d2))
    fk = sorted({k for v in d2.values() for k in v})
    print('  字段名（前 12）: %s' % fk[:12])
    json.dump(d2, open(os.path.join(OUT, 'ship_skin_expression.json'), 'w',
                       encoding='utf-8'), ensure_ascii=False)

    print('\n落盘:')
    for f in ('ship_skin_words_extra.json', 'ship_skin_expression.json'):
        p = os.path.join(OUT, f)
        print('  %-32s %d B' % (f, os.path.getsize(p)))
    return 0


if __name__ == '__main__':
    sys.exit(main())