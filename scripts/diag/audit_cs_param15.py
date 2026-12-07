"""判据：C# 层 Live2dChar 类里有没有任何一处引用 "Param15" 或画面相关字符串。

## 为什么这是决定性的
若整个类的方法体里找不到 `Param15` 字符串引用 ⇒ C# 层也不碰画面参数
⇒ 「p → 画面」在**真源 Lua / SIREN / 画廊 / C# 四层全部不存在**
   ⇒ 唯一写 Param15 的是 motion3 曲线 ⇒ 画面切换 = 切 motion。

## 方法
1. 从 live2dchar_addrs.json 拿 Live2dChar 全部 35 个方法地址
2. 逐个反汇编，收集 `lea reg,[rip+X]` 指向的地址
3. 读那些地址的 C 字符串，看有没有 Param / 画面相关
4. 同时全库搜 "Param15" 字符串字面量的引用者（用 stringliteral.json）
"""
import io
import json
import struct
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from capstone import CS_ARCH_X86, CS_MODE_64, Cs

ROOT = r'D:\azurlane-assetbundle-toolkit'
SO = ROOT + r'\.diag\il2cpp\libil2cpp.so'
ADDRS = ROOT + r'\.diag\il2cpp_dec\live2dchar_addrs.json'
IL_V = 0x3645180
IL_O = 0x3641180

raw = open(SO, 'rb').read()
md = Cs(CS_ARCH_X86, CS_MODE_64)


def fo(a):
    return IL_O + (a - IL_V)


def read_cstr(addr, maxlen=64):
    try:
        o = fo(addr)
        if o < 0 or o >= len(raw):
            return None
        s = raw[o:o + maxlen]
        e = s.find(b'\x00')
        if e <= 0:
            return None
        txt = s[:e]
        if all(32 <= b < 127 for b in txt):
            return txt.decode()
    except Exception:
        pass
    return None


j = json.load(io.open(ADDRS, encoding='utf-8'))
methods = [(v['name'], v['address'], v.get('size') or 64) for v in j.values()]
print(f'Live2dChar 方法: {len(methods)}')
print()

all_strs = []
total_ins = 0
for name, addr, size in sorted(methods, key=lambda x: x[1]):
    data = raw[fo(addr):fo(addr) + size]
    ins_list = list(md.disasm(data, addr))
    total_ins += len(ins_list)
    for ins in ins_list:
        if ins.mnemonic == 'lea' and 'rip' in ins.op_str:
            import re
            m = re.search(r'\[rip \+ (0x[0-9a-f]+)\]', ins.op_str)
            if not m:
                m = re.search(r'\[rip - (0x[0-9a-f]+)\]', ins.op_str)
                if not m:
                    continue
                off = -int(m.group(1), 16)
            else:
                off = int(m.group(1), 16)
            tgt = ins.address + ins.size + off
            s = read_cstr(tgt)
            if s:
                all_strs.append((name, hex(ins.address), s))

print(f'总指令 {total_ins}，引用到的字符串 {len(all_strs)} 条')
uniq = sorted(set(s for _, _, s in all_strs))
print(f'唯一字符串 {len(uniq)}:')
for s in uniq[:40]:
    print(f'  {s!r}')
print()

# 关键判据
KW = ('Param', 'param', 'screen', 'Screen', 'channel', 'Channel',
      'picture', 'Picture', 'tv', 'TV', 'display', 'Display')
hits = [(n, a, s) for n, a, s in all_strs if any(k in s for k in KW)]
print(f'=== 含 Param/screen/channel/picture/display 的字符串: {len(hits)} ===')
for n, a, s in hits:
    print(f'  [{n}] {a}: {s!r}')
if not hits:
    print('  ❌ 零命中 ⇒ Live2dChar 类方法体里**没有任何画面/参数相关字符串**')
print()

# 全库搜 "Param15" 字面量的引用
print('=== 全库搜 "Param15" 字符串字面量 ===')
needle = b'Param15\x00'
idx = 0
found = []
while True:
    i = raw.find(needle, idx)
    if i < 0:
        break
    found.append(i)
    idx = i + 1
print(f'  "Param15\\0" 在 so 里出现 {len(found)} 次')
for off in found[:6]:
    print(f'    fileoff=0x{off:x}')
if not found:
    print('  ⇒ 二进制里连 "Param15" 字面量都没有（参数名来自 metadata，不是硬编码）')
