"""A-1：反汇编 Live2dChar 全部 35 个方法，找谁写 Param75 / ParamBox 等分屏参数。

## 背景
用户报 `feiteliekaer_4` 的 `idle17` 应有可拖动的分屏线，但拖动无效。
已知事实：
  · `Param75` / `ParamBox` / `ParamBox2` / `FG` / `GL*` 在 `ship_l2d.json` 里 **0 次**
  · 在整个 `view/` 目录 lua 里 **0 次**
  · 只在 moc3 参数表（478 个）里存在
  · 参数效果实测：`Param75` 影响 **788 个 drawable 顶点**（最大）

⇒ 分屏不由 Lua 配置驱动。本脚本查 **C# 侧**谁在写这些参数。

## 判据
① `Live2dChar` 里哪些方法调用了 `SetParameterValue` / `AddParameterValue`
② 这些方法引用的**字符串常量**（参数名）是什么 —— 字符串地址就在指令的 `lea rdi,[rip+...]` 里
③ 找到 "Param75" / "ParamBox" 出现在哪些方法的字符串引用中

## 数据源
`files/il2cpp/Metadata/global-metadata.dat`（v31）+ `files/il2cpp/libil2cpp.so`
方法地址已由 REA inspect_il2cpp_metadata 取得。
"""
import io
import json
import os
import struct
import sys

from capstone import CS_ARCH_X86, CS_MODE_64, Cs

ROOT = r'D:\azurlane-assetbundle-toolkit'
SO = os.path.join(ROOT, 'files', 'il2cpp', 'libil2cpp.so')
META = os.path.join(ROOT, 'files', 'il2cpp', 'Metadata', 'global-metadata.dat')
OUTDIR = os.path.join(ROOT, '.diag', 'il2cpp_dec')

# Live2dChar 的 35 个方法：索引 → 名字（REA 取得）
LIVE2DCHAR_METHODS = [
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
        out.append((nm, s[3], s[4], s[5], s[1]))   # name, addr, off, size, type
    return out


class Image:
    def __init__(self, path):
        self.f = io.open(path, 'rb')
        self.secs = elf_sections(self.f)

    def va2off(self, va):
        for nm, addr, off, sz, _ in self.secs:
            if addr <= va < addr + sz:
                return off + (va - addr)
        return None

    def read(self, va, n):
        o = self.va2off(va)
        if o is None:
            return b''
        self.f.seek(o)
        return self.f.read(n)


def cstr(img, va, maxlen=80):
    b = img.read(va, maxlen)
    z = b.find(b'\0')
    if z >= 0:
        b = b[:z]
    try:
        s = b.decode('utf-8')
    except Exception:
        return None
    return s if s else None


def main():
    if not os.path.exists(SO):
        print('⊘ 找不到 %s' % SO)
        return 2
    img = Image(SO)
    md = Cs(CS_ARCH_X86, CS_MODE_64)
    md.detail = True

    # 方法地址来自 REA 的 method_addresses 视图（已缓存到文件，若无则跳过）
    addr_file = os.path.join(OUTDIR, 'live2dchar_addrs.json')
    if not os.path.exists(addr_file):
        print('⊘ 缺 %s（先跑 REA inspect_analysis_view 取地址）' % addr_file)
        return 2
    addrs = json.load(io.open(addr_file, encoding='utf-8'))
    print('方法地址 %d 个' % len(addrs))

    # 所有 "Param..." 类字符串在文件里的偏移，用于交叉核对
    print()
    print('=== ① 每个方法引用的字符串常量（取 lea 后跟 call 的）===')
    hits = {}
    for idx, name in LIVE2DCHAR_METHODS:
        key = str(idx)
        if key not in addrs:
            continue
        start = addrs[key]['address']
        end = addrs[key].get('end')
        if not end:
            continue
        size = min(end - start, 20000)
        code = img.read(start, size)
        if not code:
            continue
        strs = []
        ins_list = list(md.disasm(code, start))
        for i, ins in enumerate(ins_list):
            if ins.mnemonic == 'lea' and 'rip' in ins.op_str and ins.operands:
                try:
                    tgt = ins.operands[1].mem.disp + ins.address + ins.size
                except Exception:
                    continue
                s = cstr(img, tgt)
                if s and 3 <= len(s) <= 60 and all(32 <= ord(c) < 127 for c in s):
                    strs.append((ins.address, s))
        if strs:
            hits[name] = strs
            uniq = []
            for a, s in strs:
                if s not in uniq:
                    uniq.append(s)
            print('  %-24s %2d 条：%s' % (name, len(uniq), ', '.join(uniq[:8])))

    print()
    print('=== ② 哪个方法引用了 Param75 / ParamBox / FG / GL ===')
    KEY = ('Param75', 'ParamBox', 'ParamBox2', 'FG', 'GL')
    found = False
    for name, strs in hits.items():
        for a, s in strs:
            if any(k == s or s.startswith(k) or (k in s and len(s) < 30) for k in KEY):
                print('  ★ %-24s 0x%-9x "%s"' % (name, a, s))
                found = True
    if not found:
        print('  （Live2dChar 里没有任何方法引用这些名字）')

    print()
    print('=== ③ 全 .so 里是否存在这些字符串 ===')
    raw = io.open(SO, 'rb').read()
    for k in KEY:
        i = raw.find(k.encode())
        print('  %-10s %s' % (k, ('offset 0x%x' % i) if i >= 0 else '未找到'))

    return 0


if __name__ == '__main__':
    sys.exit(main())
