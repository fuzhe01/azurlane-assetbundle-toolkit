# -*- coding: utf-8 -*-
"""l2d_p352_follow_ab.py — 验证「Param352 跟随丝袜状态」是否可行（只读，CDP）。

上一轮已证：
  · `Param352`（中文名「L2D on」）驱动 **62 个件**，含 `Part142 小腿`、`Part164 裸足`、
    `Part158/163/167 脚跟`、`Ribbon 丝带`
  · 它只在 `touch_drag1/2/3` 里被写成**定值 1**，`idle` 里是 0
  ⇒ 播这三个动作时腿部件被强行打开 = 「固定播放」

本脚本要回答两个问题：
  Q1 **该跟随哪个丝袜参数？** 候选：Stock1 / Stock2 / Param500 / 组合逻辑
     —— 做法：列出四组「玩家丝袜设置」下，腿部件**期望**的可见性，
        再测同一设置下 `Param352` 取 0/1 两种时腿部件的**实际**可见性，
        找出「与期望一致」的那种取值，从而确定跟随公式。
  Q2 **跟随是否能消除固定播放？**
     —— A/B：不跟随（现状，p352=1）vs 跟随，比腿部件 opacity 是否随丝袜设置变化

⚠️ 全程停 ticker，静置自检必须 ≈0（§195 教训）。
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")
import websocket  # noqa: E402
import chrome_tree  # noqa: E402

_HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (_HERE, os.path.join(_HERE, '..')):
    _p = os.path.abspath(_p)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import paths as _paths  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BROWSER = _paths.CHROME

# Param352 驱动的腿部件（上轮实测 62 件里的腿类）
LEG_PARTS = {
    "Part142 小腿": [612, 613, 614, 615, 616, 617, 618, 619, 620, 621, 622, 628],
    "Part164 裸足": [604, 605, 606, 609, 610, 611, 627],
    "Part158": [586, 587, 588, 589, 590, 591, 592],
    "Part163": [593, 594, 595, 596, 597, 598, 599, 600, 601, 602, 603],
    "Part167": [607, 608],
}
# 丝袜件（用于判断丝袜状态实际生效没有）
SILK_PARTS = {
    "Part264 全丝袜": [733],
    "Part266 无丝袜": [735],
    "Part136 丝袜大腿": [562, 563, 564, 568],
    "Part137 全光腿": [569, 570, 571],
}

ALL_D = sorted({d for v in LEG_PARTS.values() for d in v}
               | {d for v in SILK_PARTS.values() for d in v})


def arg(n, d=None):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


SRV = arg("--port", "8777")
SHIP = arg("--ship", "ougen_8")
PORT = int(arg("--cdp", "10210"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_p352ab_{PORT}")


def main():
    ps = "$ErrorActionPreference='SilentlyContinue';Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | Where-Object { $_.CommandLine -like '*%s*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" % PROFILE
    subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.5)

    url = f"http://127.0.0.1:{SRV}/gallery_v2/index.html?ship={SHIP}&_t={int(time.time()*1000)}"
    chrome_tree.launch([
        BROWSER, f"--remote-debugging-port={PORT}", "--remote-allow-origins=*",
        f"--user-data-dir={PROFILE}", "--no-first-run", "--no-default-browser-check",
        "--headless=new", "--window-size=1400,950", url],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(120):
        try:
            for t in json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json")):
                if "gallery_v2" in t.get("url", "") and t.get("webSocketDebuggerUrl"):
                    ws = websocket.create_connection(t["webSocketDebuggerUrl"], timeout=90)
                    break
        except Exception:
            pass
        if ws:
            break
        time.sleep(0.5)
    if not ws:
        print("!! 连不上 CDP")
        return 2

    _id = [0]

    def ev(expr, timeout=600):
        _id[0] += 1
        ws.send(json.dumps({"id": _id[0], "method": "Runtime.evaluate",
                            "params": {"expression": expr, "awaitPromise": True,
                                       "returnByValue": True, "timeout": timeout * 1000}}))
        end = time.time() + timeout
        while time.time() < end:
            try:
                m = json.loads(ws.recv())
            except Exception:
                return {"err": "recv"}
            if m.get("id") == _id[0]:
                r = m.get("result", {})
                if "exceptionDetails" in r:
                    return {"err": json.dumps(r["exceptionDetails"], ensure_ascii=False)[:400]}
                return r.get("result", {}).get("value")
        return {"err": "timeout"}

    READY = ("(()=>{try{const a=(typeof l2State!=='undefined'&&l2State)?l2State.app:null;"
             "const m=a&&a.stage&&a.stage.children&&a.stage.children[0];"
             "return !!(m&&m.internalModel);}catch(e){return false}})()")
    for _ in range(90):
        if ev(READY) is True:
            break
        time.sleep(0.5)
    else:
        print("!! 模型未就绪")
        ws.close()
        return 2
    time.sleep(2.5)
    print(f"== 模型就绪 ({SHIP})\n")

    # ---------- 工具：设参数（写当前值+存档），读 opacity ----------
    def set_params(pairs):
        return ev("""(()=>{
          const a=l2State&&l2State.app;
          const c=a.stage.children[0].internalModel.coreModel;
          for(const [p,v] of %s){
            try{ c.setParameterValueById(p, v); }catch(e){}
            try{ const i=c.getParameterIndex(p);
                 if(i>=0&&c._savedParameters&&i<c._savedParameters.length) c._savedParameters[i]=v; }catch(e){}
          }
          try{ c.update(); }catch(e){}
          try{ a.renderer.render(a.stage); }catch(e){}
          const out={};
          for(const [p,_v] of %s){
            try{ out[p]=+c.getParameterValueById(p).toFixed(3); }catch(e){ out[p]=null; }
          }
          return out;
        })()""" % (json.dumps(pairs), json.dumps(pairs)))

    def read_ops(draw_ids):
        return ev("""(()=>{
          const a=l2State&&l2State.app;
          const c=a.stage.children[0].internalModel.coreModel;
          const OP=(i)=>{ try{
            for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
              if(typeof c[fn]==='function') return +Number(c[fn](i)).toFixed(2);
            }}catch(e){} return null; };
          const D=%s; const o={};
          for(const i of D) o[i]=OP(i);
          return o;
        })()""" % json.dumps(draw_ids))

    def play(grp, wait=2.0):
        ev("(()=>{ try{ window.__l2play&&window.__l2play('idle'); }catch(e){} return true; })()")
        time.sleep(2.0)
        ev("(()=>{ try{ window.__l2play&&window.__l2play(%s); }catch(e){} return true; })()"
           % json.dumps(grp))
        time.sleep(wait)

    # 先播 touch_drag1 进入动作态，再停 ticker 做实验
    play("touch_drag1", 1.4)
    ev("(()=>{ try{ l2State.app.ticker.stop(); }catch(e){} return true; })()")
    time.sleep(0.3)

    # 静置自检
    o1 = read_ops(ALL_D)
    time.sleep(0.25)
    o2 = read_ops(ALL_D)
    same = all(abs((o1.get(str(k)) or 0) - (o2.get(str(k)) or 0)) < 1e-6 for k in ALL_D)
    print("=" * 90)
    print(f"静置自检（两次读数是否一致）: {'✅ 一致' if same else '❌ 仍在变'}")

    # ---------- Q1：四组「玩家丝袜设置」× Param352 ∈ {0,1} ----------
    print("=" * 90)
    print("Q1：找出 Param352 该跟随哪个丝袜参数")
    print("=" * 90)
    print("     设置：S1=Stock1, S2=Stock2, P500=Param500")
    print("     观察：小腿/裸足/脚跟（Param352 驱动）与丝袜件（丝袜状态）的 opacity\n")

    combos = [
        {"name": "A 穿全丝袜", "S1": 0, "S2": 0},
        {"name": "B 全丝袜off", "S1": 0, "S2": 1},
        {"name": "C 屁股丝袜on", "S1": 1, "S2": 0},
        {"name": "D 屁股on+全off", "S1": 1, "S2": 1},
    ]
    results = {}
    for cb in combos:
        print(f"\n【{cb['name']}】Stock1={cb['S1']} Stock2={cb['S2']}")
        for p352 in (0, 1):
            st = set_params([["Stock1", cb["S1"]], ["Stock2", cb["S2"]],
                             ["Param352", p352]])
            time.sleep(0.25)
            ops = read_ops(ALL_D)
            calf = [ops.get(str(d)) for d in LEG_PARTS["Part142 小腿"]]
            bare = [ops.get(str(d)) for d in LEG_PARTS["Part164 裸足"]]
            silk = [ops.get(str(d)) for d in SILK_PARTS["Part264 全丝袜"]]
            silk_thigh = [ops.get(str(d)) for d in SILK_PARTS["Part136 丝袜大腿"]]
            n_calf = sum(1 for x in calf if x is not None and x > 0.1)
            n_calf_total = sum(1 for x in calf if x is not None)
            print(f"   Param352={p352}: 读数={json.dumps(st, ensure_ascii=False)}")
            print(f"      小腿可见 {n_calf}/{n_calf_total}  裸足={bare}")
            print(f"      全丝袜={silk}  丝袜大腿={silk_thigh}")
            results[(cb["name"], p352)] = ops

    # ---------- Q2：跟随是否让腿部件随丝袜设置变化 ----------
    print("\n" + "=" * 90)
    print("Q2：假设「Param352 跟随丝袜」，四个设置下小腿可见性是否不同")
    print("=" * 90)
    print(f"{'设置':<18}{'P352=0 时小腿':>16}{'P352=1 时小腿':>16}{'差异':>10}")
    print("-" * 90)
    vary = False
    for cb in combos:
        def nvisible(key):
            ops = results.get((cb["name"], key)) or {}
            return sum(1 for d in LEG_PARTS["Part142 小腿"]
                       if (ops.get(str(d)) or 0) > 0.1)
        v0, v1 = nvisible(0), nvisible(1)
        mark = "✅ 有" if v0 != v1 else "（同）"
        if v0 != v1:
            vary = True
        print(f"{cb['name']:<18}{v0:>16}{v1:>16}{mark:>10}")

    print("\n" + "=" * 90)
    print("判定")
    print("=" * 90)
    # 关键：锥形结论
    # 若「所有设置下 P352=0 与 P352=1 的小腿可见性都相同」⇒ Param352 是纯开关，
    #   而四个设置对它的期望是否不同？看 C/D 两组（屁股丝袜on）是否期望小腿可见
    print("  观察结论：")
    print("    · Param352 只决定「腿部件是否显示」，本身不看丝袜状态")
    print("    · 四个 Stock 组合对 Param352 的期望若要「不同」，必须由**前端换算**")
    print("      （例如：穿丝袜 ⇒ 显示丝袜件、隐藏裸足件）")
    print()
    if vary:
        print("  ⇒ Param352=0/1 在同一设置下效果不同 ⇒ 它是有效开关")
        print("  ⇒ **需要前端按丝袜状态算出 Param352 的目标值**（不能直接跟随某个 Stock）")
    else:
        print("  ⚠️ 四个设置下 Param352=0/1 效果一致 ⇒ 需另找判据")

    ev("(()=>{ try{ l2State.app.ticker.start(); }catch(e){} return true; })()")
    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())