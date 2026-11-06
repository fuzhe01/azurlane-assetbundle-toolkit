# -*- coding: utf-8 -*-
"""l2d_silk_pixel_attribution.py — 用**画面反推**定位丝袜差异落在哪个 drawable（只读，CDP）。

为什么换方法（前面几版都失败）：
  · 硬编码 drawable 编号（562/569/733）→ 三态恒 0、零参数可驱动 ⇒ 编号对不上
  · 按部件名反查 → Part136/137 的 part opacity 恒 1，名下 drawable 恒 0
  · 改 part opacity 也改不动 ⇒ 不是部件级
  ⇒ **不再猜编号/部件，直接从画面反推**：
     对每个 drawable 取它的屏幕包围盒，比较「穿丝袜 vs 脱丝袜」两组
     在同一动作同一帧该区域内的像素差异。
     差异大的 drawable = 「丝袜状态改变了它」。

判据（每项都可证伪）：
  ① 两组 Stock2 确实不同（设值后立即读回确认）
  ② 动作确实在播（currentGroup == 目标）
  ③ 逐 drawable 区域差异率 > 1% 即登记
  ④ 输出这些 drawable 的部件名（用 _partIds[parent[i]]）+ 中文名
"""
import base64
import json
import os
import struct
import subprocess
import sys
import time
import urllib.request
import zlib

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


def png_pixels(raw):
    if not raw or raw[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    pos = 8
    w = h = bitdepth = colortype = None
    idat = b""
    while pos < len(raw):
        ln = struct.unpack(">I", raw[pos:pos + 4])[0]
        typ = raw[pos + 4:pos + 8]
        data = raw[pos + 8:pos + 8 + ln]
        if typ == b"IHDR":
            w, h, bitdepth, colortype = struct.unpack(">IIBB", data[:10])
        elif typ == b"IDAT":
            idat += data
        elif typ == b"IEND":
            break
        pos += 12 + ln
    if w is None or bitdepth != 8:
        return None
    try:
        dec = zlib.decompress(idat)
    except Exception:
        return None
    ch = {0: 1, 2: 3, 4: 2, 6: 4}.get(colortype)
    if not ch:
        return None
    stride = w * ch
    out = bytearray()
    prev = bytearray(stride)
    p = 0
    for _y in range(h):
        if p >= len(dec):
            break
        f = dec[p]; p += 1
        line = bytearray(dec[p:p + stride]); p += stride
        if f == 1:
            for i in range(ch, stride):
                line[i] = (line[i] + line[i - ch]) & 0xFF
        elif f == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif f == 3:
            for i in range(stride):
                a = line[i - ch] if i >= ch else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 0xFF
        elif f == 4:
            for i in range(stride):
                a = line[i - ch] if i >= ch else 0
                b = prev[i]
                c = prev[i - ch] if i >= ch else 0
                pp = a + b - c
                pa, pb, pc = abs(pp - a), abs(pp - b), abs(pp - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 0xFF
        out += line
        prev = line
    return (w, h, ch, bytes(out))


def rect_diff(a, b, box, tol=8):
    """在两图的 box=[x0,y0,x1,y1] 区域内算差异率。"""
    pa, pb = png_pixels(a), png_pixels(b)
    if not pa or not pb or pa[0] != pb[0] or pa[1] != pb[1]:
        return None
    w, h, ch, da = pa
    _, _, _, db = pb
    x0, y0, x1, y1 = box
    x0 = max(0, min(w - 1, int(x0)))
    x1 = max(0, min(w - 1, int(x1)))
    y0 = max(0, min(h - 1, int(y0)))
    y1 = max(0, min(h - 1, int(y1)))
    if x1 <= x0 or y1 <= y0:
        return None
    n = 0
    diff = 0
    for y in range(y0, y1 + 1):
        row = y * w * ch
        for x in range(x0, x1 + 1):
            n += 1
            off = row + x * ch
            for k in range(min(ch, 3)):
                if abs(da[off + k] - db[off + k]) > tol:
                    diff += 1
                    break
    return diff / n if n else None


def arg(n, d=None):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


SRV = arg("--port", "8777")
SHIP = arg("--ship", "ougen_8")
PORT = int(arg("--cdp", "10100"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_silkpix_{PORT}")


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

    def rpc(method, params, timeout=180):
        _id[0] += 1
        mid = _id[0]
        ws.send(json.dumps({"id": mid, "method": method, "params": params}))
        end = time.time() + timeout
        while time.time() < end:
            try:
                m = json.loads(ws.recv())
            except Exception:
                return None
            if m.get("id") == mid:
                return m.get("result")
        return None

    def ev(expr, timeout=300):
        r = rpc("Runtime.evaluate", {"expression": expr, "awaitPromise": True,
                                     "returnByValue": True, "timeout": timeout * 1000})
        if r is None:
            return {"err": "no result"}
        if "exceptionDetails" in r:
            return {"err": json.dumps(r["exceptionDetails"], ensure_ascii=False)[:400]}
        return r.get("result", {}).get("value")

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

    box = ev("""(()=>{const a=l2State&&l2State.app; const v=a&&a.view;
      if(!v) return null; const r=v.getBoundingClientRect();
      return {x:r.left,y:r.top,w:r.width,h:r.height,dpr:(v.width/r.width)||1};})()""")
    if not isinstance(box, dict):
        print("!! 拿不到画布框")
        ws.close()
        return 2
    print(f"  画布: {box}")

    def shot():
        r = rpc("Page.captureScreenshot", {
            "format": "png", "fromSurface": True,
            "clip": {"x": box["x"], "y": box["y"], "width": box["w"], "height": box["h"],
                     "scale": 1}})
        return base64.b64decode(r["data"]) if (r and "data" in r) else None

    def drawable_rects():
        """返回每个 drawable 在**截图坐标系**内的包围盒。"""
        return ev("""(()=>{
          const a=l2State&&l2State.app;
          const im=a.stage.children[0].internalModel, c=im.coreModel;
          const mdl=a.stage.children[0];
          const ppu=im.pixelsPerUnit||1;
          const cux=im.width/ppu, cuy=im.height/ppu, s=mdl.scale.x;
          const nd=c.getDrawableCount();
          const toCanvas=(vx,vy)=>{
            // 模型本地(V空间) → stage → 画布像素
            const sx=mdl.x+(vx+cux/2)*ppu*s;
            const sy=mdl.y+(cuy/2-vy)*ppu*s;
            const r=a.view.getBoundingClientRect();
            return [sx-(mdl.x-(im.width/2)*s/ppu*0+0), sy];  // stage 坐标 ≈ 画布内坐标
          };
          let parent=null;
          try{ parent=c._model.drawables.parentPartIndices; }catch(e){}
          const pids=c._partIds||[];
          const OP=(i)=>{ try{
            for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
              if(typeof c[fn]==='function') return +Number(c[fn](i)).toFixed(2);
            }}catch(e){} return null; };
          const out=[];
          for(let i=0;i<nd;i++){
            const vp=c.getDrawableVertexPositions(i);
            if(!vp||vp.length<4){ continue; }
            let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
            for(let k=0;k+1<vp.length;k+=2){
              const st=toCanvas(vp[k],vp[k+1]);
              if(st[0]<x0)x0=st[0]; if(st[0]>x1)x1=st[0];
              if(st[1]<y0)y0=st[1]; if(st[1]>y1)y1=st[1];
            }
            const op=OP(i);
            if(op===null||op<0.01) continue;   // 不可见的不看
            const part=(parent&&parent[i]>=0)?String(pids[parent[i]]||''):'';
            out.push({i:i, box:[+x0.toFixed(0),+y0.toFixed(0),+x1.toFixed(0),+y1.toFixed(0)],
                      op:op, part:part});
          }
          return out;
        })()""")

    def set_silk(shop):
        s2 = 0 if shop == "on" else 1
        ev("""(()=>{ const a=l2State&&l2State.app;
          const c=a.stage.children[0].internalModel.coreModel;
          try{ c.setParameterValueById('Stock1',0); }catch(e){}
          try{ c.setParameterValueById('Stock2',%d); }catch(e){}
          try{ const i=c.getParameterIndex('Stock1');
               if(i>=0&&c._savedParameters) c._savedParameters[i]=0; }catch(e){}
          try{ const i=c.getParameterIndex('Stock2');
               if(i>=0&&c._savedParameters) c._savedParameters[i]=%d; }catch(e){}
          try{ c.update(); }catch(e){} return true; })()""" % (s2, s2))
        time.sleep(0.4)
        return ev("""(()=>{ const a=l2State&&l2State.app;
          const c=a.stage.children[0].internalModel.coreModel;
          return {S1:+c.getParameterValueById('Stock1').toFixed(2),
                  S2:+c.getParameterValueById('Stock2').toFixed(2)}; })()""")

    def play_and_capture(grp):
        ev("(()=>{ try{ window.__l2play&&window.__l2play('idle'); }catch(e){} return true; })()")
        time.sleep(2.4)
        ev("(()=>{ try{ window.__l2play&&window.__l2play(%s); }catch(e){} return true; })()"
           % json.dumps(grp))
        t0 = time.time()
        while time.time() - t0 < 2.2:
            time.sleep(0.2)
            cg = ev("""(()=>{try{const a=l2State&&l2State.app;
              return (a.stage.children[0].internalModel.motionManager.state.currentGroup)||null;}catch(e){return null;}})()""")
            if cg == grp:
                return shot()
        return None

    print("\n" + "=" * 90)
    print("逐 drawable 区域差异（穿丝袜 vs 脱丝袜）")
    print("=" * 90)

    # 先取 drawable 区域（在 idle 态，几何稳定）
    ev("(()=>{ try{ window.__l2play&&window.__l2play('idle'); }catch(e){} return true; })()")
    time.sleep(2.4)
    rects = drawable_rects()
    print(f"  可见 drawable {len(rects) if isinstance(rects, list) else '?'} 个")

    # 部件中文名
    meta_p = os.path.join(ROOT, "Output", "gallery_v2", "l2d_runtime_meta.json")
    part_cn = {}
    if os.path.isfile(meta_p):
        with open(meta_p, encoding="utf-8") as f:
            md = json.load(f)
        part_cn = (md.get(SHIP) or {}).get("parts") or {}

    all_diffs = {}
    for grp in ("idle", "touch_drag1"):
        print(f"\n【{grp}】")
        st_on = set_silk("on")
        imgOn = play_and_capture(grp)
        st_off = set_silk("off")
        imgOff = play_and_capture(grp)
        print(f"  设值确认: 穿={json.dumps(st_on, ensure_ascii=False)}  "
              f"脱={json.dumps(st_off, ensure_ascii=False)}")
        if not imgOn or not imgOff:
            print("  ⚠️ 截图失败")
            continue

        hits = []
        for rc in (rects or []):
            # 包围盒外扩 2px 容差
            b = [rc["box"][0] - 2, rc["box"][1] - 2, rc["box"][2] + 2, rc["box"][3] + 2]
            d = rect_diff(imgOn, imgOff, b)
            if d is not None and d > 0.01:
                cn = part_cn.get(rc["part"], "")
                hits.append((d, rc["i"], rc["part"], cn, rc["op"]))
        hits.sort(reverse=True)
        print(f"  区域差异 >1% 的 drawable: {len(hits)} 个")
        for d, i, part, cn, op in hits[:15]:
            print(f"    drawable {i:<5} 部件={part:<10} {cn[:14]:<16} "
                  f"opacity={op}  区域差异 {d*100:.1f}%")
        all_diffs[grp] = hits

    # 结论
    print("\n" + "=" * 90)
    print("判定")
    print("=" * 90)
    for grp, hits in all_diffs.items():
        print(f"\n  【{grp}】差异 drawable {len(hits)} 个")
        if hits:
            silk_hits = [h for h in hits if "丝袜" in (h[3] or "") or "腿" in (h[3] or "") or "裸足" in (h[3] or "")]
            print(f"    其中丝袜/腿相关: {len(silk_hits)} 个")
            for d, i, part, cn, op in silk_hits[:10]:
                print(f"      ★ d{i:<5} {part:<10} {cn:<16} 差异 {d*100:.1f}%")
            if not silk_hits:
                print(f"    ⚠️ **差异不在丝袜/腿类部件** ⇒ 说明丝袜视觉上没变（固定播放成立）")
                print(f"       实际变化的部件：{[h[3] for h in hits[:6]]}")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())