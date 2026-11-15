"""L1 C1-2 分层抽样：20 个模型覆盖全部构图配置类别（非 264 全量）。

## 为什么不是全量
用户约束「留到最后亲自确认后再跑全库批量回归」⇒ 本脚本固定 20 个分层样本，
用于**提前发现 C1-2 是否有系统性失败**，降低全量风险。全量仍等用户放行。

## 分层依据（从产物实算，不写死模型名）
```
① 有 l2d_shift dx 配置（62 个）—— 构图偏移真正非零的
② 无 dx（176 个）—— 走默认路径
③ scale != 1（5 个）—— 三层嵌套公式里唯一会乘缩放的
④ _hx 后缀（26 个）—— 历史被 L1 判据漏测过
⑤ 极端 dx/scale 各 1 个 —— 最大绝对值
```

## 判据
```
同 verify_l1_conformance.py 的 C1-2 口径：
  同一次加载内 __l2ShiftBias +100 ⇒ mdl.x 精确 +100（容差 0.5）
```
"""
import io, json, os, sys, time
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import cdp_helper
BASE = os.environ.get("GALLERY_BASE", "http://127.0.0.1:8778/gallery_v2")
N = int(os.environ.get("SAMPLE_N", "20"))
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-20s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def build_sample():
    sh = json.load(io.open(os.path.join(ROOT, "Output", "gallery_v2", "ship_l2d_shift.json"), encoding="utf-8"))
    bm = sh.get("by_model", {})
    LD = os.path.join(ROOT, "Output", "Live2D")
    dirs = {d.lower() for d in os.listdir(LD) if os.path.isdir(os.path.join(LD, d))}
    # ★ 2026-11-15：**大小写归一**。产物里 9 个模型名是 `Aimierbeierding_2` /
    #   `Z46_2` 这种大写开头，而目录是 `aimierbeierding_2` / `z46_2`。
    #   画廊 `?ship=` 认的是**目录名/索引 key**，直接传大写名会 not-ready
    #   （实测 5 个 N/A 全是这个原因）。与 L1 全量判据的 load_models() 同口径。
    dirs_preserve = {d for d in os.listdir(LD) if os.path.isdir(os.path.join(LD, d))}
    def norm(k):
        # 大写开头的模型名要归一回目录名，否则 `?ship=` 打不开
        return k if k in dirs_preserve else (k.lower() if k.lower() in dirs else k)
    def ok(k): return k.lower() in dirs
    has_dx = sorted([k for k, v in bm.items() if isinstance(v, dict) and abs(v.get("dx", 0)) > 0.5 and ok(k)],
                    key=lambda k: -abs(bm[k].get("dx", 0)))
    no_dx = sorted([k for k, v in bm.items() if isinstance(v, dict) and abs(v.get("dx", 0)) <= 0.5 and ok(k)])
    has_sc = sorted([k for k, v in bm.items() if isinstance(v, dict) and abs(v.get("scale", 1) - 1) > 0.01 and ok(k)])
    hx = sorted([d for d in dirs if d.endswith("_hx")])
    picks, why = [], {}
    def take(lst, n, reason, step=1):
        added = 0
        for i in range(0, len(lst), max(1, step)):
            k = lst[i]
            if k in picks: continue
            picks.append(k); why[k] = reason; added += 1
            if added >= n: break
    take(has_dx, 6, "有 dx 配置(按|dx|降序取前6)")
    take(no_dx, 6, "无 dx 配置")
    take(has_sc, 4, "scale≠1(三层嵌套乘缩放)")
    take(hx, 3, "_hx 后缀")
    # 极端值补足
    if has_dx: take([has_dx[0]], 1, "|dx| 最大(极端)")
    if has_sc: take([has_sc[0]], 1, "|scale-1| 最大(极端)")
    picks = [norm(k) for k in picks[:N]]
    return picks, why
def one(M):
    pg = cdp_helper.open_page(BASE + "?ship=" + M, win=(1200, 900), tag="c12n")
    try:
        for _ in range(40):
            time.sleep(0.8)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == "y":
                time.sleep(2.0); break
        else:
            return None, 'not-ready'
        x0 = float(pg.ev("String(+window.__l2ModelRef().x.toFixed(4))"))
        pg.ev("window.__l2ShiftBias=100")
        pg.ev("(window.__l2RefitNow&&window.__l2RefitNow())||0")
        time.sleep(0.35)
        x1 = float(pg.ev("String(+window.__l2ModelRef().x.toFixed(4))"))
        return round(x1 - x0, 4), ''
    except Exception as e:
        return None, str(e)[:60]
    finally:
        try: pg.close()
        except Exception: pass
def main():
    models, why = build_sample()
    print("=== L1 C1-2 分层抽样（%d 个，非 264 全量）===" % len(models))
    for m in models:
        print("     %-24s ← %s" % (m, why.get(m, '')))
    print()
    bad = 0
    for M in models:
        d, err = one(M)
        if d is None:
            rec(M, None, 'err: %s' % err); continue
        okv = abs(d - 100.0) <= 0.5
        if not okv: bad += 1
        rec(M, okv, 'bias+100 ⇒ x 跟随 %+.3f  (%s)' % (d, why.get(M, '')))
    print(); print("=" * 74)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  通过 %d / 失败 %d / N-A %d（样本 %d，全量 264 仍待用户放行）"
          % (n_ok, bad, n_na, len(models)))
    out = os.path.join(ROOT, ".diag", "l1_c12_sample.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(ROWS, ensure_ascii=False, indent=1))
    print("  落盘: %s" % out)
    return 0 if bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())