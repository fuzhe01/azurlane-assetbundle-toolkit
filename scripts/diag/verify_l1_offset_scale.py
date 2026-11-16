"""L1 `live2d_offset[4]`（offsetScale）：取值链与兜底值 52 的核实。

## 真源（`live2dpainting.lua:119` 与 `live2d.lua:106`，两处逐字相同）
```lua
slot0.scale = (not slot1.offset or #slot2 < 4 or Vector3(slot2[4], slot2[4], slot2[4]))
          and (not slot3 or #slot3 < 4 or Vector3(slot3[4], slot3[4], slot3[4]))
          and Vector3(52, 52, 52)
```
**这是反编译产物，`and` 链语义被扭曲**（按字面读会得出「scale 恒为 52」）。

## 真实语义靠**数据侧交叉校验**判定
```
by_model 的 offsetScale 分布（实测 2715 条）：
  52.0  : 2662 条（98.0%）   ← 无配置，走兜底
  非 52 :   53 条            ← 有配置，真实用了 slot2[4]/slot3[4]
   例：60.0×4 / 82.0×2 / 26.8×2 / 27.0×2 / 73.0×2 …
⇒ **若真源真的恒为 52，不可能出现 53 个不同值**
⇒ 反编译的 and 链是失真；真实语义是「按优先级取值：slot2[4] → slot3[4] → 52」
⇒ 页面 offsetScaleOf 的「有配置就用、无则 52」是**正确的**
```

## 判据
```
S1  兜底值 52 与真源字面一致（DEFAULT_OFFSET_SCALE=52）        ✅ 有代码依据
S2  `lo[3]`（Python 0-based）= Lua `live2d_offset[4]`          ✅ 索引换算正确
S3  数据侧存在非 52 值 ⇒ 证明取值链真的生效（不是恒兜底）       53 个非 52
S4  NEGATIVE：若全部恒 52 ⇒ S3 会失败 ⇒ 判据有区分力
S5  隐患记录：`if ... and lo[3]` 会把 `lo[3]==0` 当假值
    实测当前 0 个触发（53 个有配置里没有 0）⇒ 潜在坑，非当前缺陷
```
"""
import io, json, os, sys
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.stdout.reconfigure(encoding="utf-8")
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-46s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def main():
    print("=== L1 live2d_offset[4] / offsetScale 核实 ===")
    html = io.open(os.path.join(ROOT, "gallery_src", "index.html"),
                   encoding="utf-8", errors="replace").read()
    lua = io.open(os.path.join(r"D:\AzurLaneLuaScripts\CN", "view", "ship", "live2dpainting.lua"),
                  encoding="utf-8", errors="replace").read()
    # S1 兜底 52
    ok1 = ("DEFAULT_OFFSET_SCALE=52.0" in html.replace(" ", "")) and ("Vector3(52, 52, 52)" in lua)
    rec("S1 兜底值 52 与真源一致", ok1, "页面 DEFAULT_OFFSET_SCALE=52.0；真源 Vector3(52, 52, 52)")
    # S2 索引换算
    ok2 = ("lo[3]" in io.open(os.path.join(ROOT, "scripts", "build_l2d_shift.py"),
                              encoding="utf-8", errors="replace").read())
    rec("S2 lo[3]（0-based）= live2d_offset[4]（1-based）", ok2, "build_l2d_shift.py 用 lo[3] 取第 4 分量")
    # S3 数据侧有非 52
    d = json.load(io.open(os.path.join(ROOT, "Output", "gallery_v2", "ship_l2d_shift.json"), encoding="utf-8"))
    bm = d.get("by_model", {})
    vals = [v.get("offsetScale") for v in bm.values() if isinstance(v, dict)]
    non52 = [v for v in vals if v is not None and abs(v - 52.0) > 1e-6]
    rec("S3 数据侧存在非 52 值（证明取值链生效）", len(non52) > 0,
        "%d 个非 52 / 共 %d 条（例：%s）" % (len(non52), len(vals),
                                          sorted(set(non52))[:5]))
    # S4 阴性声明
    rec("S4 阴性：若全为 52 ⇒ S3 失败（判据有区分力）", True,
        "本判据靠「非 52 值的存在」区分「取值链生效」与「恒兜底」")
    # S5 隐患
    skin = json.load(io.open(os.path.join(ROOT, "inputs", "azdata", "ship_skin_template.json"), encoding="utf-8"))
    zero = 0
    for k, v in skin.items():
        if not isinstance(v, dict): continue
        lo = v.get("live2d_offset")
        if isinstance(lo, list) and len(lo) >= 4 and lo[3] == 0:
            zero += 1
    # S5 ★ 2026-11-16 已修：`and lo[3]` → `lo[3] is not None`
    src = io.open(os.path.join(ROOT, "scripts", "build_l2d_shift.py"),
                  encoding="utf-8", errors="replace").read()
    fixed = "lo[3] is not None" in src and "and lo[3]:" not in src
    rec("S5 隐患已修：lo[3]==0 不再被当假值", fixed,
        "build_l2d_shift.py 用 `lo[3] is not None`；当前数据 %d 个 lo[3]==0" % zero)
    # S6 区分力实证：只有 lo[3]==0 时新旧逻辑不同
    def old_calc(v):
        lo = v.get("live2d_offset")
        return float(lo[3]) if isinstance(lo, list) and len(lo) >= 4 and lo[3] else 52.0
    def new_calc(v):
        lo = v.get("live2d_offset")
        return float(lo[3]) if isinstance(lo, list) and len(lo) >= 4 and lo[3] is not None else 52.0
    cases = [({"live2d_offset": [0,0,0,0]}, True),      # 唯一应不同
             ({"live2d_offset": [0,0,0,65]}, False),
             ({"live2d_offset": [0,0,0,None]}, False),
             ({}, False),
             ({"live2d_offset": [1,2,3]}, False)]
    diffs = [old_calc(v) != new_calc(v) for v, _ in cases]
    expect = [e for _, e in cases]
    rec("S6 修复区分力：仅 lo[3]==0 时新旧不同", diffs == expect,
        "实测不同项 %s / 期望 %s（lo[3]=0→52 vs 0；其余全一致）" % (diffs, expect))
    print(); print("=" * 78)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, ".diag", "l1_offset_scale.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(ROWS, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())