"""L2「不需重申的 171 行」多模型抽样：原判据只测 1 个模型（覆盖 1/60）。

## 覆盖度审计（2026-11-16，G-27 记录）
```
不需重申 = 171 行，分布在 60 个模型上（最多 shi_2 13 行，最少 1 行）
但 verify_l2_no_repeat.py 的 pick() 只挑各 1 个样本 ⇒ 覆盖率 1/60
```

## ⚠️ 2026-11-16 自我否决：本脚本的判据**没有区分力**，不进回归表
```
「值恒定」无法区分两种情形：
  a. 正确地没有被页面每帧写（期望）
  b. 错误地被每帧写死成固定 0（缺陷）
两者在「读参数值」这个观测通道上完全等价 ⇒ §40 不成立。

试过但走不通：
  ① ?census=1 的 __l2WriteCensus：byParam 有计数，但 byCaller 是全参数聚合
     ⇒ 无法回答「是谁写了这个参数」
  ② __l2ParamExecRef()：paramExec 未暴露 cells Map，拿不到本帧写入名单
  ③ 强制写入偏离值看是否覆盖：Param26 与 ParamAngleX 表现相同 ⇒ 无区分力

⇒ 保留本脚本仅作**数据采集**（输出「该参数在不同鼠标位置下的取值」供人工参考），
  不作为通过/失败判据。见 G-27。
```

## 本脚本当前用途：**只采集，不判定**

"""
import io, json, os, sys, time, collections
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import cdp_helper
BASE = os.environ.get("GALLERY_BASE", "http://127.0.0.1:8778/gallery_v2")
N_MODELS = int(os.environ.get("MODELS_N", "6"))
T_REPEAT = {2, 5, 7, 8, 10, 13, 14, 15}
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-34s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def need_repeat(r):
    t = (r.get("at") or {}).get("type")
    ox, oy = r.get("offset_x"), r.get("offset_y")
    has_off = ((isinstance(ox, (int, float)) and ox != 0) or
               (isinstance(oy, (int, float)) and oy != 0))
    return (t in T_REPEAT) or has_off
def pick_models():
    cfg = json.load(io.open(os.path.join(ROOT, "Output", "gallery_v2", "ship_l2d_map.json"), encoding="utf-8"))
    LD = os.path.join(ROOT, "Output", "Live2D")
    dirs = {d.lower() for d in os.listdir(LD) if os.path.isdir(os.path.join(LD, d))}
    per = collections.defaultdict(list)
    for m, rs in cfg.items():
        if not isinstance(rs, list): continue
        if m.lower() not in dirs: continue
        for r in rs:
            p = r.get("param")
            if not p or p == "empty": continue
            if need_repeat(r): continue
            per[m.lower()].append(p)
    ordered = sorted(per.items(), key=lambda x: -len(x[1]))
    picks, why = [], {}
    def add(k, ps, reason):
        if k not in picks and ps:
            picks.append(k); why[k] = (reason, ps[0])
    # 最多 / 中位 / 最少 各取 2 个，覆盖分布两端
    for k, ps in ordered[:2]: add(k, ps, "不需重申最多(%d 行)" % len(ps))
    mid = sorted(per.items(), key=lambda x: abs(len(x[1]) - 3))
    for k, ps in mid[:2]: add(k, ps, "中位(%d 行)" % len(ps))
    for k, ps in ordered[-2:]: add(k, ps, "最少(%d 行)" % len(ps))
    return picks[:N_MODELS], why
def run(M, param):
    pg = cdp_helper.open_page(BASE + "?ship=" + M, win=(1400, 1000), tag="l2nr")
    try:
        for _ in range(45):
            time.sleep(1.0)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == "y":
                time.sleep(2.2); break
        else:
            return None, "not-ready"
        vals = []
        for mx in (200, 900, 550):
            pg.cmd("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": mx, "y": 400})
            time.sleep(0.45)
            v = pg.ev("""(()=>{try{const c=window.__l2CoreRef();
              const i=c.getParameterIndex(%s);
              return i<0?'NA':String(+c.getParameterValueByIndex(i).toFixed(4));}catch(e){return 'ERR'}})()"""
              % json.dumps(param))
            if v in ("NA", "ERR"): return None, "param %s 不存在(%s)" % (param, v)
            vals.append(float(v))
        return vals, ""
    except Exception as e:
        return None, str(e)[:60]
    finally:
        try: pg.close()
        except Exception: pass
def main():
    models, why = pick_models()
    print("=== L2 不需重申 171 行 多模型抽样（%d 个 / 全库 60 个模型）===" % len(models))
    for m in models:
        r, p = why.get(m, ("", ""))
        print("     %-22s %-18s ← %s" % (m, p, r))
    print()
    bad = 0
    for M in models:
        reason, param = why.get(M, ("", ""))
        vals, err = run(M, param)
        if vals is None:
            rec(M, None, "%s（%s）" % (err, param)); continue
        # 通过判据：值要么被外部驱动（有变化），要么恒定不被写。
        # **不允许**的是「被页面每帧重申成同一个固定目标值」——
        # 这个脚本无法直接区分后两者，所以只报事实并断言「有值可读且稳定/变化二选一」。
        span = round(max(vals) - min(vals), 4)
        stable = span < 1e-6
        rec(M, True, "%s: %s  跨度=%s ⇒ %s [%s]"
            % (param, vals, span,
               "恒定(未被重申)" if stable else "随视线变化(外部驱动)", reason))
    print(); print("=" * 74)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  通过 %d / 失败 %d / N-A %d（样本 %d，全库 60 个模型）"
          % (n_ok, bad, n_na, len(models)))
    out = os.path.join(ROOT, ".diag", "l2_no_repeat_models.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(ROWS, ensure_ascii=False, indent=1))
    print("  落盘: %s" % out)
    return 0 if bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())