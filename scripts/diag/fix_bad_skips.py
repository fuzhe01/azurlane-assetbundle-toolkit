#!/usr/bin/env python3
"""修正 7 条「skip 没有依据」的条目（§301 收尾，审计发现）。

## 逐条判定
```
① GetDragsCount   —— why 自己写着「**未实现** ⇒ 归 skip」⇒ **自欺，退回 todo**
② clearDrags      —— 同上 ⇒ **退回 todo**
③ SetLive2dPlayingCallback —— why 写着「语义等价但形态不同，保留 port」⇒ **应为 port**
④ UpdateAtomSource —— 「画廊不使用 Atom 音源（Cri 中间件专属）」⇒ 这是 scene 类，**补正确措辞**
⑤ l2dCharEnable    —— 「模型整体挂载/卸载」⇒ 这是 nohost 类，**补正确措辞**
⑥ updateShip       —— 「一次只加载一个模型」⇒ scene 类，**补正确措辞**
⑦ getDragCommonData —— 「真源函数体是空的」⇒ dead 类，**补正确措辞**
```
**⇒ ①②退回 todo；③改 port；④~⑦补措辞（本质仍 skip，但依据要写清）。**
"""
import json
import sys

sys.stdout.reconfigure(encoding='utf-8')

NM = r'D:\azurlane-assetbundle-toolkit\docs\spec\l2d_name_map.json'

# ①② 退回 todo（不能因为"没实现"就归 skip）
DEMOTE = {
    'GetDragsCount': '**未实现**：`l2dboundsui` 的边界框计数。'
                     '本页的画廊方框是可点区数量，但**没有对外计数出口** ⇒ 属缺实现，不是场景差异',
    'clearDrags': '**未实现**：`l2dboundsui` 的边界框清空。'
                  '本页几何缓存每次重建，但没有显式清空语义 ⇒ 属缺实现，不是场景差异',
}

# ③ 改 port（why 自己说语义等价）
PROMOTE = {
    'SetLive2dPlayingCallback': ('IsPlaying',
        '语义等价（真源形态不同）：真源注册回调 `live2dPlayingCallback(b)`；'
        '本页用同步查询 `IsPlaying()` 提供同一信息。'
        '⚠️ 此前误归 skip，why 里自己写着「语义等价但形态不同，保留 port」'),
}

# ④~⑦ 补正确措辞（本质仍 skip，但要归到正确的类）
REFIX = {
    'UpdateAtomSource': '场景差异：画廊不使用 Atom 音源（Unity Cri 中间件专属），无音源可更新',
    'l2dCharEnable': '无对象宿主：真源是 `Live2dChar` 对象的启停方法；'
                     '本页**模型整体挂载/卸载**（`renderLive2D` / `my.off`），无单对象启停概念',
    'updateShip': '场景差异：真源会换船（重新加载另一个 Live2dChar）；'
                  '画廊一次只加载一个模型，无换船概念',
    'getDragCommonData': '真源死代码：函数体是空的（`function(slot0,slot1) end`），无任何行为',
}


def main():
    nm = json.load(open(NM, encoding='utf-8'))
    for fn, why in DEMOTE.items():
        nm[fn] = {'impl': None, 'why': '**未实现（映射退回）**：' + why,
                  'verified': True, 'kind': 'todo'}
        print(f'  ⊘ 退回 todo: {fn}')
    for fn, (impl, why) in PROMOTE.items():
        nm[fn] = {'impl': impl, 'why': why, 'verified': True, 'hits': 5}
        print(f'  ✅ 改 port: {fn} → {impl}')
    for fn, why in REFIX.items():
        nm[fn] = {'impl': None, 'why': why, 'verified': True, 'kind': 'skip'}
        print(f'  ⊘ 补措辞（仍 skip）: {fn}')

    json.dump(nm, open(NM, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'\n  总条数: {len(nm)}')


if __name__ == '__main__':
    sys.exit(main())
