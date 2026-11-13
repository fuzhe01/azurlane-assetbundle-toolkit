"""生成 Live2dChar 全部方法的地址表（REA 取回的数据落盘）。

数据来源：REA `inspect_analysis_view` 的 `method_addresses` 视图，
metadata v31，Live2dChar 方法索引 13926..13965。
"""
import io
import json
import os

OUT = r'D:\azurlane-assetbundle-toolkit\.diag\il2cpp_dec\live2dchar_addrs.json'

NAMES = [
    (13926, 'get_Sources'), (13927, 'set_Sources'),
    (13928, 'get_Destinations'), (13929, 'set_Destinations'),
    (13930, 'Awake'), (13931, 'Start'), (13932, 'SetReactMotions'),
    (13933, 'OnFinishAnim'), (13934, 'OnAnimEvent'), (13935, 'SetAction'),
    (13936, 'LoadPics'), (13937, 'ClearPics'), (13938, 'OnTransformParentChanged'),
    (13939, 'AutoSetCamera'), (13940, 'SetCenterPart'), (13941, 'SetTouchParts'),
    (13942, 'SetDragParts'), (13943, 'GetTouchPart'), (13944, 'GetDragPart'),
    (13945, 'SetParaRange'), (13946, 'Update'), (13947, 'SetMouseInputActions'),
    (13948, 'GetCubismParameter'), (13949, 'GetDrawablePart'),
    (13950, 'SetParameterValue'), (13951, 'LateUpdate'), (13952, 'FixedReactRange'),
    (13953, 'IgonreReactPos'), (13954, 'AddParameterValue'), (13955, 'AddParameterValue'),
    (13956, 'removeParameterValue'), (13957, 'ChangeParameterData'),
    (13958, 'OnDestroy'), (13959, '.ctor'), (13960, '.cctor'),
]

# REA method_addresses 返回的 address（index → va）
ADDR = {
    13926: 0x3b82bd6, 13927: 0x3b82bdb, 13928: 0x3b82be8, 13929: 0x3b82bed,
    13930: 0x3b82bfa, 13931: 0x3b82eca, 13932: 0x3b82f01, 13933: 0x3b82fde,
    13934: 0x3b82ff9, 13935: 0x3b83014, 13936: 0x3b830b4, 13937: 0x3b830b5,
    13938: 0x3b830b6, 13939: 0x3b82e3f, 13940: 0x3b830bb, 13941: 0x3b8326a,
    13942: 0x3b8327d, 13943: 0x3b83290, 13944: 0x3b83482, 13945: 0x3b83658,
    13946: 0x3b836ad, 13947: 0x3b8392d, 13948: 0x3b8396a, 13949: 0x3b83a08,
    13950: 0x3b83a6d, 13951: 0x3b83a81, 13952: 0x3b83d97, 13953: 0x3b83ef1,
    13954: 0x3b83ef9, 13955: 0x3b83f87, 13956: 0x3b840d8, 13957: 0x3b84192,
    13958: 0x3b84227, 13959: 0x3b8429e, 13960: 0x3b8440a,
    # 额外的几个（REA 返回了但上面 NAMES 没有的，作为边界用）
    13961: 0x3b84440, 13962: 0x3b84446, 13963: 0x3b8444c, 13964: 0x3b84450,
    13965: 0x3b840ae,
}


def main():
    # 按地址排序，end = 下一个方法的 start
    items = sorted(ADDR.items(), key=lambda kv: kv[1])
    nm = dict(NAMES)
    out = {}
    for i, (idx, va) in enumerate(items):
        end = items[i + 1][1] if i + 1 < len(items) else va + 0x400
        out[str(idx)] = {
            'name': nm.get(idx, '?'),
            'address': va,
            'end': end,
            'size': end - va,
        }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(out, io.open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('写入 %s（%d 个方法）' % (OUT, len(out)))
    for k in sorted(out, key=lambda x: out[x]['address']):
        v = out[k]
        print('  %-6s 0x%-9x %5d B  %s'
              % (k, v['address'], v['size'], v['name']))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
