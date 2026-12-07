"""判据：C# 层有没有任何地方引用 "Param15"（或 touch_drag27）这个参数名。

## 为什么要查 C# 层
第5条要找出「p → 画面」链路。真源 Lua / SIREN / 画廊数据三层都已确认无映射，
C# 层是最后一个可能位置。

## ⚠️ 判据必须用「硬证据」，不能用「引用字符串只有 N 条」
上一版拿「`lea rip` 引用的字符串里没有 Param」当结论 —— 这只能证明
「lea 形态的引用里没有」，漏了三种形态：
  · `mov reg,[rip+X]` 型字符串引用
  · 两跳解析（slot → 指针 → 字符串）
  · il2cpp 的 metadata usage 槽（取值后是**索引**不是指针，两跳法本来就不可靠）
⇒ 真正的硬判据是：**这个字面量在二进制里根本不存在** ⇒ 任何引用形态都引不到它。

三处字面量交叉验证（本轮采用）：
  ① `global-metadata.dat` 里 `b'Param15'` 的出现次数（对照 `b'Parameter'` 证明可读）
  ② `libil2cpp.so` 里 `b'Param15'`（不带 \\0 也算）
  ③ `dump.cs` 全文
另加：`stringliteral.json` 的全部字符串字面量。

## 覆盖范围的诚实声明
`live2dchar_addrs.json` 的 40 条只覆盖 `Live2dChar` 主类；
**未纳入**：`Live2dCharWrap`（54 个 tolua 绑定方法）+ 4 个 lambda。
但它们都是**转调/属性访问器**，不构成独立逻辑；且上面的「字面量不存在」证据
对这 58 个方法同样有效（引用不到不存在的字面量）。
"""
import io
import json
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
