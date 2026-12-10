"""批17 剩余 12 项：盘点各自的页面出口与数据支撑。

## 为什么先盘点（WR-197 的教训）
```
上一轮我在 D35 上踩了 5 个坑，全部是「猜字段位置/猜变量名」：
  at.enable（错，是顶层 enable）
  KEY2ROWS_CACHE（错，是闭包）
  type=2 listener change（错语义）
  ⇒ 差点得出「全库没有 enable，无法验证」的错误结论

⇒ 动手前必须先确认：
   ① 这项的运行时状态存在哪个出口？（typeof 验证）
   ② 数据支撑在哪？（静态数据里有没有）
   ③ 能否构造阴性？（有没有"另一种情况"）
```

## 输出
每项一行：{项, 出口, 出口类型, 数据行数, 有无阴性}
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'

# 12 项：编号 / 名称 / 可能的出口 / 静态数据判据
ITEMS = [
    ('D19', 'type3 按住',
     ['__l2T3Hold', '__l2Type3'],
     lambda at: at.get('type') == 3),
    ('D20', 'type8 充能',
     ['__l2DownTouch', '__l2Active'],
     lambda at: at.get('type') == 8),
    ('D21', 'const_fit',
     ['__l2ConstFit'],
     lambda r: bool((r.get('at') or {}).get('const_fit') or r.get('const_fit'))),
    ('D24', 'type13',
     ['__l2Type13'],
     lambda at: at.get('type') == 13),
    ('D25', 'type14',
     ['__l2Type14'],
     lambda at: at.get('type') == 14),
    ('D26', '下棋',
     ['__l2XiaqiBoard', '__l2Xiaqi'],
     lambda at: at.get('type') in (15, 16)),
    ('D27', '边沿检测',
     ['__l2ListenerDbg'],
     lambda r: bool(r.get('listener_data') or (r.get('at') or {}).get('listener_data'))),
    ('D30', 'listener 链',
     ['__l2StateSets', '__l2ListenerDbg'],
     lambda r: bool(r.get('listener_data') or (r.get('at') or {}).get('listener_data'))),
    ('D31', '11 步（moveCheckStep）',
     ['__l2MoveCheckStep'],
     lambda at: at.get('type') == 13),
    ('D32', '顺序轮转',
     ['__l2ActionIdx', '__l2ActionListIndex'],
     lambda r: bool(r.get('action_list'))),
    ('D33', 'stopDrag',
     ['__l2StopDrag', '__l2DragState'],
     lambda at: at.get('type') in (3, 4, 5, 14)),
    ('L1', '构图',
     ['L2DGameConst.computeFraming'],
     None),   # 常量级，不看数据
]

# 静态数据统计
MAP = os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json')
d = json.load(io.open(MAP, encoding='utf-8'))

print('=' * 76)
print('批17 剩余 12 项：出口与数据盘点')
print('=' * 76)
print()

rows_all = []
for k, v in d.items():
    if isinstance(v, list):
        rows_all.extend(v)

for code, name, exits, pred in ITEMS:
    if pred is None:
        print('[%s] %s' % (code, name))
        print('     出口候选: %s' % ', '.join(exits))
        print('     数据: 常量级（不看行数据），已有 55 项自测')
        print('     → 可直接做：验证 computeFraming 的输入输出')
        print()
        continue

    n = 0
    models = set()
    for k, v in d.items():
        if not isinstance(v, list):
            continue
        for r in v:
            at = r.get('at') or {}
            try:
                if pred(at) if code not in ('D21', 'D27', 'D30', 'D32') else pred(r):
                    n += 1
                    models.add(k)
            except Exception:
                pass
    print('[%s] %s' % (code, name))
    print('     出口候选: %s' % ', '.join(exits))
    print('     数据: %d 行 / %d 模型' % (n, len(models)))
    if n == 0:
        print('     ⚠️ 静态数据为 0 ⇒ 无法构造样本，先查出口是否有运行时值')
    else:
        sample = sorted(models)[:3]
        print('     样本模型: %s' % ', '.join(sample))
    print()