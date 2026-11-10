"""S1018：排除名单要加 **motion 曲线驱动**的参数（审核 P0-B 的处方）。

## 为什么必须加
```
新版判据（逐参数 min）在 40 模型上：PASS 24 / FAIL 16（旧版是 37/3）
FAIL 的参数名：gaoguangdonghua（高光动画）、FFingerLLight、LegLWater1Move…
审核第十三轮已逐帧对齐证明：这些参数**完全由 idle.motion3.json 的曲线段驱动**
  bola_2 LegLWater1Move  Step t2.250→2.267 v1→0（17ms 硬切）⇒ frame77 delta=1/amp=1
  bola_2 AhogeLight      Bez  t1.300→1.383 v1→0（83ms，每帧≈0.20）⇒ frame20/21/22 吻合
  aogusite_4 Param35/36  周期 333ms = Bez 0→1(316ms) + Step 1→0(17ms)
⇒ 「motion 曲线写成这样」是**设计**，不是产品 bug
⇒ D3c 应只判「motion 曲线**未覆盖**的参数」（那才是没人写的、可能被意外重置的）
```

## 做法
```
从 Output/Live2D/<model>/motion/*.motion3.json 的 Curves[].Target 取参数名
并入排除名单（与 physics3 名单同结构：by_model[name] = [param,...]）
⚠️ 字段是 `Curves[i].Target`（字符串），不是 .Id
```
"""
import io
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                '..', '..', 'scripts')))
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
L2D = os.path.join(ROOT, 'Output', 'Live2D')
OUT = os.path.join(ROOT, 'Output', 'gallery_v2', 'physics_params.json')

data = json.load(open(OUT, encoding='utf-8'))
by_model = data.get('by_model') or {}

added = 0
n_motion = 0
for m in sorted(os.listdir(L2D)):
    d = os.path.join(L2D, m)
    md = os.path.join(d, 'motion')
    if not os.path.isdir(md):
        continue
    ps = set(by_model.get(m) or [])
    before = len(ps)
    for f in os.listdir(md):
        if not f.endswith('.motion3.json'):
            continue
        n_motion += 1
        try:
            mo = json.load(open(os.path.join(md, f), encoding='utf-8'))
        except Exception:  # noqa: BLE001
            continue
        for c in ((mo.get('Curves') or [])):
            # ⚠️ 字段是 `Id`，**不是 `Target`**
            #    Target 恒为字符串 "Parameter"（Cubism 类型标签）
            #    —— 与 physics3 的 `Source.Target` 是**同一个坑**（本轮第二次踩）
            #    实测 bola_2/motion/idle.motion3.json：
            #      {"Target":"Parameter","Id":"ParamAngleZ","Segments":[...]}
            t = c.get('Id') or c.get('Target')
            if isinstance(t, str) and t and t != 'Parameter':
                ps.add(t)
    if len(ps) != before:
        by_model[m] = sorted(ps)
        added += len(ps) - before

data['by_model'] = by_model
data['motion_files'] = n_motion
data['note'] = (data.get('note') or '') + \
    ' | 2026-11-11 追加：motion 曲线驱动的参数（Curves[].Target）——' \
    '「曲线写成阶跃」是设计，D3c 只判 motion 未覆盖的参数'
json.dump(data, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

allp = set()
for v in by_model.values():
    allp |= set(v)
print('motion 文件 %d 个；新增排除参数 %d 个；并集 %d' % (n_motion, added, len(allp)))
for m in ('bola_2', 'bisimai_2', 'aogusite_4'):
    v = by_model.get(m) or []
    print('  %-14s %d 个；含 %s'
          % (m, len(v), [x for x in ('gaoguangdonghua', 'FFingerLLight',
                                     'LegLWater1Move', 'AhogeLight', 'Param35')
                         if x in v]))
print('落盘:', OUT)