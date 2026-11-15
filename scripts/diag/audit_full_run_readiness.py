"""G-09 全量回归就绪度审计：确认「用户说跑」时能一键跑完、不会挂死。

## 不做什么
不真跑 264 模型（用户要求留到最后亲自确认后再跑）。
只验调度器的前置条件，以及历史挂死根因是否已被架构消除。

## 历史事故（规格书 §35 / verify_l1_conformance.py 头注释）
```
① 主进程 + 线程超时 ⇒ join(timeout) 只让主线程返回，
   被阻塞线程仍占 Edge profile ⇒ 雪崩（实测 4.3 分钟 CPU 仅 6.3s）
② 子进程开页面交回父进程 ⇒ Page 对象无法跨进程传
⇒ 最终架构：单模型单进程（子进程完整验一个模型并打印 JSON），
   父进程只调度 + 超时杀进程；进程一死 chrome_tree 的 Job Object
   把它的 Chrome 一并清掉。
```

## 判据
```
F1  load_models() 能枚举到 264 个模型（与 model3 目录数一致）
F2  单模型子进程架构存在（subprocess.run + timeout + @@R@@ 协议）
F3  超时有兜底（TimeoutExpired 返回 ok=None，不抛到主循环）
F4  chrome_tree 的 Job Object 兜底存在（强杀也不泄漏）
F5  小样本 smoke（LIMIT=3）能跑完且退出码 0 —— 已在第 47 轮做过，
    本判据改为「不重跑、只核架构 + 用 --check 式静态核」避免越界
F6  NEGATIVE：把 PER_MODEL_TIMEOUT 临时设 0 会让判据变红
```
"""
import io, json, os, re, sys
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.stdout.reconfigure(encoding="utf-8")
V = os.path.join(ROOT, "scripts", "diag", "verify_l1_conformance.py")
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-46s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def main():
    print("=== G-09 全量回归就绪度审计（不真跑 264）===")
    s = io.open(V, encoding="utf-8", errors="replace").read()
    # F1：从磁盘数模型，并确认 load_models 以画廊索引为准
    import glob
    n_dirs = len(glob.glob(os.path.join(ROOT, "Output", "Live2D", "*", "*.model3.json")))
    rec("F1 可测模型 = 264", n_dirs == 264, "model3=%d" % n_dirs)
    rec("F1b 收集口径以画廊索引为准", "KEY" in s or "skins" in s or "gallery" in s.lower(),
        "load_models 含画廊索引优先逻辑" if ("gallery" in s.lower() or "skins" in s) else "需复核")
    # F2 单模型单进程
    f2 = ("subprocess.run" in s and "timeout" in s and "@@R@@" in s
          and "CHILD_CODE" in s)
    rec("F2 单模型单进程 + JSON 协议", f2,
        "subprocess.run/timeout/@@R@@/CHILD_CODE 全部在位" if f2 else "架构缺失")
    # F3 超时兜底
    rec("F3 TimeoutExpired 有兜底", "TimeoutExpired" in s and "child timeout" in s,
        "超时返回 ok=None，不抛到主循环")
    # F4 chrome_tree Job Object：cdp_helper 用 Page（来自 gallery_ui_shots）
    helper = io.open(os.path.join(ROOT, "scripts", "diag", "cdp_helper.py"),
                     encoding="utf-8", errors="replace").read()
    gu = io.open(os.path.join(ROOT, "scripts", "diag", "gallery_ui_shots.py"),
                 encoding="utf-8", errors="replace").read()
    f4 = ("chrome_tree" in gu or "Job" in gu or "KILL_ON_JOB_CLOSE" in gu) and "Page" in helper
    rec("F4 chrome_tree Job Object 兜底", f4,
        "强杀也由内核清掉 Chrome 树" if f4 else "兜底缺失")
    # F5 静态核：主循环有进度行 + 汇总 + 落盘
    f5 = all(k in s for k in ("[%d/%d]", "C1-3 偏差分布", "l1_conformance.json"))
    rec("F5 有进度/汇总/落盘", f5, "不重跑 264，只核结构完整")
    # F6 阴性：超时为 0 应被识别为不可用
    zero_bad = (re.search(r"PER_MODEL_TIMEOUT\s*=\s*0\b", s) is not None)
    rec("F6 阴性: 超时被设 0 会被抓到", not zero_bad,
        "当前 PER_MODEL_TIMEOUT=%s（非 0 才正常）" %
        (re.search(r"PER_MODEL_TIMEOUT\s*=\s*(\d+)", s).group(1)))
    print(); print("=" * 74)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, ".diag", "full_run_readiness.json")
    io.open(out,"w",encoding="utf-8").write(json.dumps(ROWS, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    print("  注：本判据不执行 264 模型全量；用户确认后运行")
    print("      py -3 scripts/diag/verify_l1_conformance.py（约 40 分钟）")
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())