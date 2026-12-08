"""第5条 - 19：这 5 个「电视画面」drawable 在数据层有对应关系吗？

## 为什么查这个
如果它们在任何参数/曲线/动作下都是 0，有两种可能：
  A. 死资源（美术预留但当前模型不用）—— 用户看不到是正常的
  B. 应该由某个我们没找到的机制点亮 —— 是画廊的缺陷

## 判据
1. 读 moc3 里这 5 个的 **parentPartIndex**（属于哪个 Part）
2. 读它们在 moc3 里的 **opacity 绑定**（有没有 Parameter 绑到它们的 opacity）
3. 读 `param_drawables.json`（参数→drawable 映射表）看有没有参数指向它们
4. 读 `moc3_drawables.json` 看它们在 moc3 原始定义里的 opacity 基准值

## 关键：Cubism 的 drawable 可见性由两部分决定
  · ArtMesh 的 **Opacity 绑定**（keyform → 某个参数的值）
  · **Part 的可见性**（父 Part 的 opacity）
若 5 个的 parent Part 的 opacity 恒 0 ⇒ 它们永远不可见（死资源）
若 parent Part 的 opacity 被某参数驱动 ⇒ 该参数才是真正的「画面开关」
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
GV = os.path.join(ROOT, 'Output', 'gallery_v2')
TARGETS = [1626, 1627, 1628, 1629, 1630]


def load(p):
    try:
        return json.load(io.open(p, encoding='utf-8'))
    except Exception:
        return None


print('=== 1. moc3_drawables.json（moc3 原始 drawable 定义）===')
md = load(os.path.join(GV, 'moc3_drawables.json')) or {}
key = 'feiteliekaer_4'
mk = md.get(key)
if mk:
    print(f'  {key}: 类型 {type(mk).__name__}, 条数 {len(mk) if hasattr(mk, "__len__") else "?"}')
    if isinstance(mk, list):
        for i, d in enumerate(mk):
            if i in TARGETS:
                print(f'    [{i}] {json.dumps(d, ensure_ascii=False)[:200]}')
    elif isinstance(mk, dict):
        for t in TARGETS:
            if str(t) in mk:
                print(f'    [{t}] {json.dumps(mk[str(t)], ensure_ascii=False)[:200]}')
else:
    print('  无该模型')

print()
print('=== 2. param_drawables.json（参数 → drawable 映射）===')
pd_ = load(os.path.join(GV, 'param_drawables.json')) or {}
pk = pd_.get(key)
if pk:
    print(f'  {key}: 类型 {type(pk).__name__}, 条数 {len(pk) if hasattr(pk, "__len__") else "?"}')
    # 找哪些参数指向 TARGETS
    hits = []
    if isinstance(pk, dict):
        for pname, dl in pk.items():
            if not isinstance(dl, (list, dict)):
                continue
            items = dl if isinstance(dl, list) else list(dl.keys())
            for t in TARGETS:
                if t in items or str(t) in [str(x) for x in items]:
                    hits.append((pname, t))
    print(f'  指向 TARGETS 的参数: {len(hits)}')
    for h in hits[:20]:
        print(f'    {h}')
else:
    print('  无该模型')

print()
print('=== 3. 全库搜这 5 个 drawable 名字出现的所有地方 ===')
names = ['idle8_000', 'idle6_000', 'idle5_000', 'idle3_000', 'idle2_000']
import glob
for f in sorted(glob.glob(os.path.join(GV, '*.json'))):
    try:
        txt = io.open(f, encoding='utf-8', errors='replace').read()
    except Exception:
        continue
    n = sum(txt.count(nm) for nm in names)
    if n:
        base = os.path.basename(f)
        print(f'  {base:34s} 出现 {n} 次')
