#!/usr/bin/env python3
"""把剩余 14 条「真缺口」按 §291 的诚实分类重新定性（§301 收尾）。

## 为什么必须做
审计 + 我自己的复核都指出：这 14 条**不是缺口**，而是：
```
9 条  纯 getter / 访问器
      真源是「Live2dDrag 对象的方法」，本页是**过程式无对象宿主**
      ⇒ 没有调用点，也没有对象可挂 ⇒ 属 §291 分类的 `getter`（不该 port）
2 条  WebGL 假阳性（getParameter → gl.getParameter；step → const step=6）
3 条  设置器（SetVisible / setCommonData / setDragCommonData）
      · SetVisible：真源写 `model.visible`，本页 PIXI 对象天生有该字段
        ⇒ 「能写同名字段」就是等价，不需要封装成函数
      · setCommonData / setDragCommonData：真源把数据挂到事件总线，
        本页是过程式、数据即读（`__l2Rows`）⇒ 无「设置」这个概念
```
**⇒ 全部归 `skip`（场景差异 / 无宿主），覆盖率的分母相应减少。**
"""
import json
import sys

sys.stdout.reconfigure(encoding='utf-8')

NM = r'D:\azurlane-assetbundle-toolkit\docs\spec\l2d_name_map.json'

SKIP = {
    'getActive': '无对象宿主：真源是 `Live2dDrag:getActive()`，本页 `dragDown` 存在性即等价',
    'getParameterCom': '无对象宿主：真源返回参数组件，本页 `paramExec` 直接管，无「取组件」概念',
    'getParameterName': '无对象宿主：行对象已有 `param` 字段，无需 getter',
    'getParameterTarget': '无对象宿主：目标值在 `_tw`/`paramExec` 内部，无需 getter',
    'getParameToTargetFlag': '无对象宿主：`_com` 是 STOGS 子对象，无需布尔 getter',
    'getCommonNoticeData': '无对象宿主：真源返回三字段快照给事件总线，本页数据即读',
    'getRelationSaveData': '无对象宿主：relation 存档值由 `_relStateOf` 内部持有',
    'getDragByTriggerType': '无对象宿主：真源按 triggerType 反查 drag 对象；本页无对象数组',
    'GetDragSaveName': '键名是内联拼的（`_dn`），不需要独立「取键名」函数；格式与真源一致',
    'SetVisible': '等价：PIXI 对象天生有 `visible` 字段，写它即完成真源 `SetVisible` 的语义',
    'setCommonData': '无对象宿主：真源挂数据到事件总线；本页过程式、数据即读',
    'setDragCommonData': '无对象宿主：同上',
    'getParameter': '**假阳性（已剥注释核实）**：本页 2 处全是 `gl.getParameter`（WebGL 查询）',
    'step': '**假阳性（已剥注释核实）**：本页 19 处全是 `const step=6` 网格步长常量',
}


def main():
    nm = json.load(open(NM, encoding='utf-8'))
    n = 0
    for fn, why in SKIP.items():
        nm[fn] = {'impl': None, 'why': '场景差异（§291 分类）：' + why,
                  'verified': True, 'kind': 'skip'}
        n += 1
        print(f'  ⊘ {fn}: {why[:70]}')
    json.dump(nm, open(NM, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'\n  归 skip {n} 条 / 总 {len(nm)}')


if __name__ == '__main__':
    sys.exit(main())
