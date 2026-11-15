"""L2「每帧写入源」判据：用 __l2ExecDump() 读产品自己的本帧写入名单。

## 为什么这个判据有区分力（对比第 61 轮被否决的那个）
```
否决版：读参数「值是否恒定」⇒ 无法区分「没写」与「写死成固定值」
本版  ：读 __l2ExecDump()（= paramExec.getLast()，快照的是本帧 cells 的 key）
        ⇒ 直接回答「这一帧页面写不写这个参数」，与值无关
```

## 判据（阳性/阴性都必须有）
```
X1  阳性：ParamAngleX 在写入名单里（视线每帧写，prio=17）—— 证明探针能读到名单
X2  阳性：Param26 在写入名单里（_reactVals 每帧写，prio=16）
X3  阴性：一个随机不存在的参数名不在名单里（证明不是恒返回全集）
X4  值独立性：名单里的参数 val 可以恒为 0，但仍算「被写」
    ⇒ 这正是第 61 轮否决版的盲区，本判据能区分
```

## 已知口径缺口（如实记录，不修产品）
```
仓库里「不需重申 = 171 行」的口径只按 at.type ∉ {2,5,7,8,10,13,14,15} 且 offset 为空判定，
**没有计入**这四类每帧写入源：视线(17) / gyro(14) / react_pos(16) / 口型(18)。
⇒ 171 行里有一部分（如 shi_2 的 13 个）其实每帧都被写。
   它们「不该被重申」的本意仍成立（这些写入不是 drag 的目标值重申），
   但「不需重申」这个词会让人误解成「完全不写」。
```
"""
import io, json, os, sys, time
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import cdp_helper
BASE = os.environ.get("GALLERY_BASE", "http://127.0.0.1:8778/gallery_v2")
SHIP = os.environ.get("SHIP", "shi_2")
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-42s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def dump(pg):
    r = pg.ev("""(()=>{try{const s=window.__l2ExecDump?window.__l2ExecDump():null;
      return s?JSON.stringify(s):'null';}catch(e){return String(e)}})()""")
    return json.loads(r) if r and r.startswith("{") else None
def main():
    print("=== L2 每帧写入源判据（__l2ExecDump）===")
    pg = cdp_helper.open_page(BASE + "?ship=" + SHIP, win=(1200, 900), tag="dumpj")
    try:
        for _ in range(40):
            time.sleep(0.8)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == "y":
                time.sleep(2.5); break
        else:
            rec("ready", None, "not-ready"); return 1
        d = dump(pg)
        if not d:
            rec("X0 名单可读", None, "null"); return 1
        keys = list(d.keys())
        rec("X0 名单可读", len(keys) > 0, "%d 个参数：%s" % (len(keys), keys[:8]))
        rec("X1 阳性: ParamAngleX 在名单（视线 prio=17）",
            "ParamAngleX" in d,
            "val=%s prio=%s" % ((d.get("ParamAngleX") or {}).get("val"),
                                (d.get("ParamAngleX") or {}).get("prio")))
        rec("X2 阳性: Param26 在名单（react prio=16）",
            "Param26" in d,
            "val=%s prio=%s" % ((d.get("Param26") or {}).get("val"),
                                (d.get("Param26") or {}).get("prio")))
        ghost = "ParamZZZ_NotExist_999"
        rec("X3 阴性: 不存在的参数不在名单", ghost not in d,
            "%s 不在名单（证明不是恒返回全集）" % ghost)
        # X4：名单里存在 val==0 但确实被写的参数 ⇒ 值恒定 != 没写
        zeros = [k for k, v in d.items() if isinstance(v, dict) and v.get("val") == 0]
        rec("X4 值独立性: 存在 val=0 但仍在写入名单", len(zeros) > 0,
            "%d 个参数 val=0 却仍在名单（第61轮否决版的盲区）" % len(zeros))
    finally:
        try: pg.close()
        except Exception: pass
    print(); print("=" * 74)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, ".diag", "l2_write_list.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(ROWS, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())