"""A-2/A-3：判定分屏参数（Param75/ParamBox/FG/GL）到底谁驱动 —— 给出确定结论。

## 已确证
① `Param75` / `ParamBox` / `ParamBox2` 在整个 116 MB `libil2cpp.so` 里**不存在**
   （`raw.find` 字节级搜索，不是猜）
② `Live2dChar` 全部 40 个方法都**不引用**这些名字
③ `FG` / `GL` 出现在 `0xdd700` / `0x131a2`，需确认是否参数名

## 本脚本补最后两刀
Ⓐ metadata **字符串池**（2.37 MB，全部类型/方法/字段/参数名字符串）里搜这些名字
   —— 若字符串池里也没有 ⇒ 整个游戏程序集都不认识这些名字
Ⓑ **moc3** 里的参数名与 `ship_l2d.json` 的 `parameter` 字段对照
   —— 确认这些参数是否真的"只有 moc3 知道"
"""
import io
import json
import os
import struct
import sys

ROOT = r'D:\azurlane-assetbundle-toolkit'
META = os.path.join(ROOT, 'files', 'il2cpp', 'Metadata', 'global-metadata.dat')
SO = os.path.join(ROOT, 'files', 'il2cpp', 'libil2cpp.so')

KEYS = ['Param75', 'ParamBox', 'ParamBox2', 'FG', 'GL', 'l2d_hx',
        'touch_drag75', 'Param26']


def read_header(m):
    m.seek(8)
    names = ('stringLiteral', 'stringLiteralData', 'string', 'events',
             'properties', 'methods', 'parameterDefaultValues',
             'fieldDefaultValues', 'fieldAndParameterDefaultValueData',
             'fieldMarshaledSizes', 'parameters', 'fields', 'genericParameters',
             'genericParameterConstraints', 'genericContainers', 'nestedTypes',
             'interfaces', 'vtableMethods', 'interfaceOffsets', 'typeDefinitions',
             'images', 'assemblies', 'fieldRefs', 'referencedAssemblies',
             'attributeData', 'attributeDataRange', 'unresolvedVirtualCall',
             'unresolvedVirtualCallParameterTypes',
             'unresolvedVirtualCallParameterRanges',
             'windowsRuntimeTypeNames', 'windowsRuntimeStrings',
             'exportedTypeDefinitions')
    h = {}
    for n in names:
        off, size = struct.unpack('<ii', m.read(8))
        h[n] = (off, size)
    return h


def main():
    m = io.open(META, 'rb')
    h = read_header(m)

    print('=== Ⓐ metadata 字符串池（%.2f MB）里搜分屏参数名 ==='
          % (h['string'][1] / 1048576.0))
    m.seek(h['string'][0])
    pool = m.read(h['string'][1])
    for k in KEYS:
        kb = k.encode()
        idx = pool.find(kb)
        if idx < 0:
            print('  %-14s ❌ 字符串池里不存在' % k)
        else:
            # 确认是完整字符串（前后是 \0）
            a = pool.rfind(b'\0', 0, idx)
            e = pool.find(b'\0', idx)
            full = pool[a + 1:e].decode('utf-8', 'replace')
            print('  %-14s ✅ 出现过；完整串 = "%s"' % (k, full))

    print()
    print('=== Ⓑ binary 字节级搜索（116 MB 全文）===')
    raw = io.open(SO, 'rb').read()
    for k in KEYS:
        idx = raw.find(k.encode())
        print('  %-14s %s' % (k, ('offset 0x%x' % idx) if idx >= 0 else '❌ 不存在'))

    print()
    print('=== Ⓒ moc3 参数名 vs ship_l2d 的 parameter 字段 ===')
    moc = json.load(io.open(os.path.join(ROOT, 'Output', 'gallery_v2',
                                        'moc3_params.json'), encoding='utf-8'))
    ps = set(moc.get('feiteliekaer_4') or [])
    cfg = json.load(io.open(os.path.join(ROOT, 'Output', 'gallery_v2',
                                        'ship_l2d_map.json'), encoding='utf-8'))
    rows = cfg.get('feiteliekaer_4') or []
    used = set(r.get('param') for r in rows if r.get('param'))

    print('  moc3 参数 %d 个 ｜ ship_l2d 用到的 %d 个' % (len(ps), len(used)))
    missing = sorted(used - ps)
    unused = sorted(ps - used)
    print('  ship_l2d 引用但 moc3 里没有的：%s' % (missing or '（无）'))
    print()
    print('  ★ moc3 有、但 ship_l2d 完全没用到的参数（%d 个，这些是"只有 moc3 知道"的）：'
          % len(unused))
    for k in unused[:40]:
        print('     %s' % k)
    if len(unused) > 40:
        print('     ...（共 %d 个）' % len(unused))

    print()
    print('=== 结论 ===')
    return 0


if __name__ == '__main__':
    sys.exit(main())
