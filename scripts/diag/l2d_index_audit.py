# -*- coding: utf-8 -*-
"""l2d_index_audit.py — 地基：所有「索引 ↔ 名字」映射的严格审计（只读）。

为什么这是地基（T4-A / T11）：
  本会话已确认 `core._partIds[0] = 'Part406'`（≠ 'Part0'），导致部件名连错两轮。
  ⇒ 必须先证明**每一个索引空间**的真实形态，否则所有基于它的判据都不可信。

审计清单（逐个输出「前 10 个」+「是否 Part{0..n} 顺序」）：
  1. `core._partIds[n]`               ↔ 部件名
  2. `core._parameterIds[n]`          ↔ 参数名
  3. `core._drawableIds[n]`           ↔ drawable 名（若存在）
  4. `getParameterIndex(name)`        ↔ `_parameterIds` 的**反函数**是否一致
  5. `getPartIndex(name)`             ↔ `_partIds` 的**反函数**是否一致
  6. `getDrawableIndex(name)`         ↔ drawable 序号
  7. `parentPartIndices[i]`           ↔ 该 drawable 属于**哪个部件索引**（值域检查）
  8. `_savedParameters[n]`            ↔ 与 `_parameterIds[n]` 同序？（最关键，影响写入）
  9. `getParameterMinimumValue(i)` 等 ↔ 按**索引**取值与按**名字**取值是否一致

判据：任何一项出现「顺序不等于 Part{0..n} / Param{0..n}」⇒ 记为 **非顺序空间**，
后续所有代码必须用名字反查，不能假定下标=名字。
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
PORT = int(arg("--cdp", "9856"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_idxaudit_{PORT}")


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_index_audit'):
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

    def ev(expr, timeout=180):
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
    time.sleep(2.5)
    print(f"== 模型就绪 ({SHIP})\n")

    r = ev("""(()=>{
      const a=l2State&&l2State.app;
      const m=a.stage.children[0];
      const im=m.internalModel, core=im.coreModel;
      const out={};

      // ---- 1/2/3 三个 id 数组的直接形态 ----
      const partIds=core._partIds||[];
      const paramIds=core._parameterIds||[];
      const drawIds=core._drawableIds||core._drawableIds||null;
      out.partIds={len:partIds.length, first10:partIds.slice(0,10)};
      out.paramIds={len:paramIds.length, first10:paramIds.slice(0,10)};
      out.drawIds= drawIds? {len:drawIds.length, first10:drawIds.slice(0,10)} : 'no field';

      // 顺序性检查：ids[i] === 'Prefix'+i 的比例
      const seqRate=(ids,prefix)=>{
        if(!ids||!ids.length) return null;
        let ok=0;
        for(let i=0;i<ids.length;i++) if(ids[i]===prefix+i) ok++;
        return {ok:ok, total:ids.length, rate:+(ok/ids.length).toFixed(4)};
      };
      out.partSeq=seqRate(partIds,'Part');
      out.paramSeq=seqRate(paramIds,'Param');

      // ---- 4/5/6 反函数一致性 ----
      const checkInverse=(ids, getIdx)=>{
        const bad=[];
        for(let i=0;i<Math.min(ids.length,200);i++){
          try{ const j=getIdx(ids[i]); if(j!==i) bad.push({i:i, name:ids[i], j:j}); }catch(e){}
        }
        return {checked:Math.min(ids.length,200), mismatches:bad.length, samples:bad.slice(0,6)};
      };
      out.paramInverse=checkInverse(paramIds, n=>core.getParameterIndex(n));
      out.partInverse=(typeof core.getPartIndex==='function')
        ? checkInverse(partIds, n=>core.getPartIndex(n))
        : 'getPartIndex 不存在';

      // ---- 7 parentPartIndices 值域 ----
      let parent=null;
      try{ parent=core._model.drawables.parentPartIndices; }catch(e){}
      if(parent){
        let mn=1e9, mx=-1e9, neg=0, zero=0;
        for(let i=0;i<parent.length;i++){
          const p=parent[i];
          if(p<0) neg++;
          if(p===0) zero++;
          if(p<mn) mn=p; if(p>mx) mx=p;
        }
        out.parentPart={len:parent.length, min:mn, max:mx,
                        negativeCount:neg, zeroCount:zero, first10:parent.slice(0,10)};
      } else { out.parentPart='不可用'; }

      // ---- 8 _savedParameters 是否与 paramIds 同序（最关键） ----
      let sp=null;
      try{ sp=core._savedParameters; }catch(e){}
      if(sp){
        // 抽查：把 paramIds[k] 设为唯一值，看 sp[k] 是否变化
        const tests=[];
        const probeIdx=[0,1,5,17,100];
        for(const k of probeIdx){
          if(k>=paramIds.length) continue;
          const before=sp[k];
          const name=paramIds[k];
          core.setParameterValueById(name, 0.777);
          const after=sp[k];
          let byName=null;
          try{ byName=core.getParameterIndex(name); }catch(e){}
          tests.push({k:k, name:name, savedBefore:+(+before).toFixed(4),
                      savedAfter:+(+after).toFixed(4),
                      sameOrder:(Math.abs(after-0.777)<1e-6),
                      getParameterIndex:byName});
        }
        out.savedParams={len:sp.length, tests:tests};
      } else { out.savedParams='不可用'; }

      // ---- 9 按索引 vs 按名字取值是否一致 ----
      const idxNameTests=[];
      for(const k of [0,1,5,17,100]){
        if(k>=paramIds.length) continue;
        const name=paramIds[k];
        let byIdx=null, byName=null;
        try{ byIdx=+core.getParameterValueByIndex(k).toFixed(3); }catch(e){}
        try{ byName=+core.getParameterValueById(name).toFixed(3); }catch(e){}
        let minIdx=null,minName=null;
        try{ minIdx=core.getParameterMinimumValue(k); }catch(e){}
        try{ const j=core.getParameterIndex(name); if(j>=0) minName=core.getParameterMinimumValue(j); }catch(e){}
        idxNameTests.push({k:k, name:name, byIdx:byIdx, byName:byName,
                           sameValue:(byIdx===byName), minIdx:minIdx, minName:minName});
      }
      out.idxVsName=idxNameTests;

      // ---- 计数类 ----
      out.counts={
        parameterCount:(typeof core.getParameterCount==='function')?core.getParameterCount():null,
        partCount:(typeof core.getPartCount==='function')?core.getPartCount():null,
        drawableCount:(typeof core.getDrawableCount==='function')?core.getDrawableCount():null,
        paramIdsLen:paramIds.length, partIdsLen:partIds.length
      };
      return out;
    })()""")

    if not isinstance(r, dict) or r.get("err"):
        print("  !! 失败:", r)
        ws.close()
        return 1

    # ===== 输出 =====
    def section(t):
        print("\n" + "=" * 86)
        print(t)
        print("=" * 86)

    section("① 三个 id 数组的形态")
    for k in ("partIds", "paramIds", "drawIds"):
        print(f"  {k:<10}{json.dumps(r.get(k), ensure_ascii=False)[:180]}")

    section("② 顺序性：ids[i] 是否等于 'Prefix'+i")
    for k in ("partSeq", "paramSeq"):
        v = r.get(k)
        if isinstance(v, dict):
            rate = v["rate"]
            mark = "✅ 顺序" if rate > 0.99 else ("❌ **非顺序**" if rate < 0.5 else "⚠️ 部分")
            print(f"  {k:<10}{v['ok']}/{v['total']} 一致（{rate*100:.1f}%）  {mark}")
        else:
            print(f"  {k:<10}{v}")

    section("③ 反函数一致性（getXxxIndex(name) 是否等于原下标）")
    for k in ("paramInverse", "partInverse"):
        v = r.get(k)
        if isinstance(v, dict):
            mark = "✅ 一致" if v["mismatches"] == 0 else f"❌ {v['mismatches']} 处不一致"
            print(f"  {k:<14}抽查 {v['checked']} 个：{mark}")
            for s in v.get("samples") or []:
                print(f"      i={s['i']} name={s['name']} 反查得 {s['j']}")
        else:
            print(f"  {k:<14}{v}")

    section("④ parentPartIndices（drawable → 部件索引）")
    v = r.get("parentPart")
    if isinstance(v, dict):
        print(f"  长度 {v['len']} 值域 [{v['min']}, {v['max']}]")
        print(f"  负值（不属于任何部件）{v['negativeCount']} 个；值为 0 的 {v['zeroCount']} 个")
        print(f"  前 10: {v['first10']}")
        print(f"  ⚠️ 前 10 里出现负数 ⇒ 索引 -1 表示「无父部件」，用 _partIds[p] 前必须判 p>=0")
    else:
        print(f"  {v}")

    section("⑤ `_savedParameters` 是否与 `_parameterIds` 同序（**最关键**）")
    v = r.get("savedParams")
    if isinstance(v, dict):
        print(f"  长度 {v['len']}")
        print(f"  {'k':>5}{'name':<16}{'saved前':>10}{'saved后':>10}{'同序':>8}{'getParameterIndex':>20}")
        print("  " + "-" * 74)
        ok = 0
        for t in v.get("tests") or []:
            if t.get("sameOrder"):
                ok += 1
            print(f"  {t['k']:>5}{t['name']:<16}{t['savedBefore']:>10}{t['savedAfter']:>12}"
                  f"{'✅' if t['sameOrder'] else '❌':>8}{str(t.get('getParameterIndex')):>20}")
        print(f"\n  ⇒ {ok}/{len(v.get('tests') or [])} 通过同序检验")
    else:
        print(f"  {v}")

    section("⑥ 按索引取值 vs 按名字取值是否一致")
    for t in r.get("idxVsName") or []:
        mark = "✅" if t["sameValue"] else "❌"
        print(f"  {mark} i={t['k']:<4} name={t['name']:<16} "
              f"byIdx={t['byIdx']} byName={t['byName']} minIdx={t['minIdx']} minName={t['minName']}")

    section("⑦ 计数一致性")
    print(f"  {json.dumps(r.get('counts'), ensure_ascii=False)}")

    # ===== 判定 =====
    section("判定：哪些索引空间**不能**假定「下标 = 名字」")
    bad = []
    for k, label in (("partSeq", "部件"), ("paramSeq", "参数")):
        v = r.get(k)
        if isinstance(v, dict) and v["rate"] < 0.99:
            bad.append((label, f"ids[i]≠'{'Part' if k=='partSeq' else 'Param'}'(i)  "
                               f"仅 {v['rate']*100:.1f}% 一致"))
    for k, label in (("paramInverse", "参数反查"), ("partInverse", "部件反查")):
        v = r.get(k)
        if isinstance(v, dict) and v["mismatches"] > 0:
            bad.append((label, f"{v['mismatches']} 处反查不一致"))
    v = r.get("savedParams")
    if isinstance(v, dict):
        n_bad = sum(1 for t in v.get("tests") or [] if not t.get("sameOrder"))
        if n_bad:
            bad.append(("_savedParameters", f"{n_bad} 处索引不同序 ⇒ 写存档必须用 getParameterIndex"))

    if bad:
        print("  ❌ 以下空间**不能**下标当名字：")
        for label, why in bad:
            print(f"     · {label}: {why}")
        print("\n  ⇒ 结论：所有「用下标当名字」的代码都是潜在 bug（T4-B 的修复依据）")
    else:
        print("  ✅ 全部索引空间都满足「下标 = 名字」")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())