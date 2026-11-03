# -*- coding: utf-8 -*-
"""l2d_moc3_group_context.py — 定位 moc3 里 "AngleX" 出现处的上下文（只读）。

上一版发现：
  · moc3 里 `AngleX/Y/Z` 各出现 **2 次**，但 `EyeBlink`/`LipSync`/`Group` **0 次**
  · 当前产物的 EyeBlink/LipSync 是 `fix_model3.py` **硬编码加的**

本脚本：把 "AngleX" 前后各 200 字节 dump 出来，看它到底是什么结构
（组名表？参数名？还是别的）。
"""
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LIVE2D = os.path.join(ROOT, "Output", "Live2D")


def main():
    ship = sys.argv[1] if len(sys.argv) > 1 else "ougen_8"
    p = os.path.join(LIVE2D, ship, ship + ".moc3")
    if not os.path.isfile(p):
        print(f"!! 无 {p}")
        return 2
    with open(p, "rb") as f:
        buf = f.read()

    if buf[:4] != b"MOC3":
        print("!! 不是 MOC3")
        return 2

    print("=" * 84)
    print(f"{ship}.moc3 头部 32 字节（hex）")
    print("=" * 84)
    print("  " + " ".join(f"{b:02x}" for b in buf[:32]))
    print("  文本: " + repr(buf[:32]))

    # 正确解析：MOC3 ver5 格式
    # magic(4) version(1) endian(1) size(8) -> 之后是 section offset 表
    import struct
    ver = buf[4]
    endian = buf[5]
    be = (endian == 0)
    fmt_q = ">q" if be else "<q"
    fmt_i = ">i" if be else "<i"
    size = struct.unpack(fmt_q, buf[6:14])[0]
    print(f"\n  version={ver} endian={endian} size={size} (文件实际 {len(buf)})")

    # section offset 从 14 开始，每 4 字节一个（ver5 是 int32）
    off = 14
    secs = []
    while off + 4 <= len(buf):
        o = struct.unpack(fmt_i, buf[off:off + 4])[0]
        if o == 0:
            secs.append(None)
            off += 4
            if len(secs) > 40:
                break
            continue
        if o < 16 or o >= len(buf):
            break
        z = struct.unpack(fmt_i, buf[o:o + 4])[0]
        s = struct.unpack(fmt_i, buf[o + 4:o + 8])[0]
        secs.append((o, s, z))
        off += 4
        if len(secs) > 40:
            break

    print(f"\n  解析到 {len(secs)} 个 section：")
    for i, s in enumerate(secs):
        if s is None:
            print(f"    [{i:>2}] (空)")
        else:
            print(f"    [{i:>2}] offset={s[0]:<10} size={s[1]:<10} zeros={s[2]}")

    # 找 AngleX 的上下文
    print("\n" + "=" * 84)
    print('"AngleX" 出现处的上下文')
    print("=" * 84)
    for m in re.finditer(b"AngleX", buf):
        st = max(0, m.start() - 120)
        en = min(len(buf), m.start() + 120)
        chunk = buf[st:en]
        txt = chunk.decode("latin-1", "ignore")
        # 只保留可打印
        printable = "".join(c if 32 <= ord(c) < 127 else "." for c in txt)
        print(f"\n  位置 {m.start()}（距文件头 {m.start()}，距尾部 -{len(buf)-m.start()}）")
        print(f"    可打印: {printable}")
        # 找附近连续可打印串
        strs = re.findall(rb"[ -~]{3,60}", chunk)
        print(f"    附近字符串: {[s.decode('latin-1') for s in strs[:10]]}")

    # 判断 AngleX 是否在某个 section 内
    print("\n" + "=" * 84)
    print("判定：AngleX 属于哪个 section")
    print("=" * 84)
    for m in re.finditer(b"AngleX", buf):
        pos = m.start()
        for i, s in enumerate(secs):
            if s is None:
                continue
            o, sz, _z = s
            if o <= pos < o + sz:
                print(f"  位置 {pos} 在 section[{i}] 内 "
                      f"(offset={o} size={sz}，相对偏移 {pos - o})")
                break
        else:
            print(f"  位置 {pos} **不在**任何已解析 section 内")

    return 0


if __name__ == "__main__":
    sys.exit(main())