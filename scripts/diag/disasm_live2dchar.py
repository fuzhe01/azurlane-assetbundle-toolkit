"""反汇编碧蓝航线 IL2CPP 里的 Live2dChar.GetTouchPart / GetDragPart。

## 目的
这是根因二的直接验证：`GetTouchPart()` 的真源语义到底是不是「按坐标命中」。
Lua 里只有 `liveCom:GetTouchPart()`，实现不可见，之前只能靠猜（猜错了几个月）。

## 地址来源（REA inspect_il2cpp_metadata）
```
global-metadata.dat  v31，17222 类型 / 151015 方法
Live2dChar 类型索引 738，35 个方法
  13941 SetTouchParts   0x3b8326a
  13942 SetDragParts    0x3b8327d
  13943 GetTouchPart    0x3b83290   ← 目标
  13944 GetDragPart     0x3b83482
```
"""
import io
import struct
import sys

from capstone import (CS_ARCH_X86, CS_MODE_64, Cs)

SO = r'D:\azurlane-assetbundle-toolkit\files\il2cpp\libil2cpp.so'

TARGETS = [
    ('Live2dChar.SetDragParts  (13942)', 0x3b8327d, 0x3b83290),
    ('Live2dChar.GetTouchPart   (13943)', 0x3b83290, 0x3b83482),
    ('Live2dChar.GetDragPart    (13944)', 0x3b83482, 0x3b83658),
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
        out.append((nm, s[3], s[4], s[5]))     # name, sh_addr, sh_offset, sh_size
    return out


def read_va(f, secs, va, size):
    for nm, addr, off, sz in secs:
        if addr <= va < addr + sz:
            fo = off + (va - addr)
            if va + size > addr + sz:
                size = addr + sz - va
            f.seek(fo)
            return f.read(size)
    return b''


def main():
    f = io.open(SO, 'rb')
    secs = elf_sections(f)
    md = Cs(CS_ARCH_X86, CS_MODE_64)
    md.detail = False

    for title, start, end in TARGETS:
        size = min(end - start, 600)
        code = read_va(f, secs, start, size)
        print('=' * 78)
        print('%s   0x%x .. 0x%x   (%d 字节)' % (title, start, end, end - start))
        print('=' * 78)
        if not code:
            print('  ⊘ 读不到字节')
            continue
        n = 0
        for ins in md.disasm(code, start):
            print('  0x%-9x %-26s %s' % (ins.address, ins.mnemonic, ins.op_str))
            n += 1
            if n >= 90:
                print('  ...')
                break
        print()
        # 关键提示：有没有浮点比较/坐标相关指令
        txt = code
        print('  --- 特征 ---')
        print('    含 subss/comiss（浮点比较）: %s'
              % ('是' if (b'\xf3\x0f' in txt or b'\x0f\x2f' in txt) else '否'))
        print('    长度 %d 字节（短函数通常是简单 getter）' % (end - start))
        print()
    return 0


if __name__ == '__main__':
    sys.exit(main())
