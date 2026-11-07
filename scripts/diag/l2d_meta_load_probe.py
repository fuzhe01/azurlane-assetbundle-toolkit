# -*- coding: utf-8 -*-
"""l2d_meta_load_probe.py — 定位「l2d_runtime_meta.json 为什么没加载」（只读诊断）。

三问：
  ① 全局函数 loadL2dMeta 是否存在？
  ② 手动调它，能否拿到数据？（排除 fetch 路径/权限问题）
  ③ 页面自己的调用点（renderLive2D 里那行）是否真的执行了？

用法: py -3 scripts/diag/l2d_meta_load_probe.py --port 8777 --ship ougen_8
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

_HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (_HERE, os.path.join(_HERE, '..')):
    _p = os.path.abspath(_p)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import websocket  # noqa: E402
import chrome_tree  # noqa: E402
import paths as _paths  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BROWSER = _paths.CHROME


def arg(n, d=None):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


SRV = arg("--port", "8777")
SHIP = arg("--ship", "ougen_8")
PORT = int(arg("--cdp", "9477"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_metald_{PORT}")


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_meta_load_probe'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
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

    time.sleep(6)  # 给页面充分初始化

    print("① 全局符号存在性")
    p = ev("""(()=>({
      loadL2dMeta: typeof loadL2dMeta,
      loadCostumeMap: typeof loadCostumeMap,
      loadTouchAreaMap: typeof loadTouchAreaMap,
      L2D_META: typeof L2D_META,
      hasGetter: !!Object.getOwnPropertyDescriptor(window,'__L2D_META'),
      metaVal: (window.__L2D_META===null?'null':(window.__L2D_META?typeof window.__L2D_META:'undefined'))
    }))()""")
    print("   ", json.dumps(p, ensure_ascii=False))

    print("\n② 手动调用 loadL2dMeta()")
    p2 = ev("""(async()=>{
      try{
        if(typeof loadL2dMeta!=='function') return {err:'loadL2dMeta 不是函数'};
        const j=await loadL2dMeta();
        return {ok:true, keys:(j&&Object.keys(j).length)||0,
                sample:(j&&Object.keys(j).slice(0,3))||[]};
      }catch(e){ return {err:String(e)}; }
    })()""")
    print("   ", json.dumps(p2, ensure_ascii=False))

    print("\n③ 直接 fetch 该文件（排除路径问题）")
    p3 = ev("""(async()=>{
      try{
        const r=await fetch('./l2d_runtime_meta.json?v='+Date.now(),{cache:'no-store'});
        if(!r.ok) return {ok:false, status:r.status};
        const t=await r.text();
        return {ok:true, len:t.length, head:t.slice(0,80)};
      }catch(e){ return {err:String(e)}; }
    })()""")
    print("   ", json.dumps(p3, ensure_ascii=False))

    print("\n④ 页面自身调用是否执行过（看 _l2dMetaP 是否被赋值）")
    p4 = ev("""(()=>{
      try{ return {pType:typeof _l2dMetaP, isNull:(_l2dMetaP===null),
                   metaKeys:(L2D_META&&Object.keys(L2D_META).length)||0}; }
      catch(e){ return {err:String(e)}; }
    })()""")
    print("   ", json.dumps(p4, ensure_ascii=False))

    print("\n⑤ 控制台错误（近 20 条）")
    p5 = ev("""(()=>{ return (window.__errs||[]).slice(-20); })()""")
    print("   ", json.dumps(p5, ensure_ascii=False)[:500])

    print("\n⑥ 跟随 ticker 是否在跑（装计数器，等 1.5 秒）")
    p6 = ev("""(async()=>{
      const app=l2State&&l2State.app;
      if(!app||!app.ticker) return {err:'no ticker'};
      let n=0;
      const f=()=>{ n++; };
      app.ticker.add(f, null, (PIXI.UPDATE_PRIORITY&&PIXI.UPDATE_PRIORITY.LOW)||-25);
      await new Promise(r=>setTimeout(r,1500));
      app.ticker.remove(f);
      return {frames:n, running:app.ticker.started, FPS:app.ticker.FPS};
    })()""")
    print("   ", json.dumps(p6, ensure_ascii=False))

    print("\n⑦ 手动调一次跟随写入逻辑，看是否报错")
    p7 = ev("""(()=>{
      try{
        const app=l2State&&l2State.app;
        const m=app&&app.stage&&app.stage.children&&app.stage.children[0];
        const core=m&&m.internalModel&&m.internalModel.coreModel;
        const tab=window.__l2LookTable?window.__l2LookTable():null;
        if(!tab) return {err:'__l2LookTable 不存在'};
        const t=window.__eyeT;
        const out={};
        for(const it of tab){
          const raw=(it.axis==='Y')?-t.y:t.x;
          const v=raw*it.factor;
          out[it.param]=v;
        }
        return {tabN:tab.length, eyeT:{x:t.x,y:t.y}, computed:out,
                OPTeye:(typeof OPT!=='undefined')?OPT.eye:'OPT 不可见'};
      }catch(e){ return {err:String(e)}; }
    })()""")
    print("   ", json.dumps(p7, ensure_ascii=False)[:400])

    print("\n⑧ 在 coreModel 上全局打桩，看是否有人调 setParameterValueById")
    p8 = ev("""(async()=>{
      const app=l2State&&l2State.app;
      const m=app&&app.stage&&app.stage.children&&app.stage.children[0];
      const core=m&&m.internalModel&&m.internalModel.coreModel;
      if(!core) return {err:'no core'};
      const orig=core.setParameterValueById;
      const hits={}; let total=0;
      core.setParameterValueById=function(id,v){
        total++; if(total<4000) hits[id]=(hits[id]||0)+1;
        return orig.call(core,id,v);
      };
      const t=window.__eyeT;
      let stop=false;
      const keep=()=>{ if(stop) return; t.x=1; t.y=-1; requestAnimationFrame(keep); };
      keep();
      await new Promise(r=>setTimeout(r,800));
      stop=true;
      core.setParameterValueById=orig;
      const look=['ParamAngleX','ParamAngleY','ParamBodyAngleX','ParamBodyAngleY','ParamEyeBallX','ParamEyeBallY'];
      const lookHits={}; for(const p of look) lookHits[p]=hits[p]||0;
      return {totalWrites:total, lookHits, sampleKeys:Object.keys(hits).slice(0,8)};
    })()""")
    print("   ", json.dumps(p8, ensure_ascii=False)[:400])

    print("\n⑩ 浏览器实际拿到的 HTML 里有没有新代码（排除缓存）")
    p10 = ev("""(()=>{
      const h=document.documentElement.outerHTML||'';
      const scripts=[...document.scripts].map(s=>s.textContent||'').join('');
      return {htmlLen:h.length,
              hasLookTable:scripts.includes('lookTable'),
              hasThreeLayer:scripts.includes('三层跟随写入'),
              hasLoadMeta:scripts.includes('loadL2dMeta'),
              scriptTags:document.scripts.length};
    })()""")
    print("   ", json.dumps(p10, ensure_ascii=False))

    print("\n⑪ ticker 总数与我的跟随 ticker 是否在列表里")
    p11 = ev("""(()=>{
      const app=l2State&&l2State.app;
      if(!app||!app.ticker) return {err:'no ticker'};
      return {count:(app.ticker._head&&app.ticker._head.next)?'has':'?',
              listeners:(app.ticker._listeners||[]).length,
              started:app.ticker.started};
    })()""")
    print("   ", json.dumps(p11, ensure_ascii=False))

    print("\n⑫ 谁在重置 eyeT？（用 defineProperty 抓写入栈）")
    p12 = ev("""(async()=>{
      const t=window.__eyeT;
      if(!t) return {err:'no __eyeT'};
      const log=[];
      let real={x:t.x,y:t.y};
      try{
        Object.defineProperty(t,'x',{
          configurable:true,
          get(){ return real.x; },
          set(v){
            if(Math.abs(v-real.x)>1e-9 && log.length<6){
              const st=(new Error()).stack||'';
              log.push({v:v, stack:String(st).split('\\n').slice(1,4).join(' | ')});
            }
            real.x=v;
          }
        });
        t.x=0.5;
        await new Promise(r=>setTimeout(r,300));
      }catch(e){ return {err:String(e)}; }
      return {captured:log};
    })()""")
    print("   ", json.dumps(p12, ensure_ascii=False)[:700])

    print("\n⑬ 直接把 eyeT 设为非零后立刻读（不等帧）")
    p13 = ev("""(()=>{
      const t=window.__eyeT;
      t.x=1; t.y=-1;
      const now={x:t.x,y:t.y};
      return {now};
    })()""")
    print("   ", json.dumps(p13, ensure_ascii=False))

    print("\n⑭ 分优先级测试：NORMAL vs LOW 的 ticker 谁在跑")
    p14 = ev("""(async()=>{
      const app=l2State&&l2State.app;
      if(!app||!app.ticker) return {err:'no ticker'};
      let nNormal=0, nLow=0;
      const fN=()=>{ nNormal++; };
      const fL=()=>{ nLow++; };
      app.ticker.add(fN, null, (PIXI.UPDATE_PRIORITY&&PIXI.UPDATE_PRIORITY.NORMAL)||0);
      app.ticker.add(fL, null, (PIXI.UPDATE_PRIORITY&&PIXI.UPDATE_PRIORITY.LOW)||-25);
      await new Promise(r=>setTimeout(r,1000));
      app.ticker.remove(fN); app.ticker.remove(fL);
      return {normal:nNormal, low:nLow,
              PIXI_PRIORITY:(typeof PIXI!=='undefined'&&PIXI.UPDATE_PRIORITY)?PIXI.UPDATE_PRIORITY:'no PIXI.UPDATE_PRIORITY'};
    })()""")
    print("   ", json.dumps(p14, ensure_ascii=False))

    print("\n⑮ 手动把跟随逻辑包成函数，直接在 ticker 外调用一次，验证能否写进画面")
    p15 = ev("""(async()=>{
      const app=l2State&&l2State.app;
      const m=app&&app.stage&&app.stage.children&&app.stage.children[0];
      const cm=m&&m.internalModel&&m.internalModel.coreModel;
      const tab=window.__l2LookTable?window.__l2LookTable():[];
      const t=window.__eyeT;
      t.x=1; t.y=-1;
      const before={};
      for(const it of tab){ try{ before[it.param]=cm.getParameterValueById(it.param); }catch(e){} }
      // 手动写一轮
      for(const it of tab){
        const raw=(it.axis==='Y')?-t.y:t.x;
        const rg=window.__l2LookRange(it.param,it.factor);
        let v=raw*it.factor;
        if(v<rg[0])v=rg[0]; else if(v>rg[1])v=rg[1];
        cm.setParameterValueById(it.param,v);
      }
      const after={};
      for(const it of tab){ try{ after[it.param]=cm.getParameterValueById(it.param); }catch(e){} }
      return {before, after};
    })()""")
    print("   ", json.dumps(p15, ensure_ascii=False)[:500])

    print("\n⑯ 找出页面里所有 LOW ticker 的回调源码（定位我的那段）")
    p16 = ev("""(()=>{
      const app=l2State&&l2State.app;
      const tk=app&&app.ticker;
      if(!tk) return {err:'no ticker'};
      const out=[];
      // pixi v6 Ticker 内部链表：_head -> _next
      try{
        let n=tk._head&&tk._head.next;
        let i=0;
        while(n && i<40){
          const fn=n.fn||n._fn;
          if(fn) out.push({prio:n.priority, src:String(fn).slice(0,120).replace(/\\s+/g,' ')});
          n=n.next; i++;
        }
      }catch(e){ out.push({err:String(e)}); }
      return {count:out.length, items:out};
    })()""")
    print("   ", json.dumps(p16, ensure_ascii=False)[:900])

    print("\n⑰ 强制 OPT.eye=true 后，再用全局桩看写入次数")
    p17 = ev("""(async()=>{
      try{ if(typeof OPT!=='undefined') OPT.eye=true; }catch(e){}
      const app=l2State&&l2State.app;
      const m=app&&app.stage&&app.stage.children&&app.stage.children[0];
      const core=m&&m.internalModel&&m.internalModel.coreModel;
      const orig=core.setParameterValueById;
      const hits={}; let total=0;
      core.setParameterValueById=function(id,v){ total++; hits[id]=(hits[id]||0)+1; return orig.call(core,id,v); };
      const t=window.__eyeT; t.x=1; t.y=-1;
      await new Promise(r=>setTimeout(r,900));
      core.setParameterValueById=orig;
      const look=['ParamAngleX','ParamAngleY','ParamBodyAngleX','ParamBodyAngleY','ParamEyeBallX','ParamEyeBallY'];
      const lh={}; for(const p of look) lh[p]=hits[p]||0;
      return {totalWrites:total, lookHits:lh, optEye:(typeof OPT!=='undefined')?OPT.eye:'?'};
    })()""")
    print("   ", json.dumps(p17, ensure_ascii=False)[:400])

    print("\n⑱ 给所有可能的 coreModel 都打桩（找 ticker 用的是哪一个）")
    p18 = ev("""(async()=>{
      const app=l2State&&l2State.app;
      const m=app&&app.stage&&app.stage.children&&app.stage.children[0];
      const im=m&&m.internalModel;
      if(!im) return {err:'no internalModel'};
      const cands={};
      for(const k of Object.keys(im)){
        const v=im[k];
        if(v&&typeof v==='object'&&typeof v.setParameterValueById==='function') cands['im.'+k]=v;
      }
      if(im.coreModel&&typeof im.coreModel.setParameterValueById==='function') cands['coreModel']=im.coreModel;
      // 也检查 model 层
      for(const k of Object.keys(m)){
        const v=m[k];
        if(v&&typeof v==='object'&&typeof v.setParameterValueById==='function') cands['m.'+k]=v;
      }
      const origs={}; const hits={};
      for(const [name,obj] of Object.entries(cands)){
        origs[name]=obj.setParameterValueById.bind(obj);
        hits[name]=0;
        obj.setParameterValueById=(function(n,o){ return function(id,v){ hits[n]++; return o(id,v); }; })(name,origs[name]);
      }
      const t=window.__eyeT; t.x=1; t.y=-1;
      await new Promise(r=>setTimeout(r,800));
      for(const [name,obj] of Object.entries(cands)){ obj.setParameterValueById=origs[name]; }
      return {candidates:Object.keys(cands), hits};
    })()""")
    print("   ", json.dumps(p18, ensure_ascii=False)[:500])

    print("\n⑲ 包住第 6 个 ticker 的回调，看它是否被调用、在哪返回")
    p19 = ev("""(async()=>{
      const app=l2State&&l2State.app;
      const tk=app&&app.ticker;
      if(!tk) return {err:'no ticker'};
      // 找到源码含 __l2LookTableNow 的那个节点
      let node=tk._head&&tk._head.next, target=null;
      while(node){
        const fn=node.fn||node._fn;
        if(fn && String(fn).includes('__l2LookTableNow')){ target=node; break; }
        node=node.next;
      }
      if(!target) return {err:'找不到跟随 ticker 节点'};
      const origFn=target.fn||target._fn;
      let calls=0; const info=[];
      const wrapped=function(...a){
        calls++;
        if(calls<=2){
          try{
            info.push({optEye:(typeof OPT!=='undefined')?OPT.eye:'undef',
                       hasLookTableNow:typeof window.__l2LookTableNow,
                       hasLookRange:typeof window.__l2LookRange,
                       tabN:(window.__l2LookTableNow?window.__l2LookTableNow().length:-1),
                       hasEyeT:!!window.__eyeT,
                       lookErr:window.__l2LookErr||null});
          }catch(e){ info.push({err:String(e)}); }
        }
        return origFn.apply(this,a);
      };
      target.fn=wrapped;
      if('_fn' in target) target._fn=wrapped;
      await new Promise(r=>setTimeout(r,600));
      target.fn=origFn; if('_fn' in target) target._fn=origFn;
      return {calls, info};
    })()""")
    print("   ", json.dumps(p19, ensure_ascii=False)[:500])
    p9 = ev("""(()=>{
      const out={};
      try{
        const tab=window.__l2LookTable?window.__l2LookTable():null;
        out.tabOk = !!tab;
        const app=l2State&&l2State.app;
        const m=app&&app.stage&&app.stage.children&&app.stage.children[0];
        out.hasModel=!!m;
        const cm=m&&m.internalModel&&m.internalModel.coreModel;
        out.hasCm=!!cm;
        const t=window.__eyeT; out.hasEyeT=!!t;
        if(!tab||!cm||!t) return out;
        // 逐步复刻
        const it=tab[0];
        out.firstItem=it;
        const raw=(it.axis==='Y')?-t.y:t.x;
        out.raw=raw;
        const f=(typeof it.factor==='number'&&it.factor>0)?it.factor:1;
        out.f=f;
        out.prangeFn = typeof window.__l2LookRange;
        let rg=[-f,f];
        try{ rg=window.__l2LookRange(it.param,f); }catch(e){ out.prangeErr=String(e); }
        out.rg=rg;
        let v=raw*f;
        if(v<rg[0]) v=rg[0]; else if(v>rg[1]) v=rg[1];
        out.v=v;
        try{ cm.setParameterValueById(it.param, v); out.writeOk=true; }
        catch(e){ out.writeErr=String(e); }
      }catch(e){ out.outerErr=String(e); out.stack=(e&&e.stack)?String(e.stack).slice(0,300):''; }
      return out;
    })()""")
    print("   ", json.dumps(p9, ensure_ascii=False)[:600])

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
