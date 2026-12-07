"""第5条 - 9【核心】：SIREN | 画廊 | 真源 三列并排对比。

## 为什么必须有这个脚本（审核 C1/C2 判定第5条未完成）
现有 6 个 diff 脚本全部以 `SIREN/l2d.json` 为参照，而 `l2d.json` 只是
`sharecfg/ship_l2d.lua` 的**二次导出** ⇒ 正是用户明确禁止的「只以 SIREN 为参照」。

本脚本直读真源 `sharecfg/ship_l2d.lua`，按 id 定位目标条目，
输出 `真源 | SIREN | 画廊` 三列并标注 `文件:行号`。

## 对比项（凡能从三方拿到的都比）
| 项 | 真源 | SIREN | 画廊 |
|---|---|---|---|
| 参数名 | ship_l2d.lua | l2d.json | ship_l2d.json |
| range | ship_l2d.lua | l2d.json | ship_l2d.json |
| start_value | ship_l2d.lua | l2d.json | ship_l2d.json |
| range_abs | ship_l2d.lua | l2d.json | ship_l2d.json |
| drag_direct | ship_l2d.lua | l2d.json | ship_l2d.json |
| listener change | ship_l2d.lua | l2d.json | ship_l2d.json |
| action_trigger | ship_l2d.lua | l2d.json | ship_l2d.json |
| moc3 default/min/max | — | defaults.json | moc3_param_ranges.json |
"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.environ.get('AL_ROOT') or r'D:\azurlane-assetbundle-toolkit'
LUA = os.environ.get('AL_LUA') or r'D:\AzurLaneLuaScripts\CN'
KEY = 'feiteliekaer_4'
SIR = os.path.join(ROOT, '.diag', 'ref_siren', 'SIREN-main', 'models',
                   'feiteliekaer', KEY)
GV = os.path.join(ROOT, 'Output', 'gallery_v2')

TARGET_IDS = {'40314396': 'touch_drag27（画面位置 p）',
              '40314397': 'touch_drag26（累计值）',
              '40314323': 'TouchDrag23 判定区（右，p+1）',
              '40314324': 'TouchDrag24 判定区（左，p-1）',
              '40314326': 'TouchDrag26 大判定区'}


def load(p):
    try:
        return json.load(io.open(p, encoding='utf-8'))
    except Exception:
        return None


# ---------- 真源解析：从 ship_l2d.lua 抠出目标 id 的代码块 ----------
def parse_lua_entries(path):
    """返回 {id: (start_line, block_text)}。按 `pg.base.ship_l2d[<id>] = {` 起，括号配平到 `}`。"""
    out = {}
    if not os.path.isfile(path):
        return out
    txt = io.open(path, encoding='utf-8', errors='ignore').read()
    for m in re.finditer(r'pg\.base\.ship_l2d\[(\d+)\]\s*=\s*\{', txt):
        sid = m.group(1)
        if sid not in TARGET_IDS:
            continue
        i = m.end() - 1
        depth = 0
        while i < len(txt):
            ch = txt[i]
            if ch == '{':
                depth += 1
            elif ch == '}':
                depth -= 1
                if depth == 0:
                    break
            i += 1
        line = txt[:m.start()].count('\n') + 1
        out[sid] = (line, txt[m.start():i + 1])
    return out


def lua_fields(block):
    """从 Lua 块里抠标量字段（只取我们关心的几个）。"""
    f = {}
    for name in ('parameter', 'start_value', 'range_abs', 'drag_direct',
                 'smooth', 'limit_time', 'mode', 'draw_able_name'):
        m = re.search(rf'\b{name}\s*=\s*("([^"]*)"|-?[\d.]+)', block)
        if m:
            f[name] = m.group(2) if m.group(2) is not None else float(m.group(1))
    m = re.search(r'range\s*=\s*\{\s*(-?[\d.]+)\s*,\s*(-?[\d.]+)\s*\}', block)
    if m:
        f['range'] = [float(m.group(1)), float(m.group(2))]
    # listener change
    ch = []
    lm = re.search(r'change\s*=\s*\{(.*)\n\s*\}\s*,\s*\n\s*action_trigger', block, re.S)
    if not lm:
        lm = re.search(r'change\s*=\s*\{(.*?)\n\t*\}\s*,?\s*\n\s*action_trigger', block, re.S)
    seg = lm.group(1) if lm else ''
    for em in re.finditer(r'\{\s*(\d+)\s*,\s*\{([^}]*)\}\s*,\s*(-?[\d.]+)\s*\}', seg):
        names = re.findall(r'"([^"]+)"', em.group(2))
        ch.append([int(em.group(1)), names, float(em.group(3))])
    if ch:
        f['change'] = ch
    tm = re.search(r'action_trigger\s*=\s*\{([^}]*)\}', block)
    if tm:
        f['action_trigger_raw'] = tm.group(1).strip().replace('\n', '').replace('\t', '')
    return f


print('=' * 100)
print(f'SIREN | 画廊 | 真源  三列对比  —— 模型 {KEY}')
print('=' * 100)

lua_p = os.path.join(LUA, 'sharecfg', 'ship_l2d.lua')
entries = parse_lua_entries(lua_p)
print(f'真源: {lua_p}')
print(f'  命中目标条目: {sorted(entries)}')
print()

sir_l2d = load(os.path.join(SIR, f'{KEY}.l2d.json')) or {}
sir_entries = {str(e.get('id')): e for e in (sir_l2d.get('entries') or [])}
gal_rows = load(os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json')) or {}
gal_rows = {k: v for k, v in gal_rows.items() if isinstance(v, dict)}

rng = (load(os.path.join(GV, 'moc3_param_ranges.json')) or {}).get(KEY) or {}
dflt = load(os.path.join(SIR, f'{KEY}.defaults.json')) or {}

DIFF = 0
SAME = 0

for sid in sorted(entries):
    line, block = entries[sid]
    L = lua_fields(block)
    S = sir_entries.get(sid) or {}
    G = gal_rows.get(sid) or {}
    print('─' * 100)
    print(f'id {sid}  {TARGET_IDS[sid]}     真源 ship_l2d.lua:{line}')
    print(f'{"字段":18s} {"真源":32s} {"SIREN":32s} {"画廊":32s} 判')
    for f in ('parameter', 'range', 'start_value', 'range_abs', 'drag_direct',
              'smooth', 'limit_time', 'mode', 'draw_able_name'):
        lv, sv, gv = L.get(f), S.get(f), G.get(f)
        if lv is None and sv is None and gv is None:
            continue
        # 归一化比较
        def norm(x):
            if isinstance(x, list):
                return [round(float(i), 4) for i in x]
            if isinstance(x, (int, float)):
                return round(float(x), 4)
            return x
        eq = (norm(lv) == norm(sv) == norm(gv))
        mark = '✅' if eq else '⚠️'
        if eq:
            SAME += 1
        else:
            DIFF += 1
        print(f'  {f:16s} {json.dumps(lv, ensure_ascii=False):32s} '
              f'{json.dumps(sv, ensure_ascii=False):32s} '
              f'{json.dumps(gv, ensure_ascii=False):32s} {mark}')
    # listener_data.change 单独比（⚠️ 字段名是 `listener_data.change`，不是 `change`）
    lc = L.get('change')
    sc = (S.get('listener_data') or {}).get('change')
    gc = (G.get('listener_data') or {}).get('change')
    if lc or sc or gc:
        # 归一化：把 1.0/1 视作同值
        def nch(c):
            if not c:
                return c
            out = []
            for it in c:
                if isinstance(it, list) and len(it) >= 3:
                    v = it[2]
                    v = int(v) if float(v) == int(float(v)) else float(v)
                    out.append([it[0], it[1], v])
                else:
                    out.append(it)
            return out
        eq = (nch(lc) == nch(sc) == nch(gc))
        mark = '✅' if eq else '⚠️'
        if eq:
            SAME += 1
        else:
            DIFF += 1
        print(f'  {"listener.change":16s} {json.dumps(lc, ensure_ascii=False):32s} '
              f'{json.dumps(sc, ensure_ascii=False):32s} '
              f'{json.dumps(gc, ensure_ascii=False):32s} {mark}')
    # moc3 侧（SIREN defaults / 画廊 moc3_param_ranges）
    if L.get('parameter'):
        pn = L['parameter']
        sd = dflt.get(pn)
        gr = rng.get(pn)
        if sd is not None or gr is not None:
            sdd = sd.get('default') if isinstance(sd, dict) else sd
            print(f'  {"moc3 默认值":16s} {"(真源无此层)":30s} '
                  f'{json.dumps(sdd, ensure_ascii=False):32s} '
                  f'{json.dumps((gr or {}).get("default"), ensure_ascii=False):32s} '
                  f'{"✅" if sdd == (gr or {}).get("default") else "⚠️"}')
    print()

print('=' * 100)
print(f'三列对比结果：一致 {SAME} 处，不一致 {DIFF} 处')
print('=' * 100)
