"""把表情差分命名接进索引：`sk.faces` → `sk.faceNames`。

## 数据来源（权威，不是猜的）
```
inputs/gamecfg/ship_skin_expression.json
  { "<painting>": { "<voice_key>": "<脸贴片编号>", ... } }
例：ougen_8 → {"feeling1":"10", "touch":"2", "home":"4", ...}

inputs/gamecfg/character_voice.json
  { "<voice_key>": {"voice_name": "<中文名>"}, ... }
例：feeling1 → 失望、touch → 普通触摸、home → 回港
```

## 输出
`sk.faceNames = { "<编号>": "<中文名>", ... }`
同一个编号可能对应多个 key（`ougen_8` 的 `2` 同时是 `touch`/`login`/`upgrade`/`main_1`），
取**语义最有辨识度**的那个（触摸/表情类优先于登录/强化这类系统事件）。

## ⚠️ 用户明确记下但暂不改的一点
> 「表情1一般就是原图的对应表情，这个重复你先记着，暂时不改」
⇒ 「表情1 == 原图」的重复问题**本轮不处理**，只在文档里记一笔。
"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import paths as P  # noqa: E402
ROOT = P.ROOT
# 同一编号多 key 时的**取用优先级**（越靠前越优先）
# 理由：玩家打开表情栏最想看到「这是什么表情」，而不是「这会触发哪个系统事件」
PRIORITY = [
    'feeling1', 'feeling2', 'feeling3', 'feeling4', 'feeling5',   # 好感度表情最直观
    'touch', 'touch2', 'headtouch',                                # 触摸反应
    'propose', 'detail',                                           # 誓约/详情（表情差异明显）
    'home', 'login', 'mail', 'mission', 'mission_complete',        # 系统事件
    'battle', 'skill', 'lose', 'win_mvp', 'upgrade',
    'expedition', 'gift_prefer', 'hp_warning',
    'main_1', 'main_2', 'main_3',                                  # main_* 没有官方中文名
    'default',
]


def load(p):
    try:
        return json.load(io.open(p, encoding='utf-8'))
    except Exception as e:
        print(f'  [!] {os.path.basename(p)} 读不出：{e}')
        return {}


def build_face_names():
    expr = load(os.path.join(ROOT, 'inputs', 'gamecfg',
                             'ship_skin_expression.json'))
    voice = load(os.path.join(ROOT, 'inputs', 'gamecfg',
                              'character_voice.json'))

    # key → 中文名
    kv = {}
    for k, v in voice.items():
        if isinstance(v, dict) and v.get('voice_name'):
            kv[k] = str(v['voice_name']).strip()

    # painting → {编号: 中文名}
    out = {}
    # ⚠️ 大小写：`ship_skin_expression.json` 里既有 `I13` 也有 `i13` 风格，
    #    而 skin key 一律小写 ⇒ 必须同时建小写索引，否则实测漏 9.6%（204/2117）。
    out_lo = {}
    for painting, m in expr.items():
        if not isinstance(m, dict):
            continue
        by_num = {}     # 编号 → [(优先级, key, 中文名)]
        for key, num in m.items():
            if key == 'painting':
                continue
            num = str(num or '').strip()
            if not num:
                continue
            cn = kv.get(key)
            if not cn:
                continue
            try:
                pri = PRIORITY.index(key)
            except ValueError:
                pri = len(PRIORITY)
            by_num.setdefault(num, []).append((pri, key, cn))
        names = {}
        for num, lst in by_num.items():
            lst.sort()
            names[num] = lst[0][2]
        if names:
            out[str(painting)] = names
            out_lo.setdefault(str(painting).lower(), names)
    # 小写键里，精确键优先（同名不同大小写时保留精确那份）
    for lk, v in out_lo.items():
        out.setdefault(lk, v)
    return out, kv


faces_names, kv = build_face_names()
print(f'voice_name 映射: {len(kv)} 条')
print(f'painting → faceNames: {len(faces_names)} 条')
print()

for probe in ('ougen_8', 'feiteliekaer_3', 'yixian_2', 'aersasi_3'):
    v = faces_names.get(probe)
    print(f'{probe}:')
    if not v:
        print('  无')
        continue
    for num in sorted(v, key=lambda x: (int(x) if x.isdigit() else 999, x)):
        print(f'  编号 {num:>3s} → {v[num]}')

out_p = os.path.join(ROOT, 'Output', 'gallery_v2', 'face_names.json')
io.open(out_p, 'w', encoding='utf-8', newline='\n').write(
    json.dumps(faces_names, ensure_ascii=False, indent=1))
print()
print(f'[WRITE] {out_p}（{os.path.getsize(out_p) // 1024} KB）')

# 覆盖率：多少有表情的皮肤能拿到名字
idx = load(os.path.join(ROOT, 'Output', 'gallery_v2', 'index.json'))
tot = got = 0
miss = []
for s in idx.get('ships') or []:
    for sk in (s.get('skins') or []):
        fs = sk.get('faces') or []
        if not fs:
            continue
        tot += 1
        k = str(sk.get('key') or '')
        base = re.sub(r'_n$', '', k)
        if base in faces_names or k in faces_names or base.lower() in faces_names:
            got += 1
        else:
            miss.append(k)
print(f'有表情的皮肤 {tot}，能拿到中文名 {got}（{got / max(1, tot) * 100:.1f}%）')
if miss:
    print(f'  拿不到的前 10: {miss[:10]}')