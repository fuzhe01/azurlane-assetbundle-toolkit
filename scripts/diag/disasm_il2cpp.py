#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""disasm_il2cpp.py — 反汇编 il2cpp 的指定方法（移植 SIREN scripts/disasm.js 的做法）

## 为什么需要（V16 的 C2 项从未落地）
SIREN `scripts/disasm.js` 用 capstone(WASM) 按 `dump.cs` 的 `// RVA:` 注释切窗口反汇编
ARM64。本项目已有全套 dump（`.diag/il2cpp/dump/`：dump.cs 42MB + script.json 122MB），
但从未接过这条线。本脚本用 Python capstone 实现同样能力。

## 用法
```
py -3 scripts/diag/disasm_il2cpp.py <方法名或RVA> [--size N] [--class Live2dChar]
py -3 scripts/diag/disasm_il2cpp.py --list Live2dChar      # 列该类全部方法
```
方法名支持 `Class$$Method` 形式（script.json 的命名），或直接给 0x 开头的 RVA。

## 数据源（可用环境变量覆盖）
- `REA_IL2CPP_SO`      默认 files/il2cpp/libil2cpp.so
- `REA_IL2CPP_SCRIPT`  默认 .diag/il2cpp/dump/script.json

## 窗口大小
默认取「下一个方法的 RVA − 本方法 RVA」（与 SIREN 同法），上限 0x4000；
最后一个方法用 --size（默认 0x400）。
"""
import argparse
import json
import os
import struct
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SO = os.environ.get('REA_IL2CPP_SO') or os.path.join(ROOT, 'files', 'il2cpp', 'libil2cpp.so')
SCRIPT = os.environ.get('REA_IL2CPP_SCRIPT') or os.path.join(ROOT, '.diag', 'il2cpp', 'dump', 'script.json')
MAX_WINDOW = 0x4000


def load_methods():
    d = json.load(open(SCRIPT, encoding='utf-8'))
    return [(m.get('Name', ''), m.get('Address', 0), m.get('Signature', ''))
            for m in d.get('ScriptMethod') or [] if m.get('Address')]


def rva_to_offset(so_path, rva):
    """把 RVA 映射到文件偏移（ELF64 program headers）。"""
    with open(so_path, 'rb') as f:
        hdr = f.read(64)
        if hdr[:4] != b'\x7fELF':
            raise SystemExit('不是 ELF')
        is64 = hdr[4] == 2
        if not is64:
            raise SystemExit('只支持 ELF64')
        e_phoff = struct.unpack_from('<Q', hdr, 0x20)[0]
        e_phentsize = struct.unpack_from('<H', hdr, 0x36)[0]
        e_phnum = struct.unpack_from('<H', hdr, 0x38)[0]
        for i in range(e_phnum):
            f.seek(e_phoff + i * e_phentsize)
            ph = f.read(e_phentsize)
            p_type = struct.unpack_from('<I', ph, 0)[0]
            if p_type != 1:      # PT_LOAD
                continue
            p_offset = struct.unpack_from('<Q', ph, 0x08)[0]
            p_vaddr = struct.unpack_from('<Q', ph, 0x10)[0]
            p_filesz = struct.unpack_from('<Q', ph, 0x20)[0]
            if p_vaddr <= rva < p_vaddr + p_filesz:
                return p_offset + (rva - p_vaddr)
    return None


def read_range(so_path, rva, size):
    off = rva_to_offset(so_path, rva)
    if off is None:
        return None
    with open(so_path, 'rb') as f:
        f.seek(off)
        return f.read(size)


def so_machine(so_path):
    """返回 ELF e_machine（0x3E=x86_64, 0xB7=AArch64, 0x28=ARM）。"""
    with open(so_path, 'rb') as f:
        hdr = f.read(20)
    return struct.unpack_from('<H', hdr, 18)[0]


def disasm(data, base, limit=400, machine=0xB7):
    from capstone import Cs
    if machine == 0x3E:
        from capstone import CS_ARCH_X86, CS_MODE_64
        md = Cs(CS_ARCH_X86, CS_MODE_64)
    elif machine == 0xB7:
        from capstone import CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN
        md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
    elif machine == 0x28:
        from capstone import CS_ARCH_ARM, CS_MODE_ARM
        md = Cs(CS_ARCH_ARM, CS_MODE_ARM)
    else:
        raise SystemExit(f'不支持的 e_machine=0x{machine:X}')
    out = []
    for ins in md.disasm(data, base):
        out.append(f'0x{ins.address:X}:\t{ins.mnemonic}\t{ins.op_str}')
        if len(out) >= limit:
            out.append('  ... (达到行数上限，用 --size 缩小窗口)')
            break
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('target', nargs='?', help='方法名（Class$$Method）或 0x 开头的 RVA')
    ap.add_argument('--size', type=lambda s: int(s, 0), default=0x400)
    ap.add_argument('--limit', type=int, default=400, help='最多输出指令行数')
    ap.add_argument('--list', metavar='CLASS', help='列出该类全部方法（名字前缀匹配）')
    ap.add_argument('--filter', help='配合 --list，按子串过滤方法名')
    a = ap.parse_args()

    methods = load_methods()
    methods.sort(key=lambda m: m[1])

    if a.list:
        pre = a.list + '$$'
        hits = [m for m in methods if m[0].startswith(pre)]
        if a.filter:
            hits = [m for m in hits if a.filter in m[0]]
        print(f'{a.list} 的方法（{len(hits)} 个）：')
        for name, addr, sig in hits:
            print(f'  0x{addr:X}  {name}')
        return 0

    if not a.target:
        ap.print_help()
        return 2

    # 解析目标
    if a.target.lower().startswith('0x'):
        rva = int(a.target, 16)
        name = next((m[0] for m in methods if m[1] == rva), f'<0x{rva:X}>')
        idx = next((i for i, m in enumerate(methods) if m[1] == rva), None)
    else:
        hit = next((m for m in methods if m[0] == a.target), None)
        if not hit:
            cand = [m for m in methods if a.target in m[0]][:10]
            if cand:
                print('未精确匹配，候选：')
                for n, ad, _ in cand:
                    print(f'  0x{ad:X}  {n}')
                return 2
            raise SystemExit(f'找不到方法 {a.target}')
        name, rva = hit[0], hit[1]
        idx = next(i for i, m in enumerate(methods) if m[0] == name)

    # 窗口大小
    if idx is not None and idx + 1 < len(methods):
        nxt = methods[idx + 1][1]
        size = min(max(nxt - rva, 16), MAX_WINDOW)
    else:
        size = a.size

    data = read_range(SO, rva, size)
    if data is None:
        raise SystemExit(f'RVA 0x{rva:X} 不在任何 PT_LOAD 段内')

    print(f'===== {name} @ RVA=0x{rva:X} size≈0x{size:X} '
          f'(e_machine=0x{so_machine(SO):X}) =====')
    for line in disasm(data, rva, a.limit, so_machine(SO)):
        print(line)
    return 0


if __name__ == '__main__':
    sys.exit(main())
