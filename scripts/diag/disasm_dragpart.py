"""反汇编 Live2dChar.GetDragPart / SetDragParts（C# 层 DragPart 逻辑）。

## 为什么挖 C# 层
第5条要找出「p → 画面」链路。已确认：
· 真源 Lua `view/ship/*.lua` 里 Param15 零命中
· 真源 ship_l2d.lua 唯一的 Param15 属于别的皮肤
· moc3 里 Param15 驱动 21 个 drawable（画面开关），但只由 motion3 曲线写
⇒ 剩下的唯一位置就是 C# 层。而 `Live2dChar.GetDragPart` / `SetDragParts`
   在 method_names.json 里确实存在，正是「拖拽部件」的业务入口。

## 地址基准（本轮查清）
`live2dchar_addrs.json` 的地址落在 ELF 的 **`il2cpp` 节**（不是 .text）：
   il2cpp: vaddr=0x3645180  off=0x3641180  size=0x3626bb1
⇒ 文件偏移 = off + (addr - vaddr)
"""
import struct
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from capstone import CS_ARCH_X86, CS_MODE_64, Cs

SO = r'D:\azurlane-assetbundle-toolkit\.diag\il2cpp\libil2cpp.so'
IL_VADDR = 0x3645180
IL_OFF = 0x3641180

TARGETS = {
    'GetDragPart':  (62403714, 470),
    'SetDragParts': (62403197, 19),
    'GetTouchPart': (62403216, 498),
    'Update':       (62404269, 640),
    'LateUpdate':   (62405249, 790),
    'SetParaRange': (62404184, 85),
    'ChangeParameterData': None,   # 下面从 json 补
    'AddParameterValue':   None,
}

# 从 live2dchar_addrs.json 补全
import io
import json
import os
j = json.load(io.open(r'D:\azurlane-assetbundle-toolkit\.diag\il2cpp_dec\live2dchar_addrs.json',
                     encoding='utf-8'))
for k, v in j.items():
    nm = v.get('name')
    if nm in TARGETS and TARGETS[nm] is None:
        TARGETS[nm] = (v.get('address'), v.get('size'))

raw = open(SO, 'rb').read()
md = Cs(CS_ARCH_X86, CS_MODE_64)
md.detail = False


def foff(addr):
    return IL_OFF + (addr - IL_VADDR)


def dump(name):
    spec = TARGETS.get(name)
    if not spec or spec[0] is None:
        print(f'=== {name}: 地址未知 ===')
        return
    addr, size = spec
    if size is None:
        size = 200
    o = foff(addr)
    data = raw[o:o + size]
    print('=' * 92)
    print(f'{name}  addr=0x{addr:x}  fileoff=0x{o:x}  size={size}B')
    print('=' * 92)
    # 找 call 指令与立即数
    calls = []
    imms = []
    n = 0
    for ins in md.disasm(data, addr):
        n += 1
        line = f'  0x{ins.address:x}: {ins.mnemonic:8s} {ins.op_str}'
        print(line)
        if ins.mnemonic == 'call':
            calls.append((ins.address, ins.op_str))
        if ins.mnemonic in ('mov', 'cmp', 'lea') and '0x' in ins.op_str:
            imms.append((ins.address, ins.mnemonic, ins.op_str))
        if n > 120:
            print('  ... (截断)')
            break
    print()
    if calls:
        print(f'  call 目标 ({len(calls)}):')
        for a, t in calls[:12]:
            print(f'    0x{a:x} -> {t}')
    print()


for name in ('SetDragParts', 'GetDragPart', 'GetTouchPart', 'SetParaRange'):
    dump(name)
