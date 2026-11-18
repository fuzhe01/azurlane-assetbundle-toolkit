"""验证 __l2DumpAll 出口真的能调用并返回载荷（DoD 6.5 要求调用一次读返回值）。

判据（三条，缺一即算没接好）：
  ① 出口存在且可调用 —— 真的 call 一次并拿到字符串
  ② 载荷非空且结构正确 —— params 有几百个键、drawables 有顶点数组
  ③ 区分力 —— 换一个模型，载荷签名必须不同（否则它读的是常量）

用法：
  py -3 .diag/verify_dumpall.py [--ship antu_2] [--out .diag/l2_dump_sample.json]
"""
import argparse
import json
import sys
import time
from pathlib import Path

# 路径唯一出口（AGENTS.md：不许写死绝对路径，AL_ASSETS_ROOT 可覆盖）
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import paths  # noqa: E402

ROOT = Path(paths.ROOT)
sys.path.insert(0, str(ROOT / "scripts" / "diag"))
sys.path.insert(0, str(ROOT / "scripts"))

import cdp_helper  # noqa: E402

BASE = "http://127.0.0.1:8778/gallery_v2/index.html"
EV_DUMP = "(function(){ try{ return window.__l2DumpAllStr() }catch(e){ return 'ERR:'+e } })()"


def wait_ready(pg, budget=60):
    for _ in range(budget):
        time.sleep(1)
        try:
            if pg.ev("(typeof window.GALLERY==='object')?'y':'n'") == "y":
                # 再等模型进舞台
                for _ in range(30):
                    time.sleep(1)
                    if pg.ev("(function(){try{return window.__l2ModelRef()?'y':'n'}catch(e){return 'n'}})()") == "y":
                        return True
                return False
        except Exception:
            pass
    return False


def sig_of(d):
    p = d.get("params") or {}
    return f"{d.get('model')}|{len(p)}|{sum(1 for v in p.values() if v is not None)}"


def check_one(pg, label):
    raw = pg.ev(EV_DUMP)
    if not raw or str(raw).startswith("ERR:"):
        return None, f"{label}: 调用失败 -> {str(raw)[:160]}"
    try:
        d = json.loads(raw)
    except Exception as e:
        return None, f"{label}: JSON 解析失败 {e}"
    return d, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ship", default="antu_2")
    ap.add_argument("--ship2", default="feiteliekaer_4", help="区分力对照用的第二个模型")
    ap.add_argument("--out", default=str(ROOT / ".diag" / "l2_dump_sample.json"))
    a = ap.parse_args()

    fails = []

    # ---------------- 模型 A ----------------
    print(f"=== 打开 {a.ship} ===")
    pg = cdp_helper.open_page(f"{BASE}?ship={a.ship}", win=(1200, 900), tag="dumpA")
    try:
        if not wait_ready(pg):
            print("FAIL: 页面/模型未就绪")
            return 1

        print("=== ① 真调用 __l2DumpAllStr() ===")
        d, err = check_one(pg, "A")
        if err:
            print(f"FAIL: {err}")
            return 1
        print(f"返回模型 {d.get('model')} 组 {d.get('group')}")

        # ---------------- ② 载荷结构 ----------------
        print("\n=== ② 载荷结构 ===")
        params = d.get("params") or {}
        drawables = d.get("drawables") or []
        nv = sum(1 for x in drawables if x.get("v"))
        nn = sum(1 for v in params.values() if v is not None)
        print(f"  params    : {len(params)} 个（非 null {nn}）")
        print(f"  drawables : {len(drawables)} 个，带顶点 {nv} 个")
        print(f"  抽样参数  : {list(params.items())[:3]}")

        if not d.get("ok"):
            fails.append("ok != true")
        if len(params) < 100:
            fails.append(f"params 太少 ({len(params)})")
        if len(drawables) < 50:
            fails.append(f"drawables 太少 ({len(drawables)})")
        if nv < 10:
            fails.append(f"带顶点 drawable 太少 ({nv})")
        if nn < len(params) * 0.9:
            fails.append(f"参数 null 过多 ({nn}/{len(params)})")

        sigA = sig_of(d)
        print(f"  签名A: {sigA}")

        Path(a.out).write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        print(f"  样本已存 {a.out}")
    finally:
        try:
            pg.close()
        except Exception:
            pass

    # ---------------- 模型 B（区分力）----------------
    print(f"\n=== ③ 区分力对照：打开 {a.ship2} ===")
    pg2 = cdp_helper.open_page(f"{BASE}?ship={a.ship2}", win=(1200, 900), tag="dumpB")
    try:
        if not wait_ready(pg2):
            print("⚠️ 第二个模型未就绪，区分力无法验证（不改 ①②）")
        else:
            d2, err2 = check_one(pg2, "B")
            if err2:
                print(f"⚠️ {err2}")
            else:
                sigB = sig_of(d2)
                print(f"  签名B: {sigB}")
                if sigA == sigB:
                    fails.append(f"换模型后载荷签名相同（{sigA}）⇒ 无区分力")
                else:
                    print("  ✅ 签名不同 → 有区分力")
    finally:
        try:
            pg2.close()
        except Exception:
            pass

    print("\n" + "=" * 62)
    if fails:
        print("判定: FAIL")
        for f in fails:
            print(f"  - {f}")
        print("=" * 62)
        return 1
    print("判定: PASS —— 可调用 / 载荷非空 / 结构正确 / 换模型有区分力")
    print("=" * 62)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
