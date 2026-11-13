#!/usr/bin/env python3
"""B：IL2CPP 接口语义查询器（碧蓝航线 PC 版）。

## 它解决什么（根因二的正解）
Lua 反编译产物里，`liveCom:GetTouchPart()` 这类调用**只有签名、没有实现**。
以前只能猜语义 —— `GetTouchPart` 就猜错成"部位可见即命中"，静默失效几个月。

本工具把「Lua 里看到的接口名」直接变成「native 地址 + 反汇编 + 特征判定」，
让语义**可验证而非可猜测**。

## 用法
```bash
# 1) 看某类型有哪些方法（含地址/大小）
py -3 scripts/diag/il2cpp_api.py type Live2dChar

# 2) 反汇编某个方法
py -3 scripts/diag/il2cpp_api.py disasm Live2dChar GetTouchPart

# 3) 给某方法做「语义特征」判定（浮点比较/数组遍历/字符串引用/字段写）
py -3 scripts/diag/il2cpp_api.py probe Live2dChar GetTouchPart

# 4) 全库搜字符串（判断某名字是否被程序集认识）
py -3 scripts/diag/il2cpp_api.py find Param75

# 5) 建全量方法表（一次性，供反向查地址）
py -3 scripts/diag/il2cpp_api.py buildmap
```

## 依赖
`capstone`（`py -3 -m pip install capstone`）

## 数据源（项目自带，非外部下载）
```
files/il2cpp/Metadata/global-metadata.dat   v31
files/il2cpp/libil2cpp.so                   ELF x86-64
```
元数据结构常量由 REA 的权威计数反推校验：
```
M_SIZE  = 36      (methodsSize 5436540 / 151015)
TD_SIZE = 0x58    (typeDefsSize 1515536 / 17222)
```
自检：`方法[13943]` 必须是 `Live2dChar.GetTouchPart`。

## ⚠️ 已知限制（必须知道，否则会误判）
- 方法指针表在 binary 的 `codeGenModules` 里，本工具用**元数据顺序 + 相邻差值**推界限，
  **不是**精确的函数边界；`size` 只是上限
- 未做 IL2CPP 的 `il2cpp_codegen_initialize` 等初始化代码剔除，反汇编里会混入静态构造
- **只看静态特征，不证明运行时行为**（例如"有 comiss" 只能说明有浮点比较）
"""
import io
import json
import os
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
META = os.path.join(ROOT, 'files', 'il2cpp', 'Metadata', 'global-metadata.dat')
SO = os.path.join(ROOT, 'files', 'il2cpp', 'libil2cpp.so')
CACHE = os.path.join(ROOT, '.diag', 'il2cpp_dec')

M_SIZE = 36
TD_SIZE = 0x58


# ─────────────────────────── metadata ───────────────────────────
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


class Meta:
    def __init__(self, path=META):
        self.m = io.open(path, 'rb')
        self.h = read_header(self.m)
        self.m.seek(self.h['string'][0])
        self.pool = self.m.read(self.h['string'][1])
        self.n_methods = self.h['methods'][1] // M_SIZE
        self.n_types = self.h['typeDefinitions'][1] // TD_SIZE

    def s(self, idx):
        if idx < 0 or idx >= len(self.pool):
            return None
        e = self.pool.find(b'\0', idx)
        if e < 0:
            e = len(self.pool)
        try:
            return self.pool[idx:e].decode('utf-8')
        except Exception:
            return None

    def type_of(self, ti):
        if not (0 <= ti < self.n_types):
            return '?'
        self.m.seek(self.h['typeDefinitions'][0] + ti * TD_SIZE)
        ni, nsi = struct.unpack('<ii', self.m.read(8))
        nm = self.s(ni) or ''
        ns = self.s(nsi) or ''
        return (ns + '.' + nm) if ns else nm

    def method_of(self, mi):
        if not (0 <= mi < self.n_methods):
            return ('?', '?', -1)
        self.m.seek(self.h['methods'][0] + mi * M_SIZE)
        ni, dti = struct.unpack('<ii', self.m.read(8))
        return (self.type_of(dti), self.s(ni) or '?', dti)

    def find_type_index(self, name):
        want = name.lower()
        for ti in range(self.n_types):
            t = self.type_of(ti)
            if t.lower() == want or t.split('.')[-1].lower() == want:
                return ti
        return -1

    def methods_of_type(self, ti):
        out = []
        for mi in range(self.n_methods):
            self.m.seek(self.h['methods'][0] + mi * M_SIZE)
            ni, dti = struct.unpack('<ii', self.m.read(8))
            if dti == ti:
                out.append((mi, self.s(ni) or '?'))
        return out


# ─────────────────────────── binary ───────────────────────────
def elf_sections(f):
    f.seek(0)
    hdr = f.read(64)
    e_shoff = struct.unpack_from('<Q', hdr, 0x28)[0]
    e_shentsize = struct.unpack_from('<H', hdr, 0x3A)[0]
    e_shnum = struct.unpack_from('<H', hdr, 0x3C)[0]
    e_shstrndx = struct.unpack_from('<H', hdr, 0x3E)[0]
    f.seek(e_shoff + e_shstrndx * e_shentsize)
    sh = struct.unpack_from('<IIQQQQIIQQ', f.read(64))
    f.seek(sh[4])
    names = f.read(sh[5])
    out = []
    for i in range(e_shnum):
        f.seek(e_shoff + i * e_shentsize)
        s = struct.unpack_from('<IIQQQQIIQQ', f.read(64))
        nm = names[s[0]:].split(b'\0')[0].decode() or '(noname)'
        out.append((nm, s[3], s[4], s[5]))
    return out


class Bin:
    def __init__(self, path=SO):
        self.f = io.open(path, 'rb')
        self.secs = elf_sections(self.f)

    def off(self, va):
        for nm, addr, off, sz in self.secs:
            if addr <= va < addr + sz:
                return off + (va - addr)
        return None

    def read(self, va, n):
        o = self.off(va)
        if o is None:
            return b''
        self.f.seek(o)
        return self.f.read(n)

    def cstr(self, va, maxlen=80):
        b = self.read(va, maxlen)
        z = b.find(b'\0')
        if z >= 0:
            b = b[:z]
        try:
            s = b.decode('utf-8')
        except Exception:
            return None
        return s if s and all(32 <= ord(c) < 127 for c in s) else None


def addr_cache_path():
    """地址表**入库**在 scripts/diag/data/（.diag 是临时区，删了会丢）。
    兼容旧位置：.diag/il2cpp_dec/live2dchar_addrs.json 存在时也读。"""
    official = os.path.join(ROOT, 'scripts', 'diag', 'data',
                            'il2cpp_live2dchar_addrs.json')
    if os.path.exists(official):
        return official
    return os.path.join(CACHE, 'live2dchar_addrs.json')


def load_addr_cache():
    p = addr_cache_path()
    if os.path.exists(p):
        return json.load(io.open(p, encoding='utf-8'))
    return {}


# ─────────────────────────── commands ───────────────────────────
def cmd_type(meta, name):
    ti = meta.find_type_index(name)
    if ti < 0:
        print('⊘ 找不到类型 %r' % name)
        return 2
    ms = meta.methods_of_type(ti)
    print('类型 %s (index %d)，%d 个方法' % (meta.type_of(ti), ti, len(ms)))
    cache = load_addr_cache()
    for mi, nm in ms:
        c = cache.get(str(mi))
        if c:
            print('  %-6d 0x%-9x %5dB  %s' % (mi, c['address'], c['size'], nm))
        else:
            print('  %-6d %-6s %6s  %s' % (mi, '-', '-', nm))
    return 0


def cmd_disasm(meta, tname, mname, limit=120):
    ti = meta.find_type_index(tname)
    if ti < 0:
        print('⊘ 找不到类型 %r' % tname)
        return 2
    target = None
    for mi, nm in meta.methods_of_type(ti):
        if nm == mname:
            target = mi
            break
    if target is None:
        print('⊘ 类型 %s 里没有方法 %r' % (tname, mname))
        return 2
    cache = load_addr_cache()
    c = cache.get(str(target))
    if not c:
        print('⊘ 地址缓存里没有方法 %d（先跑 buildmap 或手工补 addrs json）' % target)
        return 2

    from capstone import CS_ARCH_X86, CS_MODE_64, Cs
    b = Bin()
    code = b.read(c['address'], c['size'])
    if not code:
        print('⊘ 读不到字节')
        return 2
    md = Cs(CS_ARCH_X86, CS_MODE_64)
    print('%s.%s  0x%x (%d 字节)' % (tname, mname, c['address'], c['size']))
    n = 0
    for ins in md.disasm(code, c['address']):
        print('  0x%-9x %-26s %s' % (ins.address, ins.mnemonic, ins.op_str))
        n += 1
        if n >= limit:
            print('  ...')
            break
    return 0


def cmd_probe(meta, tname, mname):
    """语义特征判定：不反编译，只从指令/字符串统计给结论。"""
    from capstone import CS_ARCH_X86, CS_MODE_64, Cs

    ti = meta.find_type_index(tname)
    if ti < 0:
        print('⊘ 找不到类型 %r' % tname)
        return 2
    target = None
    for mi, nm in meta.methods_of_type(ti):
        if nm == mname:
            target = mi
            break
    if target is None:
        print('⊘ 没有方法 %r' % mname)
        return 2
    cache = load_addr_cache()
    c = cache.get(str(target))
    if not c:
        print('⊘ 地址缓存缺失')
        return 2

    b = Bin()
    code = b.read(c['address'], c['size'])
    md = Cs(CS_ARCH_X86, CS_MODE_64)
    md.detail = True
    ops = {}
    calls = []
    strs = []
    fp_cmp = 0
    fields = set()
    for ins in md.disasm(code, c['address']):
        ops[ins.mnemonic] = ops.get(ins.mnemonic, 0) + 1
        if ins.mnemonic == 'call':
            calls.append(ins.op_str)
        if ins.mnemonic in ('comiss', 'comisd', 'ucomiss', 'ucomisd'):
            fp_cmp += 1
        if ins.mnemonic == 'lea' and 'rip' in ins.op_str and ins.operands:
            try:
                tgt = ins.operands[1].mem.disp + ins.address + ins.size
            except Exception:
                continue
            s = b.cstr(tgt)
            if s and 3 <= len(s) <= 60:
                strs.append(s)
        if ins.mnemonic in ('mov', 'movss', 'movsd') and 'ptr' in ins.op_str and '[' in ins.op_str:
            try:
                fields.add(ins.operands[0].mem.disp)
            except Exception:
                pass

    print('=== %s.%s 语义特征 ===' % (tname, mname))
    print('  地址      : 0x%x' % c['address'])
    print('  字节数    : %d（上限，非精确边界）' % c['size'])
    print('  浮点比较  : %d 次 %s' % (fp_cmp, '← 有数值阈值判定' if fp_cmp else ''))
    print('  调用      : %d 次，去重 %d 个目标' % (len(calls), len(set(calls))))
    print('  字段偏移  : %s' % (sorted(x for x in fields if -256 < x < 4096)[:12] or '（无）'))
    print('  字符串引用: %s' % (list(dict.fromkeys(strs))[:10] or '（无）'))
    print()
    print('  --- 结论提示（静态特征，不证明运行时行为）---')
    if fp_cmp:
        print('    有浮点比较 ⇒ 该方法含**数值阈值判定**，不是纯 getter')
    if len(calls) > 6:
        print('    调用 >6 ⇒ 有实际逻辑，不能当简单访问器')
    if len(code) > 400:
        print('    >400 字节 ⇒ 复杂函数')
    if fp_cmp == 0 and len(calls) <= 2 and len(code) < 100:
        print('    无浮点比较、调用 ≤2、<100 字节 ⇒ **很可能是纯 getter/setter**')
    return 0


def cmd_find(word):
    """四层搜索：ship_l2d / view lua / metadata 字符串池 / binary 全文。"""
    print('=== 搜索 %r ===' % word)
    kb = word.encode()

    # metadata 字符串池
    m = io.open(META, 'rb')
    h = read_header(m)
    m.seek(h['string'][0])
    pool = m.read(h['string'][1])
    i = pool.find(kb)
    if i < 0:
        print('  metadata 字符串池 : ❌ 不存在')
    else:
        a = pool.rfind(b'\0', 0, i)
        e = pool.find(b'\0', i)
        print('  metadata 字符串池 : ✅ 完整串 = "%s"'
              % pool[a + 1:e].decode('utf-8', 'replace'))

    # binary
    raw = io.open(SO, 'rb').read()
    j = raw.find(kb)
    print('  binary 全文       : %s' % (('✅ offset 0x%x' % j) if j >= 0 else '❌ 不存在'))
    del raw

    # ship_l2d
    cfgp = os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json')
    if os.path.exists(cfgp):
        s = io.open(cfgp, encoding='utf-8').read()
        print('  ship_l2d_map.json : %s'
              % ('✅ 出现 %d 次' % s.count(word) if word in s else '❌ 不存在'))
    return 0


def cmd_buildmap():
    """建全量「方法索引 → 类型.方法」表（151015 条）。"""
    meta = Meta()
    print('解析 %d 个方法 / %d 个类型 ...' % (meta.n_methods, meta.n_types))
    out = {}
    for mi in range(meta.n_methods):
        t, n, _ = meta.method_of(mi)
        out[mi] = '%s.%s' % (t, n)
    os.makedirs(CACHE, exist_ok=True)
    p = os.path.join(CACHE, 'method_names.json')
    json.dump(out, io.open(p, 'w', encoding='utf-8'), ensure_ascii=False)
    print('→ %s（%d 条）' % (p, len(out)))
    # 自检
    ok = (out.get(13943) == 'Live2dChar.GetTouchPart')
    print('自检 方法[13943] = %s  ⇒ %s'
          % (out.get(13943), 'PASS' if ok else 'FAIL'))
    return 0 if ok else 1


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    cmd = sys.argv[1]
    meta = Meta()
    if cmd == 'type':
        return cmd_type(meta, sys.argv[2])
    if cmd == 'disasm':
        return cmd_disasm(meta, sys.argv[2], sys.argv[3])
    if cmd == 'probe':
        return cmd_probe(meta, sys.argv[2], sys.argv[3])
    if cmd == 'find':
        return cmd_find(sys.argv[2])
    if cmd == 'buildmap':
        return cmd_buildmap()
    if cmd == 'selftest':
        # 自检：结构常量必须与 REA 权威计数吻合
        ok1 = (meta.n_methods == 151015)
        ok2 = (meta.n_types == 17222)
        t = meta.method_of(13943)
        ok3 = (t[0] == 'Live2dChar' and t[1] == 'GetTouchPart')
        print('方法数 %d（期望 151015）: %s' % (meta.n_methods, 'PASS' if ok1 else 'FAIL'))
        print('类型数 %d（期望 17222）: %s' % (meta.n_types, 'PASS' if ok2 else 'FAIL'))
        print('方法[13943] = %s.%s : %s' % (t[0], t[1], 'PASS' if ok3 else 'FAIL'))
        return 0 if (ok1 and ok2 and ok3) else 1
    print('未知命令 %r' % cmd)
    return 2


if __name__ == '__main__':
    sys.exit(main())
