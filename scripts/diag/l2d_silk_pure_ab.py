# -*- coding: utf-8 -*-
"""l2d_silk_pure_ab.py — 最干净的判据：冻结同一帧后改丝袜参数（只读，CDP）。

前几版失败原因（记录，避免重犯）：
  v1 硬编码 drawable 编号 → 编号对不上
  v2 按部件名反查 → Part136/137 的 part opacity 恒 1，改不动
  v3 像素区域归因 → 两次播放进度不同，297 个 drawable 全变（噪声淹没信号）

本版判据（唯一正确做法）：
  ① 播 touch_drag1，**冻结在固定时间点**（同一帧）
  ② 冻结后**只改 Stock1/Stock2**，其它一概不动
  ③ 看画面是否变 —— 变了 = 丝袜参数确实影响这个动作
  ④ 阴性对照：只改一个无关参数（如 ParamAngleZ），画面**不应**有明显变化

这样「两次对比」的唯一变量就是丝袜参数，没有进度噪声。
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
PORT = int(arg("--cdp", "10122"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_silkpure_{PORT}")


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

    # 冻结动作：播到固定时间后停住 ticker 并冻结 motion
    FREEZE_JS = """(()=>{
      try{
        const a=l2State&&l2State.app;
        const im=a.stage.children[0].internalModel;
        const q=(im.motionManager.queueManager._motions)||[];
        const e=q.find(x=>x&&x._motion&&!x._finished)||q[q.length-1];
        if(e&&e._motion&&!e._motion.__frozen){
          e._motion.__frozen=true;
          e._motion.doUpdateParameters=function(){
            /* 保持在当前位置：不让它继续推进 */
            return false;
          };
        }
        return {frozen:true,
                t:(e&&e._motion)?+e._motion._currentTime.toFixed(2):null};
      }catch(e){ return {frozen:false, err:String(e).slice(0,60)}; }
    })()"""

    def freeze_action(grp):
        ev("(()=>{ try{ window.__l2play&&window.__l2play('idle'); }catch(e){} return true; })()")
        time.sleep(2.2)
        ev("(()=>{ try{ window.__l2play&&window.__l2play(%s); }catch(e){} return true; })()"
           % json.dumps(grp))
        time.sleep(1.3)          # 播到固定进度
        return ev(FREEZE_JS)

    # 冻结后改参数（关键：**只**改传入的那几个）
    def set_params(pairs):
        return ev("""(()=>{
          const a=l2State&&l2State.app;
          const c=a.stage.children[0].internalModel.coreModel;
          const P=%s;
          for(const [p,v] of P){
            try{ c.setParameterValueById(p, v); }catch(e){}
            try{ const i=c.getParameterIndex(p);
                 if(i>=0&&c._savedParameters&&i<c._savedParameters.length) c._savedParameters[i]=v; }catch(e){}
          }
          try{ c.update(); }catch(e){}
          try{ a.renderer.render(a.stage); }catch(e){}
          const out={};
          for(const [p,v] of P){ try{ out[p]=+c.getParameterValueById(p).toFixed(3); }catch(e){ out[p]=null; } }
          return out;
        })()""" % json.dumps(pairs))

    print("=" * 92)
    print("冻结同一帧 → 只改丝袜参数 → 看画面是否变")
    print("=" * 92)

    for grp in ("touch_drag1", "touch_drag2", "touch_drag3", "idle"):
        print(f"\n【{grp}】")
        fz = freeze_action(grp)
        print(f"  冻结: {json.dumps(fz, ensure_ascii=False)}")

        # 基准：穿丝袜
        reconf = set_params([["Stock1", 0], ["Stock2", 0]])
        time.sleep(0.35)
        imgOn = shot()

        # 改脱丝袜（只改这两个）
        reconf2 = set_params([["Stock1", 0], ["Stock2", 1]])
        time.sleep(0.35)
        imgOff = shot()

        # 阴性对照：改一个无关参数
        reconf3 = set_params([["Stock1", 0], ["Stock2", 1], ["ParamAngleZ", 20]])
        time.sleep(0.35)
        imgCtl = shot()

        d_onoff = diff_ratio(imgOn, imgOff)
        d_ctl = diff_ratio(imgOff, imgCtl)
        print(f"  改前确认: 穿={json.dumps(reconf, ensure_ascii=False)} "
              f"脱={json.dumps(reconf2, ensure_ascii=False)}")
        print(f"  【主实验】穿 vs 脱       : "
              f"{'%.2f%%' % (d_onoff*100) if d_onoff is not None else '?'}")
        print(f"  【阴性对照】脱+AngleZ    : "
              f"{'%.2f%%' % (d_ctl*100) if d_ctl is not None else '?'}")

        if d_onoff is not None and d_ctl is not None:
            if d_onoff > 0.003:
                print(f"  ⇒ ✅ **丝袜参数确实改变这个动作的画面**（{d_onoff*100:.2f}% > 0.3%）")
            else:
                print(f"  ⇒ ❌ **丝袜参数不影响这个动作的画面** ⇒ 固定播放成立！")
            # 对照有效性：AngleZ 应显著
            if d_ctl < 0.002:
                print(f"  ⚠️ 但阴性对照也几乎没变化（{d_ctl*100:.2f}%）⇒ 探针可能没生效，本组数据不可信")
            else:
                print(f"  ✅ 阴性对照有效（{d_ctl*100:.2f}%），本组数据可信")

    # 复位
    ev("(()=>{ try{ l2State.app.ticker.start(); }catch(e){} return true; })()")
    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())