# -*- coding: utf-8 -*-
"""l2d_moc3_groups.py — 检查 moc3 二进制里是否含 Groups 分组信息（只读）。

背景：
  源包里**没有** model3.json 原始文件（只有 physics3 一个 TextAsset）；
  `CubismModel` 组件只有 `_moc` 字段，没有 Group 字段。
  ⇒ 当前产物的 `Groups`（AngleX/Y/Z + EyeBlink + LipSync）是**硬编码生成的**。

要回答：「分组信息能不能从 moc3 里提出来？」
moc3 二进制结构（Cubism 官方）：
  - 头部有 section 偏移表
  - 每个 section 有 size + offset
  已知 section 序号（Cubism 3/4）：
    0 参数名表  1 参数 min  2 参数 max  3 参数 default
    4 部件名表  5 部件 parent  6 部件 opacity
    ...
  若存在 **「参数组名表」**（param group names + group→param index map），
  则 Groups 可提取；否则只能硬编码。

判据：
  A 解析 moc3 section 表，输出每个 section 的 offset/size
  B 在字符串池里搜「AngleX / EyeBlink / LipSync / Group」等关键词
  C 若找到组名，尝试解析「组 → 参数列表」的映射
"""
import os
import re
import struct
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LIVE2D = os.path.join(ROOT, "Output", "Live2D")
BUNDLES = os.path.join(ROOT, "files", "AssetBundles", "live2d")


def find_moc3(ship):
    """优先产物，其次源包 TextAsset / MonoBehaviour bytes。"""
    p = os.path.join(LIVE2D, ship, ship + ".moc3")
    if os.path.isfile(p):
        with open(p, "rb") as f:
            return f.read(), "产物"
    return None, None


def parse_header(buf):
    """解析 moc3 头部 section 表。"""
    if buf[:4] != b"MOC3":
        return None
    ver = buf[4]
    size = len(buf)
    # Cubism 3.3+/4.x 头部：magic(4) ver(1) endian(1) size(8) sectionCount(4)
    # 然后每个 section 8 字节（offset 大端/小端依 endian）
    endian = buf[5]
    be = (endian == 0)   # 0=big, 1=little（实测多为 0）
    off = 6
    total = struct.unpack(">q" if be else "<q", buf[off:off + 8])[0]
    off += 8
    cnt = struct.unpack(">i" if be else "<i", buf[off:off + 4])[0]
    off += 4
    secs = []
    for i in range(cnt):
        o = struct.unpack(">i" if be else "<i", buf[off:off + 4])[0]
        off += 4
        if o == 0:
            secs.append(None)
            continue
        zeros = struct.unpack(">i" if be else "<i", buf[o:o + 4])[0]
        sz = struct.unpack(">i" if be else "<i", buf[o + 4:o + 8])[0]
        secs.append((o, sz))
    return {"ver": ver, "endian": endian, "declaredSize": total,
            "realSize": size, "sectionCount": cnt, "sections": secs}


def main():
    ships = sys.argv[1:] or ["ougen_8"]
    for ship in ships:
        buf, src = find_moc3(ship)
        if not buf:
            print(f"!! {ship}: 找不到 moc3")
            continue
        print("=" * 84)
        print(f"{ship} — moc3 来源={src} 大小={len(buf)}")
        print("=" * 84)
        h = parse_header(buf)
        if not h:
            print("  !! 不是 MOC3 格式")
            continue
        print(f"  version={h['ver']} endian={h['endian']} "
              f"declaredSize={h['declaredSize']} realSize={h['realSize']} "
              f"sectionCount={h['sectionCount']}")

        print(f"\n  section 表（共 {h['sectionCount']} 项）:")
        known = {
            0: "参数名表", 1: "参数 min", 2: "参数 max", 3: "参数 default",
            4: "部件名表", 5: "部件 parent", 6: "部件 opacity",
            7: "drawable 名", 8: "drawable 父部件", 9: "drawable 顶点",
            10: "drawable 索引", 11: "drawable 权重", 12: "keyform 位置",
            13: "keyform 颜色", 14: "keyform 位置名", 15: "keyform 绑定",
            16: "keyform 绑定源", 17: "keyform 目标", 18: "keyform 目标2",
            19: "artmesh 顶点名", 20: "artmesh 顶点位置",
            21: "参数名(扩展)", 22: "部件名(扩展)",
            23: "**参数组名**", 24: "**参数组列表**",
            25: "**部件组名**", 26: "**部件组列表**",
        }
        for i, s in enumerate(h["sections"]):
            label = known.get(i, "")
            if s is None:
                print(f"    [{i:>2}] (空)")
            else:
                print(f"    [{i:>2}] offset={s[0]:<8} size={s[1]:<8}  {label}")

        # 关键：在整份二进制里搜组名关键词
        print("\n" + "=" * 84)
        print("在 moc3 里搜组名关键词")
        print("=" * 84)
        tail = buf.decode("latin-1", "ignore")
        kws = ["AngleX", "AngleY", "AngleZ", "EyeBlink", "LipSync",
               "Group", "ParamAngleX", "ParamEyeLOpen", "ParamMouthOpenY"]
        for kw in kws:
            n = tail.count(kw)
            print(f"  {kw:<16}{n} 次")

        # 若 section 23/24 存在，就是分组真源
        print("\n" + "=" * 84)
        print("判定")
        print("=" * 84)
        has_group_sec = any(h["sections"][i] for i in (23, 24, 25, 26)
                            if i < len(h["sections"]))
        if has_group_sec:
            print("  ✅ moc3 里有「参数组/部件组」section（23~26）⇒ **分组可提取**")
        else:
            print("  ❌ moc3 里**没有**参数组/部件组 section")
            if tail.count("EyeBlink") or tail.count("AngleX"):
                print("     但字符串池里出现了组名 ⇒ 可能在别的 section，需进一步定位")
            else:
                print("     字符串池里也没有组名 ⇒ **游戏数据里根本不含分组**")
                print("     ⇒ 当前产物的 Groups 只能是**硬编码约定**（Cubism 标准语义）")
                print("       AngleX/Y/Z = ParamAngleX/Y/Z，EyeBlink = ParamEyeLOpen/ROpen，")
                print("       LipSync = ParamMouthOpenY —— 这三组是 Cubism 通用约定，不依赖模型")
    return 0


if __name__ == "__main__":
    sys.exit(main())