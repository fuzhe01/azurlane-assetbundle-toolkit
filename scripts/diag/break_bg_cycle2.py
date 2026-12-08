"""打破 bg_meta ↔ bg_root_labels 死锁：从 Raw 直接算 root 并发布词典。

## 死锁
`build_bg_meta.py:540` 断言 `len(bg_root_labels.labels) >= 15`
`tools/sharecfg_re/50_publish_bg_roots.py:70` 要读 `bg_meta.json` 才能算 roots
⇒ 互为前置，永远跑不通。

## 本脚本
复刻 `50_publish_bg_roots.py` 的算法，但 **root 来源从 `bg_meta.json` 换成 Raw 盘**：
```
50 的做法:  c[i['root']] += 1  其中 i 来自 bg_meta.items
本脚本:     root 由 build_bg_meta.root_of(文件名) 算（同一算法，逐字复刻）
```
`chinese_names()`（从 lua_json 抽中英对照）与 pinyin 匹配也逐字复刻。

⚠️ 这不是绕过闸门，而是**换等价数据源**：50 的 root 本来就来自文件名，
   `build_bg_meta` 的 `root_of` 就是这个算法。
"""
import io
import json
import os
import re
import sys
from collections import defaultdict

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.environ.get('AL_ROOT') or r'D:\azurlane-assetbundle-toolkit'
RAW = os.path.join(ROOT, 'Output', 'Raw')
LUA = os.path.join(ROOT, '.diag', 'sharecfg_re', 'lua_json')
OUT = os.path.join(ROOT, 'inputs', 'gamecfg', 'bg_root_labels.json')

# ---- 复刻 build_bg_meta.root_of ----
TAIL = re.compile(r'(?:_?(?:cg|sub|n|hx|battle|shop|cut|tip|light|dark|night|day|'
                  r'mask|base|temp|main)?_?\d+)+$', re.I)


def root_of(name):
    """bg_amahara_cg10 -> amahara（逐字复刻 build_bg_meta.root_of）"""
    s = name[3:] if name.startswith('bg_') else name
    prev = None
    while prev != s and len(s) >= 4:
        prev = s
        s = TAIL.sub('', s)
    return s if len(s) >= 4 else ''


# ---- 复刻 50 的 chinese_names ----
CJK_ONLY = re.compile(r'^[\u4e00-\u9fff][\u4e00-\u9fff0-9·、（）()A-Za-z\-]*$')
KEY_OK = re.compile(r'^[a-z0-9_]+$')


def py_of(cn):
    from pypinyin import lazy_pinyin
    return ''.join(lazy_pinyin(cn)).lower().replace(' ', '')


def chinese_names():
    idx = defaultdict(list)
    if not os.path.isdir(LUA):
        print(f'[FAIL] 缺 {LUA}')
        return idx
    for fn in os.listdir(LUA):
        if not fn.endswith('.json'):
            continue
        k = fn[:-5]
        if not KEY_OK.match(k):
            continue
        try:
            d = json.load(io.open(os.path.join(LUA, fn), encoding='utf-8'))
        except Exception:
            continue
        if not isinstance(d, dict):
            continue
        for rid, row in d.items():
            if not isinstance(row, dict):
                continue
            for f, v in row.items():
                if not isinstance(v, str) or not v:
                    continue
                v = v.strip()
                if not CJK_ONLY.match(v):
                    continue
                idx[py_of(v)].append({'t': fn[:-5], 'id': rid, 'f': f, 'cn': v})
    return idx


# ---- 从 Raw 算 roots ----
def scene_roots():
    c = defaultdict(int)
    if not os.path.isdir(RAW):
        return c
    for d in os.listdir(RAW):
        p = os.path.join(RAW, d)
        if not os.path.isdir(p):
            continue
        for f in os.listdir(p):
            if not f.endswith('.png'):
                continue
            r = root_of(f[:-4])
            if r:
                c[r] += 1
    return c


print('=== 从 Raw 算 roots ===')
roots = scene_roots()
print(f'  root 数: {len(roots)}')
print(f'  >=2 张的: {sum(1 for v in roots.values() if v >= 2)}')
top = sorted(roots.items(), key=lambda kv: -kv[1])[:8]
print(f'  前 8: {top}')

print()
print('=== 抽中英对照 ===')
idx = chinese_names()
print(f'  拼音索引条目: {len(idx)}')

# ---- 复刻 50 的匹配逻辑 ----
TAIL_NUM = re.compile(r'\d+$')
labels, ambiguous = {}, []
for r, n in sorted(roots.items(), key=lambda kv: -kv[1]):
    key = TAIL_NUM.sub('', re.sub(r'[^a-z0-9]', '', r.lower()))
    rows = idx.get(key, [])
    cands = sorted({x['cn'] for x in rows})
    if len(cands) == 1:
        labels[r] = {'cn': cands[0], 'n': n,
                     'src': [{'t': x['t'], 'f': x['f'], 'id': x['id']} for x in rows[:3]]}
    elif len(cands) > 1:
        ambiguous.append({'root': r, 'n': n, 'cands': cands})

print()
print(f'  确定标签: {len(labels)} 组')
print(f'  歧义: {len(ambiguous)} 组')

if len(labels) < 15:
    print(f'[FAIL] 只得到 {len(labels)} 组 < 15，不写')
    sys.exit(1)

payload = {
    'labels': labels,
    'ambiguous': ambiguous,
    'note': ('由 scripts/diag/break_bg_cycle2.py 生成：复刻 50_publish_bg_roots.py 的算法，'
             '但 root 来源从 bg_meta.json 换成 Raw 盘（build_bg_meta.root_of 同一算法），'
             '以打破 bg_meta ↔ bg_root_labels 死锁。'),
}
io.open(OUT, 'w', encoding='utf-8', newline='\n').write(
    json.dumps(payload, ensure_ascii=False, indent=1))
print(f'\n[WRITE] {OUT}（{os.path.getsize(OUT)} 字节）')
print('  前 5:', list(labels.items())[:3])