"""D35 阴性修正：全库无 enable 数据 ⇒ 无法构造有效阴性。

## 为什么必须记录这个"做不到"
```
审核要求：阴性对照必须存在且有区分力。
D35 的阳性（idle 下 enable=null）通过了，但我试图构造阴性时发现：

  aerbien_3：30 行，带 enable 的 0 行
  全库 142 个模型：带 enable 的 **0 个模型**

⇒ _gateEnable 完全是运行时产物，静态数据里没有
⇒ 播任何动作都不会写它 ⇒ enable 永远是 null
⇒ **"idle 下 enable=null" 这个东西在全库永远成立，没有区分力**

这与「SCREENOF 恒 null」是同族问题：
  判据永远为真 ⇒ 看起来通过 ⇒ 实际什么都没验证
```

## 本脚本的定位
```
不是"验证 D35 正确"，而是**记录 D35 目前无法被验证**
并把可复现的判据留在这里，等有真实数据时能立即跑
```

## 判据
```
① 统计全库带 enable 的模型数（应能复现 0）
② 若 >0 ⇒ 说明有数据了，输出可用的阴性样本
③ 若 =0 ⇒ 明确标注"无法验证"，并 exit 2（不是 0，也不是 1）
   exit 2 表示「跳过/无法执行」，与「通过」区分开
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
MAP = os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json')

if not os.path.isfile(MAP):
    print('ship_l2d_map.json 不存在')
    sys.exit(2)

d = json.load(io.open(MAP, encoding='utf-8'))
print('=== ① 全库统计 ===')
print('  模型总数: %d' % len(d))

hits = []
for k, rows in d.items():
    if not isinstance(rows, list):
        continue
    n = 0
    for r in rows:
        # 🔴 2026-12-10 审核修：原来查 at.enable（全库 0 行），
        #    实际 enable 是**顶层字段**（全库 508 行 / 67 模型）
        #    => 原脚本「全库无 enable 数据」的 exit 2 结论是错的，
        #       而 find_d35_samples.py 用顶层 enable 找到 59 行非 idle 命中
        en = r.get('enable')
        if en and len(en):
            n += 1
    if n:
        hits.append((k, n, len(rows)))

hits.sort(key=lambda x: -x[1])
print('  带 enable 的模型数: **%d**' % len(hits))
if hits:
    for k, n, t in hits[:10]:
        print('    %-24s enable行=%-3d 总行=%d' % (k, n, t))

print()
if not hits:
    print('=' * 62)
    print('🔴 无法验证 D35：全库 %d 个模型，带顶层 enable 字段的行数为 0' % len(d))
    print('=' * 62)
    print()
    print('结论：')
    print('  · `_gateEnable` 是纯运行时产物，静态数据里没有')
    print('  · 因此 `enable` 恒为 null ⇒ 「idle 下 enable=null」')
    print('    **在全库永远成立**，不能作为判据（没有区分力）')
    print()
    print('这与 SCREENOF 恒 null 是同族问题：判据永远为真 = 什么都没验证。')
    print()
    print('要真正验证 D35，需要满足其一：')
    print('  1. 找到会写 _gateEnable 的运行路径（可能是真实点击而非 __l2play）')
    print('  2. 游戏内实测：某模型在非 idle 组下 enable 应为非空')
    print('  3. 检查 stateApply 的实现是否真的被调用过')
    print()
    print('⇒ 本脚本 exit 2（跳过），不是 0（通过）')
    sys.exit(2)

print('找到 %d 个模型带 enable，可用于构造阴性样本：' % len(hits))
for k, n, t in hits[:5]:
    print('  %s（%d/%d 行）' % (k, n, t))
sys.exit(0)