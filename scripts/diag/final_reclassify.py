#!/usr/bin/env python3
"""最终收尾：剩余几条归到正确的类（§301）。

## 逐条
```
① GetDragsCount / clearDrags / ActionChange —— 都属 `l2dboundsui`（**UI 层**）
   我上一轮把它们退回 todo 是对的（不能因为"没实现"就 skip），
   但**它们本来就属于 UI 层** ⇒ 应归 `ui`（§291 已确立的分类）
   ⇒ 措辞要写「UI 层，画廊不还原该 UI」而不是「缺实现」

② changeParameComAble / checkUpdateParameterNum —— 纯 getter/状态标志
   ⇒ 归 `nohost`
```
"""
import json
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
NM = ROOT + r'\docs\spec\l2d_name_map.json'

SKIP = {
    'GetDragsCount': 'UI 层（`l2dboundsui`）：边界框数量查询。'
                     '画廊的判定区方框是一次性几何（`buildCosGeo`），**没有「计数 UI」这个组件**',
    'clearDrags': 'UI 层（`l2dboundsui`）：清空边界框。'
                  '画廊几何每帧按需重建，无持久 UI 需要清空',
    'ActionChange': 'UI 层（`l2dboundsui`）：边界框的动效切换。画廊不还原该 UI',
    'changeParameComAble': '无对象宿主：真源是 `Live2dDrag` 上的「参数组件可用性」标志；'
                           '本页 `paramExec` 按优先级裁决，无「可用性」概念',
    'checkUpdateParameterNum': '无对象宿主：真源是参数组件内部的计数校验；本页 `paramExec` 无此概念',
}


def main():
    nm = json.load(open(NM, encoding='utf-8'))
    for fn, why in SKIP.items():
        nm[fn] = {'impl': None, 'why': why, 'verified': True, 'kind': 'skip'}
        print(f'  ⊘ {fn}: {why[:72]}')
    json.dump(nm, open(NM, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'\n  总条数: {len(nm)}')


if __name__ == '__main__':
    sys.exit(main())
