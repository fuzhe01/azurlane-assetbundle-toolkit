"""D35 有效阴性：找"非 idle 组 + 有 enable"的动作，验证 enable 真的会变成 Set。

## 我之前的三个错误（都记在这里）
```
① 查 at.enable（错）—— 实际是**顶层 enable**
   全库：at.enable 0 行，顶层 enable 508 行 / 67 模型
② 查 KEY2ROWS_CACHE（错）—— 它是闭包变量，typeof undefined
   真出口是 window.__l2RowsOf(skinKey)
③ 查 type=2 listener change（错）—— 那是"写参数"，
   不是 enable 白名单
```

## 真源与数据
```
live2ddrag.lua stateApply：
  if idleSet.has(g) then _gateEnable = null      ← idle 组清空
  else _gateEnable = state_sets[g].enable        ← 非 idle 组装载

aerbien_3 的 enable 行全是 touch_idle1/3/5/7/9（44 项白名单）
  ⇒ 这些**都是 idle 组** ⇒ 播它们 enable 仍是 null（符合真源）
  ⇒ 要构造有效阴性，必须找**非 idle 组**且顶层有 enable 的动作
```

## 判据
```
① 全库找「action 不在 idleSet 里 且 顶层有 enable」的行
② 播它 ⇒ group 变化 且 enable 变成 Set 且 whitelist 变数字
③ 若找不到这样的行 ⇒ 明确报告"数据不支持验证"（exit 2）
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
MAP = os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json')

d = json.load(io.open(MAP, encoding='utf-8'))

IDLE_RE = r'^touch_idle\d*$|^idle\d*$|^main_\d+$|^home$|^complete$|^effect$'


def is_idle_group(name):
    import re
    return bool(re.match(IDLE_RE, str(name or '')))


print('=== ① 全库找「非 idle 组 + 顶层有 enable」的行 ===')
hits = []
for k, rows in d.items():
    if not isinstance(rows, list):
        continue
    for r in rows:
        en = r.get('enable')
        if not isinstance(en, list) or not en:
            continue
        act = r.get('action') or (r.get('at') or {}).get('action')
        if not act:
            continue
        if is_idle_group(act):
            continue
        hits.append((k, act, len(en), r.get('draw')))
print('  命中行数: %d' % len(hits))
for h in hits[:10]:
    print('    %-20s action=%-18s enableN=%-3d draw=%s' % h)

print()
print('=== ② 按模型聚合（哪个模型有最多的这类行）===')
by_model = {}
for k, a, n, dr in hits:
    by_model.setdefault(k, []).append((a, n, dr))
ranked = sorted(by_model.items(), key=lambda x: -len(x[1]))
for k, v in ranked[:6]:
    print('  %-22s %d 行  例: %s' % (k, len(v), v[0]))

print()
if not hits:
    print('=' * 62)
    print('🔴 数据不支持验证 D35')
    print('=' * 62)
    print('原因：全库没有「非 idle 组 + 顶层有 enable」的行')
    print('  ⇒ stateApply 的 else 分支（装载 enable）永远走不到')
    print('  ⇒ 「idle 下 enable=null」无法被对比验证')
    print('⇒ exit 2（跳过）')
    sys.exit(2)

best = ranked[0][0]
print('推荐验证模型: %s（%d 行可用）' % (best, len(ranked[0][1])))
print('推荐动作:    %s' % ranked[0][1][0][0])
print()
print('下一步：用 scripts/diag/verify_d35_live.py --model=%s --action=%s'
      % (best, ranked[0][1][0][0]))
sys.exit(0)