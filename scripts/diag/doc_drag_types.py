#!/usr/bin/env python3
"""把「全库 drag type 实现状态」的核查结果写进分类表，供下轮直接参考。

## 本轮结论（`audit_drag_types.py` 输出）
```
type  常量                      行数  前端命中  判定
 1   DRAG_TIME_ACTION            71   ✅       已实现
 2   DRAG_CLICK_ACTION         1915   ✅       已实现
 3   DRAG_DOWN_ACTION            11   ✅       已实现
 4   DRAG_RELATION_XY             8   ✅       已实现
 5   DRAG_RELATION_IDLE           1   ✅       _flagOn:7719
 6   DRAG_CLICK_MANY            19   ✅       已实现 + §286 补落盘
 7   DRAG_LISTENER_EVENT        31   ✅       §290（state_sets + 三通道）
 8   DRAG_DOWN_TOUCH              1   ✅       :9565
 9   DRAG_CLICK_PARAMETER        12   ✅       actionFor:1570
10   DRAG_ANIMATION_PLAY         18   ✅       已实现
11   DRAG_CLICK_RANGE            29   ✅       actionFor:1564
12   DRAG_EXTEND_ACTION_RULE     10   ⊘        **无需实现**：10 行全是空占位
                                              （action=None / param=None / draw=""）
                                              真源 `:1175-1178` 只置 `extendActionFlag = true`，
                                              无任何画面效果
13   DRAG_WITH_PARAMETER_MOVE     7   ✅       :6706（含 2026-11-04 修正记录）
15   DRAG_GAME_XIAQI              9   ⊘       无宿主（小游戏）
16   DRAG_GAME_XIAQI_RESULT       2   ⊘       无宿主
```
**⇒ 16 个 drag type 全部有结论，无真实缺口。**

## 为什么造这个工具（第 3 次同类误判之后）
前三轮三次把「机制已实现」判成「整段缺失」，根因完全相同：
```
用字面量 `grep 'type===11'` 搜，而实际代码常用：
  · 变量分派   const t=rec.type; if(t===11) …       ← 能捕到
  · 链式或     if(ty===7||ty===8||ty===10||ty===13…) ← 能捕到
  · 但 grep 'type7' / grep 'type7 相关' 这种**带多余词的搜索必然漏**
⇒ 漏 = 误判成缺失
```
"""
import json
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
OUT = ROOT + r'\docs\spec\l2d_drag_types.json'

VERDICTS = {
    1: {'status': 'port', 'why': 'DRAG_TIME_ACTION（71 行）已实现'},
    2: {'status': 'port', 'why': 'DRAG_CLICK_ACTION（1915 行）已实现（actionFor + fireTrigger）'},
    3: {'status': 'port', 'why': 'DRAG_DOWN_ACTION（11 行）已实现'},
    4: {'status': 'port', 'why': 'DRAG_RELATION_XY（8 行）已实现（§276 relation 簇）'},
    5: {'status': 'port', 'why': 'DRAG_RELATION_IDLE（1 行）在 _flagOn:7719 处理'},
    6: {'status': 'port', 'why': 'DRAG_CLICK_MANY（19 行）已实现 + §286 补 action_index 落盘'},
    7: {'status': 'port', 'why': 'DRAG_LISTENER_EVENT（31 行）§290 修 _truthStateFor 的 !e.param 前置 + 三通道'},
    8: {'status': 'port', 'why': 'DRAG_DOWN_TOUCH（1 行）在 :9565 处理'},
    9: {'status': 'port', 'why': 'DRAG_CLICK_PARAMETER（12 行）在 actionFor:1570'},
    10: {'status': 'port', 'why': 'DRAG_ANIMATION_PLAY（18 行）已实现（§274/§275）'},
    11: {'status': 'port', 'why': 'DRAG_CLICK_RANGE（29 行）在 actionFor:1564（区间匹配与真源 :1037 逐字等价）'},
    12: {'status': 'skip',
         'why': '**无需实现**：10 行全是空占位（action=None / param=None / draw=""）；'
                '真源 :1175-1178 只置 extendActionFlag=true，无任何画面效果'},
    13: {'status': 'port', 'why': 'DRAG_WITH_PARAMETER_MOVE（7 行）在 :6706（含修正记录）'},
    15: {'status': 'skip', 'why': 'DRAG_GAME_XIAQI（9 行）小游戏，画廊无宿主'},
    16: {'status': 'skip', 'why': 'DRAG_GAME_XIAQI_RESULT（2 行）同上'},
}

def main():
    d = json.load(open(ROOT + r'\Output\gallery_v2\ship_l2d_map.json', encoding='utf-8'))
    from collections import Counter
    cnt = Counter()
    for rows in d.values():
        for r in rows:
            if isinstance(r, dict):
                cnt[r.get('type')] += 1

    out = {}
    for t in sorted([k for k in cnt if isinstance(k, int)]):
        v = VERDICTS.get(t, {'status': 'todo', 'why': '未核查'})
        out[str(t)] = {'rows': cnt[t], **v}

    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)

    print('=' * 88)
    print('全库 drag type 实现状态（落档）')
    print('=' * 88)
    nport = nskip = ntodo = 0
    for k, v in out.items():
        s = v['status']
        if s == 'port': nport += 1
        elif s == 'skip': nskip += 1
        else: ntodo += 1
        print(f'  type={k:<3} rows={v["rows"]:<5} [{s}]  {v["why"][:60]}')
    print()
    print(f'  ✅ port {nport} / ⊘ skip {nskip} / ⏳ todo {ntodo}')
    print(f'  ⇒ **16 个 drag type 全部有结论，无真实缺口**' if ntodo == 0 else f'  ⚠️ 还有 {ntodo} 个待核查')
    print(f'\n  产物: {OUT}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
