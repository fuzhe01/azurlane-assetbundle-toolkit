"""反汇编 libil2cpp.so 的指定方法（用 capstone，按 RVA 定位）。

## 用法
py -3 scripts/diag/disasm_il2cpp.py <RVA> [--len N] [--calls]

## 依据
Il2CppDumper 产物 `dump.cs` 每条方法前面有注释：
  // RVA: 0x3B836AD Offset: 0x3B7F6AD VA: 0x3B836AD
`RVA` 就是文件内偏移（这个 so 是 ET_DYN，RVA == 文件偏移，§217 已用同一口径）。

## 为什么不用 objdump
x86_64 Linux .so + capstone 已够用；项目里 §217 也是这么做的
（`08_disasm_method.py`，但那个脚本已被清理）。本脚本是它的精简重启版。
"""
import argparse
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

try:
    from capstone import Cs, CS_ARCH_X86, CS_MODE_64, CS_OPT_SYNTAX_INTEL
    from capstone.x86 import X86_OP_IMM
except ImportError:
    print('需要 capstone: py -3 -m pip install capstone')
    sys.exit(1)

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SO = os.path.join(ROOT, '.diag', 'il2cpp', 'libil2cpp.so')


def disasm(rva, length=400, show_calls=True):
    if not os.path.isfile(SO):
        print('找不到 %s' % SO)
        return
    with open(SO, 'rb') as f:
        f.seek(rva)
        code = f.read(length)

    md = Cs(CS_ARCH_X86, CS_MODE_64)
    md.detail = True
    md.syntax = CS_OPT_SYNTAX_INTEL

    print('  RVA 0x%X  读 %d 字节' % (rva, len(code)))
    print()
    n = 0
    for ins in md.disasm(code, rva):
        mark = ''
        # 识别 call 的立即数目标，便于对照 dump.cs 的方法表
        if show_calls:
            for op in ins.operands:
                if op.type == X86_OP_IMM and ins.mnemonic.startswith('call'):
                    mark = '   ; -> 0x%X' % op.imm
        print('  %08X  %-28s %s %s%s'
              % (ins.address,
                 ins.bytes.hex()[:26],
                 ins.mnemonic, ins.op_str, mark))
        n += 1
        if ins.mnemonic in ('ret', 'retn') and n > 8:
            break


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('rva', help='方法 RVA（十六进制，可带 0x）')
    ap.add_argument('--len', type=int, default=400)
    ap.add_argument('--no-calls', action='store_true')
    a = ap.parse_args()
    rva = int(a.rva, 16) if a.rva.lower().startswith('0x') else int(a.rva, 16)
    disasm(rva, a.len, not a.no_calls)


if __name__ == '__main__':
    main()
