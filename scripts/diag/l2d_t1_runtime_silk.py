# -*- coding: utf-8 -*-
"""l2d_t1_runtime_silk.py — T1 运行时：播 touch_drag1/2/3 时丝袜相关参数的真实值（只读，CDP）。

离线分析结论（l2d_t1_fixed_params.py）：
  touch_drag1/2/3 的曲线里：
    Param500【丝袜避让】= 1（定值）   ← idle 里是 0
    Param506【l2d丝袜胶水on】= 1（定值） ← idle 里是 0
  而 §200 已让 Param500 跟随 Stock2（COSTUME_FOLLOW）。

本脚本验证运行时：
  ① 穿丝袜（Stock2=0）时播 touch_drag1，Param500/506 实际是多少
  ② 视觉上，穿丝袜 vs 不穿丝袜 播同一动作，画面是否**不同**
     —— 若相同，说明「固定播放」确实存在（用户的描述）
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


def diff_ratio(a, b, tol=8):
    pa, pb = png_pixels(a), png_pixels(b)
    if not pa or not pb or pa[0] != pb[0] or pa[1] != pb[1]:
        return None
    w, h, ch, da = pa
    _, _, _, db = pb
    n = w * h
    if n == 0:
        return None
    diff = 0
    for i in range(0, min(len(da), len(db)), ch):
        for k in range(min(ch, 3)):
            if abs(da[i + k] - db[i + k]) > tol:
                diff += 1
                break
    return diff / n


def arg(n, d=None):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


SRV = arg("--port", "8777")
SHIP = arg("--ship", "ougen_8")
PORT = int(arg("--cdp", "10012"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_t1rt_{PORT}")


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
                    ws = websocket.create_connection(t["websocketDebuggerUrl".replace("websocket","webSocket")], timeout=90)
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

    def rpc(method, params, timeout=120):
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

    def ev(expr, timeout=180):
        r = rpc("Runtime.evaluate", {"expression": expr, "awaitPromise": True,
                                     "returnByValue": True, "timeout": timeout * 1000})
        if r is None:
            return {"err": "no result"}
        if "exceptionDetails" in r:
            return {"err": json.dumps(r["exceptionDetails"], ensure_ascii=False)[:300]}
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
      return {x:r.left,y:r.top,w:r.width,h:r.height};})()""")
    if not isinstance(box, dict):
        print("!! 拿不到画布框")
        ws.close()
        return 2

    def shot():
        r = rpc("Page.captureScreenshot", {
            "format": "png", "fromSurface": True,
            "clip": {"x": box["x"], "y": box["y"], "width": box["w"], "height": box["h"],
                     "scale": 1}})
        return base64.b64decode(r["data"]) if (r and "data" in r) else None

    def play_freeze_shot(group, wait=4.5):
        ev("(()=>{ try{ window.__l2play&&window.__l2play(%s); }catch(e){} return true; })()"
           % json.dumps(group))
        time.sleep(wait)
        ev("""(()=>{ try{
          const a=l2State&&l2State.app;
          const im=a.stage.children[0].internalModel;
          const q=(im.motionManager.queueManager._motions)||[];
          const e=q.find(x=>x&&x._motion&&!x._finished)||q[q.length-1];
          if(e&&e._motion&&!e._motion.__frozen){
            e._motion.__frozen=true;
            e._motion.doUpdateParameters=function(){ return false; };
          }
        }catch(e){} return true; })()""")
        time.sleep(0.4)
        img = shot()
        st = ev("""(()=>{
          const a=l2State&&l2State.app;
          const c=a.stage.children[0].internalModel.coreModel;
          const g=(p)=>{ try{ return +c.getParameterValueById(p).toFixed(3); }catch(e){ return null; } };
          const OP=(i)=>{ try{
            for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
              if(typeof c[fn]==='function') return +Number(c[fn](i)).toFixed(2);
            }}catch(e){} return null; };
          return {cg:(a.stage.children[0].internalModel.motionManager.state.currentGroup)||null,
                  Stock1:g('Stock1'), Stock2:g('Stock2'),
                  p500:g('Param500'), p506:g('Param506'), p352:g('Param352'),
                  d733:OP(733), d569:OP(569), d562:OP(562)};
        })()""")
        return img, st

    def set_silk(shop):
        """shop: 'on' = 穿全丝袜（Stock2=0, Stock1=0）, 'off' = 脱（Stock2=1）"""
        if shop == "on":
            ev("""(()=>{ const a=l2State&&l2State.app;
              const c=a.stage.children[0].internalModel.coreModel;
              for(const [p,v] of [['Stock1',0],['Stock2',0]]){
                try{ c.setParameterValueById(p,v); }catch(e){}
                try{ const i=c.getParameterIndex(p);
                     if(i>=0&&c._savedParameters) c._savedParameters[i]=v; }catch(e){}
              }
              try{ c.update(); }catch(e){} return true; })()""")
        else:
            ev("""(()=>{ const a=l2State&&l2State.app;
              const c=a.stage.children[0].internalModel.coreModel;
              for(const [p,v] of [['Stock1',0],['Stock2',1]]){
                try{ c.setParameterValueById(p,v); }catch(e){}
                try{ const i=c.getParameterIndex(p);
                     if(i>=0&&c._savedParameters) c._savedParameters[i]=v; }catch(e){}
              }
              try{ c.update(); }catch(e){} return true; })()""")
        time.sleep(0.5)

    print("=" * 90)
    print("核心验证：同一动作，穿丝袜 vs 不穿丝袜，画面是否不同？")
    print("=" * 90)

    results = {}
    for grp in ("touch_drag1", "touch_drag2", "touch_drag3"):
        print(f"\n【{grp}】")
        # A: 穿丝袜
        set_silk("on")
        time.sleep(0.6)
        imgA, stA = play_freeze_shot(grp)
        print(f"  穿丝袜: {json.dumps(stA, ensure_ascii=False)}")

        # 重播（让动作从开始就在穿丝袜状态）
        ev("(()=>{ try{ window.__l2play&&window.__l2play('idle'); }catch(e){} return true; })()")
        time.sleep(2.5)

        # B: 脱丝袜
        set_silk("off")
        time.sleep(0.6)
        imgB, stB = play_freeze_shot(grp)
        print(f"  脱丝袜: {json.dumps(stB, ensure_ascii=False)}")

        d = diff_ratio(imgA, imgB)
        results[grp] = (d, stA, stB)
        print(f"  ⇒ 穿 vs 脱 像素差异: {'%.2f%%' % (d*100) if d is not None else '?'}")

        # 复位
        ev("(()=>{ try{ window.__l2play&&window.__l2play('idle'); }catch(e){} return true; })()")
        time.sleep(2.5)
        set_silk("on")

    print("\n" + "=" * 90)
    print("判定")
    print("=" * 90)
    ok = True
    for grp, (d, stA, stB) in results.items():
        if d is None:
            print(f"  {grp:<14} 解析失败")
            ok = False
            continue
        tag = "✅ 有差异" if d > 0.005 else "❌ **完全相同（固定播放）**"
        print(f"  {grp:<14} 穿/脱差异 {d*100:.2f}%  {tag}")
        if d <= 0.005:
            ok = False
            print(f"     穿丝袜时参数: stock1={stA.get('Stock1')} stock2={stA.get('Stock2')} "
                  f"p500={stA.get('p500')} p506={stA.get('p506')}")
            print(f"     脱丝袜时参数: stock1={stB.get('Stock1')} stock2={stB.get('Stock2')} "
                  f"p500={stB.get('p500')} p506={stB.get('p506')}")

    print("\n" + ("✅ 丝袜状态**会影响**三个动作的画面（非固定播放）"
                  if ok else "❌ **确认 T1：三个动作的播放在穿/脱丝袜时画面相同（固定播放）**"))

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())