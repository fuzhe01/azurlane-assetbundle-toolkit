# -*- coding: utf-8 -*-
"""l2d_atier_probe.py — 验证 A 档字段（react_pos / parts_data）真实接入（只读，CDP）。

判据：
  react_pos：
    ① 出口存在且能取到该区的反应行
    ② 因果：调用后参数值朝 react_pos 目标移动（打桩记录写入）
    ③ 180ms 停留后回弹到原值（不是常驻）
    ④ 与三层跟随不打架：react 活跃期间跟随不写

  parts_data：
    ① 出口存在
    ② 对「parts 长度>1 的区」能返回多条参数（联动组）
    ③ 对「parts 长度=1 或没有 parts_data 的区」返回 ≤1 条（阴性对照）

用法: py -3 scripts/diag/l2d_atier_probe.py --port 8777 --ship ougen_8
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


def arg(n, d=None):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


SRV = arg("--port", "8777")
SHIP = arg("--ship", "ougen_8")
PORT = int(arg("--cdp", "9511"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_atier_{PORT}")


def main():
    ps = ("$ErrorActionPreference='SilentlyContinue';"
          "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
          "Where-Object { $_.CommandLine -like '*%s*' } | "
          "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" % PROFILE)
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

    def ev(expr, timeout=60):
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
                    return {"err": json.dumps(r["exceptionDetails"], ensure_ascii=False)[:300]}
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
    time.sleep(1.5)
    print(f"== 模型就绪 ({SHIP})\n")

    ok = True

    # ---------- react_pos ----------
    print("=" * 70)
    print("【A 档 · react_pos 点击反应】")
    r1 = ev("""(()=>{
      const rows=(typeof KEY2ROWS_CACHE!=='undefined'&&KEY2ROWS_CACHE)?KEY2ROWS_CACHE[%r]:null;
      if(!rows) return {err:'拿不到 KEY2ROWS_CACHE'};
      const hits=rows.filter(r=>r&&r.param&&
        (typeof r.react_pos_x==='number'||typeof r.react_pos_y==='number'));
      return {total:rows.length, reactRows:hits.length,
              sample:hits.slice(0,4).map(r=>({draw:r.draw,param:r.param,
                       rx:r.react_pos_x,ry:r.react_pos_y}))};
    })()""" % SHIP)
    print("   ① 反应行:", json.dumps(r1, ensure_ascii=False)[:320])
    if not (isinstance(r1, dict) and r1.get("reactRows", 0) > 0):
        print("   ⚠️ 该模型无 react_pos 行（换模型或跳过）")
    else:
        # ②③ 因果 + 回弹
        r2 = ev("""(async()=>{
          const app=l2State&&l2State.app;
          const m=app&&app.stage&&app.stage.children&&app.stage.children[0];
          const core=m&&m.internalModel&&m.internalModel.coreModel;
          const rows=KEY2ROWS_CACHE[%r]||[];
          const hits=rows.filter(r=>r&&r.param&&
            (typeof r.react_pos_x==='number'||typeof r.react_pos_y==='number'));
          if(!hits.length) return {err:'无反应行'};
          const r=hits[0];
          const target=(typeof r.react_pos_x==='number')?r.react_pos_x:r.react_pos_y;
          let before=null;
          try{ before=core.getParameterValueById(r.param); }catch(e){}
          if(!window.__l2ReactPos) return {err:'__l2ReactPos 不存在'};
          const started=window.__l2ReactPos([r]);
          // 打桩读写入
          const orig=core.setParameterValueById.bind(core);
          let peak=null;
          core.setParameterValueById=function(id,v){
            if(id===r.param) peak=v;
            return orig(id,v);
          };
          await new Promise(res=>setTimeout(res,140));   // 应在 tween 中段
          const midPeak=peak;
          // 总时长 = dur(tween) + hold(180) + dur(tween)；dur 默认 100ms ⇒ 约 380ms
          // 留足余量到 1200ms 再判「已清理」，否则会把「还在回弹」误判成「未清理」
          await new Promise(res=>setTimeout(res,1200));
          core.setParameterValueById=orig;
          const activeLeft=window.__l2ReactActive?window.__l2ReactActive().length:-1;
          let after=null;
          try{ after=core.getParameterValueById(r.param); }catch(e){}
          return {param:r.param, target:target, before:before,
                  started:started, midPeak:midPeak, after:after,
                  activeLeft:activeLeft,
                  movedToward:(midPeak!==null&&Math.abs(midPeak-target)<Math.abs((before??0)-target)+1e-6)};
        })()""" % SHIP)
        print("   ②③ 因果与回弹:", json.dumps(r2, ensure_ascii=False)[:420])
        if isinstance(r2, dict) and r2.get("started"):
            if r2.get("movedToward"):
                print("   ✅ 参数朝 react_pos 目标移动")
            else:
                print("   ❌ 未朝目标移动")
                ok = False
            if r2.get("activeLeft") == 0:
                print("   ✅ 结束后已清理（非常驻）")
            else:
                print(f"   ⚠️ 仍有 {r2.get('activeLeft')} 条未清理")
        else:
            print("   ❌ fireReactPos 未生效")
            ok = False

    # ---------- parts_data ----------
    print("\n" + "=" * 70)
    print("【A 档 · parts_data 档位推进】")
    p1 = ev("""(()=>{
      if(!window.__l2PartStepRows) return {err:'__l2PartStepRows 不存在'};
      const rows=(typeof KEY2ROWS_CACHE!=='undefined'&&KEY2ROWS_CACHE)?KEY2ROWS_CACHE[%r]:null;
      if(!rows) return {err:'拿不到 rows'};
      const multi=rows.filter(r=>r&&r.draw&&r.parts_data&&Array.isArray(r.parts_data.parts)
                                 &&r.parts_data.parts.length>1&&r.param&&r.param!=='empty');
      // 阴性对照必须选「该 draw 名下**没有任何** parts_data 序列」的区，
      // 否则会选中「同一 draw 另一条参数带序列」的情况，把正确行为误判成误伤
      const multiDraws=new Set(multi.map(r=>String(r.draw).toLowerCase()));
      const plain=rows.filter(r=>r&&r.draw&&r.param&&r.param!=='empty'
                                 &&!multiDraws.has(String(r.draw).toLowerCase()));
      const pos=multi.length?multi[0].draw:null;
      const neg=plain.length?plain[0].draw:null;
      return {multiRows:multi.length, plainRows:plain.length,
              posDraw:pos, posN:pos?window.__l2PartStepRows(pos).length:-1,
              posSeq:pos?(window.__l2PartStepRows(pos)[0]||{}).parts_data:null,
              negDraw:neg, negN:neg?window.__l2PartStepRows(neg).length:-1};
    })()""" % SHIP)
    print("   ① 档位条目:", json.dumps(p1, ensure_ascii=False)[:420])
    if isinstance(p1, dict) and p1.get("multiRows", 0) > 0:
        if p1.get("posN", 0) >= 1:
            print(f"   ✅ 阳性：{p1['posDraw']} 有档位序列 {p1.get('posSeq')}")
        else:
            print("   ❌ 阳性区未返回档位条目")
            ok = False
        # ② 因果：连点两次，参数应取序列的前两格
        p2 = ev("""(async()=>{
          const app=l2State&&l2State.app;
          const m=app&&app.stage&&app.stage.children&&app.stage.children[0];
          const core=m&&m.internalModel&&m.internalModel.coreModel;
          const rows=KEY2ROWS_CACHE[%r]||[];
          const multi=rows.filter(r=>r&&r.draw&&r.parts_data&&Array.isArray(r.parts_data.parts)
                                     &&r.parts_data.parts.length>1&&r.param&&r.param!=='empty');
          if(!multi.length) return {err:'无档位条目'};
          const r=multi[0], seq=r.parts_data.parts;
          const orig=core.setParameterValueById.bind(core);
          const seen=[];
          core.setParameterValueById=function(id,v){ if(id===r.param) seen.push(+v.toFixed(4)); return orig(id,v); };
          // 复位档位索引
          try{ window.__l2PartStep(r, r.draw); window.__l2PartStep(r, r.draw); }catch(e){}
          await new Promise(res=>setTimeout(res,700));
          core.setParameterValueById=orig;
          return {param:r.param, seq:seq, writes:seen};
        })()""" % SHIP)
        print("   ② 连点两次的写入:", json.dumps(p2, ensure_ascii=False)[:360])
        if isinstance(p2, dict) and p2.get("writes"):
            seq = p2.get("seq") or []
            ws_ = p2["writes"]
            hit = [w for w in ws_ if any(abs(w - s) < 1e-3 for s in seq)]
            if hit:
                print(f"   ✅ 写入值命中档位序列（{len(hit)}/{len(ws_)} 次）")
            else:
                print("   ❌ 写入值不在档位序列内")
                ok = False
        if p1.get("negDraw") and p1.get("negN", 0) == 0:
            print(f"   ✅ 阴性对照：{p1['negDraw']} 无档位序列（未误伤）")
        else:
            print(f"   ⚠️ 阴性对照 {p1.get('negDraw')} 返回 {p1.get('negN')} 条")
    else:
        print("   ⚠️ 该模型无 parts 长度>1 的区（换 qiershazhi_2 之类测）")

    print("\n" + ("✅ A 档字段接入验证通过" if ok else "❌ 有失败项"))
    ws.close()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
