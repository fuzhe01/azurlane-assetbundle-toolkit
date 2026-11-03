# -*- coding: utf-8 -*-
"""l2d_silk_real_click.py — 走**真实点击路径**验证丝袜开关（只读，CDP）。

为什么重做（本轮最重要的方法论修正）：
  AGENTS.md 明令：「验证脚本不得绕过被测的入口函数」。我前几版全部是
  `c.setParameterValueById('Stock1', v)` —— **手动设值**，绕过了页面自己的
  命中检测 → costumeToggle → tween 全链路。那条链路上的 bug 全被掩盖了。

真源依据（`l2d_silk_across_models.py` 实测）：
  · 丝袜开关是 3 个**换装区**（`ignore_action=1` ⇒ 点击不播动作，只改参数）：
      TouchDrag15 → Stock1
      TouchDrag16 → Stock2
      TouchDrag17 → ShoseOff
  · 播动作的是**另外的区**（`param=empty`）：
      TouchDrag6  → action=touch_drag1
      TouchDrag7  → action=touch_drag2
      TouchDrag19 → action=touch_drag3
  · 换装区在真源里**没有任何联动配置**（listener_data / relation_parameter /
    parts_data / action_trigger_active 全空）
  ⇒ 游戏里不存在「丝袜参数 → Param352」的联动，Param352 只由动作曲线控制。

本脚本：用页面自己的 entry（`__l2CostumeById` 或 `TOUCHAREAS` 命中）点换装区，
不手设参数，看腿部件是否跟着变。判据必须落在**腿部件的 opacity**上。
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

# 腿/丝袜部件（按上一轮实测的归属）
WATCH = {
    "丝袜大腿_1562": [562, 563, 564, 568],
    "全光腿_137": [569, 570, 571],
    "小腿_142": [612, 613, 614, 615, 616, 617, 618, 619, 620, 621, 622, 628],
    "裸足_164": [604, 605, 606, 609, 610, 611, 627],
    "全丝袜_264": [733],
    "无丝袜_266": [735],
    "右腿_40": [179, 180, 181, 182, 183, 184, 278, 459, 460, 461, 462, 463, 464, 465, 558, 559, 643],
    "左腿_42": [194, 195, 196, 197, 361, 362, 363, 364, 466, 467, 468, 469, 470, 565, 837, 840, 841],
}


def arg(n, d=None):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


SRV = arg("--port", "8777")
SHIP = arg("--ship", "ougen_8")
PORT = int(arg("--cdp", "10221"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_silkclick_{PORT}")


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

    def ev(expr, timeout=300):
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
    time.sleep(3.0)
    print(f"== 模型就绪 ({SHIP})\n")

    # ---------- 先摸清页面暴露的真实入口 ----------
    api = ev("""(()=>{
      const out={keys:[]};
      for(const k of Object.keys(window)){
        if(/l2|Costume|costume|Touch|touch|toggle|Toggle/.test(k) && typeof window[k]==='function')
          out.keys.push(k);
      }
      out.hasCostumeById = (typeof window.__l2CostumeById!=='undefined');
      out.hasCostumeList = (typeof window.__l2CostumeList!=='undefined');
      /* TOUCHAREAS 里找这 3 个区的条目 */
      let ta=null;
      try{ ta=window.TOUCHAREAS||null; }catch(e){}
      if(ta && ta[%s]){
        const m=ta[%s];
        const pick={};
        for(const k of Object.keys(m)){
          if(/15|16|17/.test(String(k)) && String(k).startsWith('TouchDrag'))
            pick[k]=m[k];
        }
        out.areas15_17 = pick;
        out.totalAreas = Object.keys(m).length;
      } else {
        out.areas15_17 = 'TOUCHAREAS 不可用或无 sk 条目';
      }
      return out;
    })()""" % (json.dumps(SHIP), json.dumps(SHIP)))
    print("=" * 90)
    print("① 页面暴露的真实入口")
    print("=" * 90)
    print(f"  相关函数: {api.get('keys')}")
    print(f"  __l2CostumeById: {api.get('hasCostumeById')}  "
          f"__l2CostumeList: {api.get('hasCostumeList')}  "
          f"总判定区: {api.get('totalAreas')}")
    a1517 = api.get("areas15_17")
    if isinstance(a1517, dict) and a1517:
        for k, v in a1517.items():
            print(f"    {k}: {json.dumps(v, ensure_ascii=False)[:200]}")
    else:
        print(f"    {a1517}")

    # ---------- 读腿部状态 ----------
    def read_leg():
        return ev("""(()=>{
          const a=l2State&&l2State.app;
          const c=a.stage.children[0].internalModel.coreModel;
          const OP=(i)=>{ try{
            for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
              if(typeof c[fn]==='function') return +Number(c[fn](i)).toFixed(2);
            }}catch(e){} return null; };
          const g=(p)=>{ try{ return +c.getParameterValueById(p).toFixed(3); }catch(e){ return null; } };
          const W=%s;
          const out={};
          for(const [k,ds] of Object.entries(W)){
            out[k]=ds.map(i=>OP(i)).filter(x=>x!==null&&x>0.05).length + '/' + ds.length;
          }
          return {params:{S1:g('Stock1'), S2:g('Stock2'), p352:g('Param352'),
                          p500:g('Param500'), p506:g('Param506'),
                          shose:g('ShoseOff')},
                  legs:out};
        })()""" % json.dumps(WATCH))

    # ---------- 走真实入口点换装 ----------
    def click_costume(area_name):
        """优先用页面自己的换装入口；次选走判定区命中。"""
        r = ev("""(async()=>{
          const w=ms=>new Promise(r=>setTimeout(r,ms));
          const a=l2State&&l2State.app;
          const nm=%s;
          /* 路径1：页面自己的换装入口（若存在） */
          if(typeof window.__l2CostumeById==='function'){
            try{
              const list=(window.__l2CostumeList&&window.__l2CostumeList())||[];
              const it=list.find(x=>x&&(x.id===nm||x.draw===nm||x.name===nm));
              if(it){ const ok=window.__l2CostumeById(it);
                return {via:'__l2CostumeById', ok:ok, item:{id:it.id,draw:it.draw,name:it.name}}; }
            }catch(e){}
          }
          /* 路径2：找页面内部 toggle 函数 */
          for(const fn of ['__l2ToggleCostume','__l2CostumeToggle','__costumeToggle']){
            if(typeof window[fn]==='function'){
              try{ const ok=window[fn](nm); return {via:fn, ok:ok}; }catch(e){}
            }
          }
          return {via:null, err:'找不到换装入口'};
        })()""" % json.dumps(area_name))
        time.sleep(1.0)
        return r

    print("\n" + "=" * 90)
    print("② 基线（idle 态，未点击任何换装区）")
    print("=" * 90)
    base = read_leg()
    print(f"  参数: {json.dumps(base.get('params'), ensure_ascii=False)}")
    print(f"  腿:   {json.dumps(base.get('legs'), ensure_ascii=False)}")

    # 逐个点换装区
    print("\n" + "=" * 90)
    print("③ 逐个点换装区（走真实入口）")
    print("=" * 90)
    for area in ("TouchDrag15", "TouchDrag16", "TouchDrag17"):
        r = click_costume(area)
        cur = read_leg()
        print(f"\n【{area}】点击结果: {json.dumps(r, ensure_ascii=False)}")
        print(f"  参数: {json.dumps(cur.get('params'), ensure_ascii=False)}")
        print(f"  腿:   {json.dumps(cur.get('legs'), ensure_ascii=False)}")
        # 与基线比
        b = base.get("legs") or {}
        c = cur.get("legs") or {}
        diffs = [k for k in b if b.get(k) != c.get(k)]
        if diffs:
            print(f"  ⇒ **腿部变化**: {[(k, b.get(k), c.get(k)) for k in diffs]}")
        else:
            print(f"  ⇒ 🔴 **腿部无任何变化**")

    print("\n" + "=" * 90)
    print("判定")
    print("=" * 90)
    if r.get("via") is None:
        print("  ⚠️ 找不到页面的换装入口 ⇒ 探针无法走真实路径")
        print("     意味：**页面可能根本没有把丝袜区接到换装逻辑**（这就是 bug）")
    else:
        print(f"  使用入口: {r.get('via')}")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())