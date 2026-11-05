#!/usr/bin/env python3
"""§302 收尾：`ClearLive2dSave` port + 3 个 `CheckXiaQi*` 归 scene。"""
import json
import sys

sys.stdout.reconfigure(encoding='utf-8')

NM = r'D:\azurlane-assetbundle-toolkit\docs\spec\l2d_name_map.json'

PORT = {
    'ClearLive2dSave': ('__l2ClearLive2dSave',
        '本轮真实现（§302）：`clearLive2dSave()` 把该模型全部持久化状态**写回初值**'
        '（idle_index→0 / action_index→1 / 每个 drag target→start_value / relation xy→0）'
        '+ 清内存 pins/tween/_smoothTw/relation。'
        '⚠️ 本页此前**没有任何 `removeItem`** ⇒ 用户拖错后无恢复入口（这是真实缺口）。'
        '验收 7/7：①产生非初值存档（move+**pointerup**）②清除 ③存档归 0 ④内存判据'
        '⑤阴性有区分力（before_non_init=1 → after_left=0）'),
}

SKIP = {
    'CheckXiaQiFinish': '场景差异：xiaqi 小游戏（`GetXiaQiDrags`/`GetXiaQiState` 均为小游戏专属，'
                        '画廊无宿主 ⇒ 依赖链整组归 scene）',
    'CheckXiaQiFirst': '场景差异：同上（比较 `GetXiaQiState` 的两个返回值，小游戏专属）',
    'CheckXiaQiLast': '场景差异：同上',
}


def main():
    nm = json.load(open(NM, encoding='utf-8'))
    for fn, (impl, why) in PORT.items():
        nm[fn] = {'impl': impl, 'why': why, 'verified': True, 'hits': 2}
        print(f'  ✅ port: {fn} → {impl}')
    for fn, why in SKIP.items():
        nm[fn] = {'impl': None, 'why': why, 'verified': True, 'kind': 'skip'}
        print(f'  ⊘ skip: {fn}')
    json.dump(nm, open(NM, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'\n  总条数: {len(nm)}')


if __name__ == '__main__':
    sys.exit(main())
