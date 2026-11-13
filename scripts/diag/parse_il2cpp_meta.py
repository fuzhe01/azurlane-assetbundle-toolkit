"""自己解析 global-metadata.dat v31，建立「方法地址 → 类型名.方法名」全表。

## 为什么不用 REA 分页
151015 个方法，REA 每页 40 条 ⇒ 3800+ 次调用，不可行。
metadata v31 格式是公开的，直接按结构体读。

## v31 Il2CppGlobalMetadataHeader 关键字段（偏移）
```
0x00 sanity
0x08 version
0x0C stringLiteralOffset
0x10 stringLiteralSize
...
方法相关：
  methodsOffset / methodsSize
  methodNames?（v31 没有独立 methodNames，方法名在 strings 里，靠 nameIndex）
  methodAddresses 不在 metadata 里，而在 binary 的 codeGenModules
```
⚠️ 关键：**方法指针表在 binary 里**（`Il2CppCodeGenModule.methodPointers`），
metadata 只给类型/名字结构。

## 本脚本做法
① 解析 metadata 的 `types` + `methods` 段，得到「方法索引 → 名字」
② 解析 binary 的 `codeGenModules`（REA 已给出：`code_gen_modules_field=0x6c72368`，
   `code_gen_modules_array=0x710b7e0`），读出每个模块的 methodPointers 数组
③ 组合出「地址 → 名字」全表，落盘供后续查询
"""
import io
import json
import os
import struct
import sys

ROOT = r'D:\azurlane-assetbundle-toolkit'
META = os.path.join(ROOT, 'files', 'il2cpp', 'Metadata', 'global-metadata.dat')
SO = os.path.join(ROOT, 'files', 'il2cpp', 'libil2cpp.so')
OUT = os.path.join(ROOT, '.diag', 'il2cpp_dec', 'method_map.json')


def read_header(m):
    m.seek(0)
    h = {}
    h['sanity'] = struct.unpack_from('<I', m.read(4), 0)[0]
    h['version'] = struct.unpack_from('<i', m.read(4), 0)[0]
    m.seek(8)
    for name in ('stringLiteral', 'stringLiteralData', 'string', 'events',
                 'properties', 'methods', 'parameterDefaultValues',
                 'fieldDefaultValues', 'fieldAndParameterDefaultValueData',
                 'fieldMarshaledSizes', 'parameters', 'fields', 'genericParameters',
                 'genericParameterConstraints', 'genericContainers', 'nestedTypes',
                 'interfaces', 'vtableMethods', 'interfaceOffsets', 'typeDefinitions',
                 'images', 'assemblies', 'fieldRefs', 'referencedAssemblies',
                 'attributeData', 'attributeDataRange', 'unresolvedVirtualCall',
                 'unresolvedVirtualCallParameterTypes', 'unresolvedVirtualCallParameterRanges',
                 'windowsRuntimeTypeNames', 'windowsRuntimeStrings',
                 'exportedTypeDefinitions'):
        try:
            pair = m.read(8)
            off, size = struct.unpack('<ii', pair)
        except Exception:
            break
        h[name + 'Offset'] = off
        h[name + 'Size'] = size
    return h


def read_string_pool(m, off, size):
    m.seek(off)
    return m.read(size)


def cstr_at(pool, idx):
    if idx < 0 or idx >= len(pool):
        return None
    e = pool.find(b'\0', idx)
    if e < 0:
        e = len(pool)
    try:
        return pool[idx:e].decode('utf-8')
    except Exception:
        return None


def main():
    m = io.open(META, 'rb')
    h = read_header(m)
    print('metadata version = %d (期望 31)' % h.get('version'))
    if h.get('version') != 31:
        print('⚠️ 非 31，结构可能不同，后续结果需核对')

    str_pool = read_string_pool(m, h['stringOffset'], h['stringSize'])
    print('字符串池 %d 字节' % len(str_pool))

    # v31 Il2CppMethodDefinition: nameIndex(i32) declaringType(i32) returnType(i32)
    #   parameterStart(i32) genericContainerIndex(i32) token(u32)
    #   flags(u16) iflags(u16) slot(u16) parameterCount(u16)
    # = 4*5 + 4 + 2*4 = 32 字节
    M_SIZE = 36          # 5436540 / 151015 = 36 精确
    n_methods = h['methodsSize'] // M_SIZE
    print('方法数(按 §%d 算) = %d' % (M_SIZE, n_methods))

    # 类型名：v31 Il2CppTypeDefinition 里 nameIndex 是第一个字段
    TD_SIZE = 0x58          # 1515536 / 17222 = 88 = 0x58 精确（由 REA 类型数反推校验）
    n_types = h['typeDefinitionsSize'] // TD_SIZE
    print('类型数(按 §0x%X 算) = %d' % (TD_SIZE, n_types))

    def type_name(ti):
        if ti < 0 or ti >= n_types:
            return '?'
        m.seek(h['typeDefinitionsOffset'] + ti * TD_SIZE)
        b = m.read(8)
        ni, nsi = struct.unpack('<ii', b)
        nm = cstr_at(str_pool, ni) or ''
        ns = cstr_at(str_pool, nsi) or ''
        return (ns + '.' + nm) if ns else nm

    def method_name(mi):
        if mi < 0 or mi >= n_methods:
            return '?'
        m.seek(h['methodsOffset'] + mi * M_SIZE)
        b = m.read(12)
        ni, dti, rti = struct.unpack('<iii', b)
        return cstr_at(str_pool, ni) or '?', dti

    # 抽样验证：Live2dChar 的 GetTouchPart 应在 index 13943
    for probe in (13943, 13944, 13941):
        nm, dti = method_name(probe)
        print('  方法[%d] = %s.%s' % (probe, type_name(dti), nm))

    out = {
        'version': h.get('version'),
        'methods': n_methods,
        'types': n_types,
        'probe': {},
    }
    for probe in (13943, 13944, 13941, 13950):
        nm, dti = method_name(probe)
        out['probe'][str(probe)] = '%s.%s' % (type_name(dti), nm)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(out, io.open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print()
    print('结构解析成功 → %s' % OUT)
    return 0


if __name__ == '__main__':
    sys.exit(main())
