"""第5条 - 14：电视画面在模型里是什么？独立 drawable？还是参数控制？

## 思路
前面已证 p 不驱动任何电视**参数**。但画面切换也可能不是参数控制，而是：
  · 独立的 drawable（屏幕1/屏幕2/屏幕3），靠 opacity 或 attachment 切换
  · 或靠 motion 切换 attachment（Cubism 的 keyform/attachment 机制）

先从 `l2d_runtime_meta.json[KEY].parts`（224 个部件的官方中文名）找电视相关部件。
"""
import io
import json
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
d = json.load(io.open(ROOT + r'\Output\gallery_v2\l2d_runtime_meta.json',
                     encoding='utf-8'))
m = d.get('feiteliekaer_4') or {}
parts = m.get('parts') or {}
params = m.get('params') or {}

print(f'部件总数: {len(parts)}')
print()

KV = ('电视', '画面', '屏幕', '频道', '信号', '雪花', '遥控', '雪花屏',
      '显示器', 'TV', 'Screen', 'Channel')
# ⚠️ 2026-12-08 审核补：`显示器` 是漏检关键词。
# 补上后电视部件是 **4 个**（Part213/225 遥控器、Part41 雪花、Part33 显示器），
# 而 Part33「显示器」下面还有 5 个 `idleN_000` drawable —— 那才是「电视画面」的结构证据。
KW = KV
tv_parts = {k: v for k, v in parts.items() if any(w in str(v) for w in KW)}
print(f'=== 名字含电视类关键词的部件: {len(tv_parts)} ===')
for k, v in sorted(tv_parts.items()):
    print(f'  {k:16s} {v}')

print()
print('=== 全部部件名（前 80，看有没有"1/2/3"编号的屏幕）===')
for i, (k, v) in enumerate(sorted(parts.items())):
    if i >= 80:
        break
    print(f'  {k:16s} {v}')

print()
print('=== 参数名里含"画面"的（前面已知只有 touch_drag27=换台）===')
for k, v in sorted(params.items()):
    if any(w in str(v) for w in ('画面', '换台', '频道')):
        print(f'  {k:16s} {v}')
