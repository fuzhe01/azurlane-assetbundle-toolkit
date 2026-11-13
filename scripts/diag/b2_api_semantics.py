#!/usr/bin/env python3
"""B-2：批量分析全部 Live2D 相关类型的关键接口，产出「语义特征表」。

## 目的
根因二：Lua 里 `<obj>:Xxx()` 只有签名，语义不可见，只能猜（`GetTouchPart` 就猜错了）。
本脚本把项目实际用到的每个接口，逐一给出**可核对的静态特征**，让语义有据可依。

## 覆盖范围（从 Lua 实际出现 + 我们的实现需要出发）
```
Live2dChar      部位/拖拽命中、参数读写、React
Live2DPainting  业务层（Lua 侧）
CubismModel     参数/部件读写（Cubism 核心）
```
⚠️ Cubism 核心（CubismModel / CubismParameter）可能在不同程序集，若找不到会显式报出。

## 输出
`.diag/il2cpp_dec/api_semantics.json` + 控制台表格。
字段：类型、方法、地址、字节数、call 数、cmp 数、浮点比较数、字符串引用、判定
"""
import io
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from il2cpp_api import (Bin, Meta, load_addr_cache, CACHE, ROOT)  # noqa: E402

TARGETS = {
    'Live2dChar': [
        'GetTouchPart', 'GetDragPart', 'SetTouchParts', 'SetDragParts',
        'GetCubismParameter', 'GetDrawablePart', 'SetParameterValue',
        'AddParameterValue', 'removeParameterValue', 'ChangeParameterData',
        'SetParaRange', 'SetCenterPart', 'SetReactMotions', 'SetAction',
        'Update', 'LateUpdate', 'Awake',
    ],
}

EXTRA_TYPES = ['CubismModel', 'CubismParameter', 'Live2DPainting',
               'Live2DExtend', 'Live2dConst', 'AssistantInfo']


def probe_one(meta, binr, md, tname, mname, cache):
    ti = meta.find_type_index(tname)
    if ti < 0:
        return {'error': 'type-not-found'}
    target = None
    for mi, nm in meta.methods_of_type(ti):
        if nm == mname:
            target = mi
            break
    if target is None:
        return {'error': 'method-not-found'}
    c = cache.get(str(target))
    if not c:
        return {'error': 'no-address', 'index': target}

    code = binr.read(c['address'], c['size'])
    if not code:
        return {'error': 'no-bytes', 'index': target}

    ops = {}
    calls, strs = [], []
    fp_cmp = cmp_n = 0
    for ins in md.disasm(code, c['address']):
        ops[ins.mnemonic] = ops.get(ins.mnemonic, 0) + 1
        if ins.mnemonic == 'call':
            calls.append(ins.op_str)
        if ins.mnemonic in ('comiss', 'comisd', 'ucomiss', 'ucomisd'):
            fp_cmp += 1
        if ins.mnemonic in ('cmp', 'test'):
            cmp_n += 1
        if ins.mnemonic == 'lea' and 'rip' in ins.op_str and ins.operands:
            try:
                tgt = ins.operands[1].mem.disp + ins.address + ins.size
            except Exception:
                continue
            s = binr.cstr(tgt)
            if s and 3 <= len(s) <= 60:
                strs.append(s)

    n = c['size']
    nc = len(calls)
    if fp_cmp == 0 and nc <= 2 and n < 100:
        kind = 'getter/setter（纯访问器）'
    elif nc >= 10 or n > 400:
        kind = '有实际逻辑（遍历/判定）'
    else:
        kind = '有逻辑（中等）'

    return {
        'type': tname, 'method': mname, 'index': target,
        'address': hex(c['address']), 'bytes': n,
        'calls': nc, 'unique_call_targets': len(set(calls)),
        'cmp': cmp_n, 'fp_cmp': fp_cmp,
        'strings': list(dict.fromkeys(strs))[:8],
        'kind': kind,
        'top_ops': sorted(ops.items(), key=lambda kv: -kv[1])[:6],
    }


def main():
    meta = Meta()
    binr = Bin()
    cache = load_addr_cache()

    from capstone import CS_ARCH_X86, CS_MODE_64, Cs
    md = Cs(CS_ARCH_X86, CS_MODE_64)
    md.detail = True

    rows = []
    print('=' * 104)
    print('%-22s %-24s %-11s %5s %4s %4s %4s  %s'
          % ('类型', '方法', '地址', '字节', 'call', 'cmp', 'fpc', '判定'))
    print('=' * 104)
    for tname, ms in TARGETS.items():
        for mname in ms:
            r = probe_one(meta, binr, md, tname, mname, cache)
            if r.get('error'):
                print('%-22s %-24s  ⊘ %s' % (tname, mname, r['error']))
                continue
            rows.append(r)
            print('%-22s %-24s %-11s %5d %4d %4d %4d  %s'
                  % (r['type'], r['method'], r['address'], r['bytes'],
                     r['calls'], r['cmp'], r['fp_cmp'], r['kind']))

    print()
    print('=== 其它相关类型是否存在 ===')
    for t in EXTRA_TYPES:
        ti = meta.find_type_index(t)
        if ti < 0:
            print('  %-22s ❌ 不在本程序集' % t)
        else:
            ms = meta.methods_of_type(ti)
            print('  %-22s ✅ index %d，%d 个方法' % (t, ti, len(ms)))

    out = os.path.join(CACHE, 'api_semantics.json')
    os.makedirs(CACHE, exist_ok=True)
    json.dump(rows, io.open(out, 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print()
    print('→ %s（%d 条）' % (out, len(rows)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
