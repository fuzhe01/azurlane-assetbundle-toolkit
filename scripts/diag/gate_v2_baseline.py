# -*- coding: utf-8 -*-
"""gate_v2_baseline.py — 基线 v2：每动作组独立会话，只播一次只冻结一次。

为什么推翻 v1（记下来，这是本轮最深的一个坑）：
  v1 在同一会话里「逐动作组重播 → 冻结 → 读」。
  实测（`gate_sameprocess_stability.py`，yilishabai_6/touch_special）：
    第1/2/3 次一致，**第4/5 次才差**（d650 0.187→0.175、d711 0.807→0.8）
    ⇒ 不是物理、不是呼吸，是**重播残留**：同一会话反复 startMotion 会累积状态
      （动作混合权重、partOpacity、mask 上下文等）。

  ⇒ **重播本身就引入差异。** 正确的基线必须：
      一个 (模型, 动作组) = 一个**全新会话** = 只播一次 = 只冻结一次 = 只读一次。

  代价：会话启动 ~5 秒 × N 动作组。3 模型 106 组 ≈ 9 分钟，可接受。

设计要点：
  ① 每个动作组一个独立 profile（互不污染）
  ② 播放后**只等到固定时间戳**（读 `_currentTime` 确认 ≥ 目标），不靠盲等
  ③ 冻结：停 ticker + 关呼吸/眨眼/视线（物理保留，因为它此时是确定的——只播一次）
  ④ 快照：drawable opacity + Part opacity + 参数 + 像素哈希
  ⑤ 每个快照都记录 `curTime` 用于事后校验「真的到了同一帧」
"""
import argparse
import base64
import hashlib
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
import paths as P  # noqa: E402

BROWSER = P.CHROME
BASE_URL = os.environ.get("GALLERY_URL") or "http://127.0.0.1:8777/gallery_v2/index.html"

FREEZE_JS = """(()=>{
  const a=l2State&&l2State.app;
  const im=a.stage.children[0].internalModel;
  const info={};
  try{ a.ticker.stop(); info.tickerOff=true; }catch(e){ info.tickerErr=''+e; }
  try{ if(im.breath&&!im.breath.__off){ im.breath.__off=im.breath.updateParameters;
    im.breath.updateParameters=function(){}; info.breathOff=true; } }catch(e){}
  try{ if(im.eyeBlink&&!im.eyeBlink.__off){ im.eyeBlink.__off=im.eyeBlink.updateParameters;
    im.eyeBlink.updateParameters=function(){}; info.blinkOff=true; } }catch(e){}
  try{ if(im.focusController&&!im.focusController.__off){
    im.focusController.__off=im.focusController.update;
    im.focusController.update=function(){}; info.focusOff=true; } }catch(e){}
  /* 🔴 物理：实测跨会话残留 2~16 个 drawable 的千分位差异
     （d105 0.48→0.481、d547 0.208→0.202），全部落在物理驱动的 Part
     （Part45/47/123/146/173）。物理是阻尼系统，有累积状态 ⇒ 必须关。 */
  try{ if(im.physics&&!im.physics.__off){
    im.physics.__off=im.physics.evaluate; im.physics.evaluate=function(){};
    info.physicsOff=true; } }catch(e){}
  return info;
})()"""

SNAP_JS = """(()=>{
  const a=l2State&&l2State.app;
  const im=a.stage.children[0].internalModel;
  const c=im.coreModel;
  const nd=c.getDrawableCount(), np=c.getParameterCount();
  const OP=(i)=>{ try{
    for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
      if(typeof c[fn]==='function') return +Number(c[fn](i)).toFixed(3);
    }}catch(e){} return null; };
  let parent=null; try{ parent=c._model.drawables.parentPartIndices; }catch(e){}
  const pids=c._partIds||[];
  const o=[], parts=[];
  for(let i=0;i<nd;i++){ o.push(OP(i));
    parts.push((parent&&parent[i]>=0)?String(pids[parent[i]]||''):''); }
  const pv=[], pn=[];
  for(let i=0;i<np;i++){
    try{ pv.push(+c.getParameterValueByIndex(i).toFixed(4)); }catch(e){ pv.push(null); }
    try{ pn.push(String(c._parameterIds[i]||'')); }catch(e){ pn.push(''); }
  }
  const npart=(typeof c.getPartCount==='function')?c.getPartCount():(pids.length||0);
  const po=[];
  for(let i=0;i<npart;i++){ try{ po.push(+Number(c.getPartOpacityByIndex(i)).toFixed(3)); }
    catch(e){ po.push(null); } }

  /* 动作进度（用于事后校验「真的到了同一帧」）
     🔴 2026-11-04 修正两次：
       ① `_currentTime` 属于 **CubismBreath（呼吸层）**，不是 motion — 读它恒得 0
       ② `_userTimeSeconds` 挂在 **`queueManager`** 上，**不在** `motionManager` —
          实测（`gate_motion_time_probe.py`）：
            motionManager 的 keys 里没有任何 time 字段
            queueManager 的 keys = ["_userTimeSeconds","_eventCustomData","_motions","_eventCallBack"]
            队列项有 getStartTime()/getStartTime()/getEndTime()/getStateTime()
     ⇒ 进度 = queueManager._userTimeSeconds - entry.getStartTime() */
  let curTime=null, dur=null, grp=null, weight=null;
  try{
    const mm=im.motionManager;
    grp=(mm.state&&mm.state.currentGroup)||null;
    const qm=mm.queueManager||null;
    const arr=(qm&&(qm._motions||qm.motions))||[];
    const e=arr[0]||null;
    if(e){
      try{
        const st=e._startTimeSeconds, ct=e._stateTimeSeconds;
        if(typeof st==='number'&&typeof ct==='number') curTime=+Math.max(0,ct-st).toFixed(3);
      }catch(err){}
      try{
        if(typeof e._endTimeSeconds==='number'&&e._endTimeSeconds>e._startTimeSeconds)
          dur=+(e._endTimeSeconds-e._startTimeSeconds).toFixed(3);
      }catch(err){}
      try{ weight=+Number(e._stateWeight||0).toFixed(3); }catch(err){}
    }
  }catch(err){}
  return {nd:nd, np:np, npart:npart, drawOps:o, drawParts:parts, partOps:po,
          params:pv, paramNames:pn, partIds:pids.slice(0),
          curTime:curTime, dur:dur, cg:grp};
})()"""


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
                brow = prev[i]
                cc = prev[i - ch] if i >= ch else 0
                pp = a + brow - cc
                pa, pb, pc = abs(pp - a), abs(pp - brow), abs(pp - cc)
                pr = a if (pa <= pb and pa <= pc) else (brow if pb <= pc else cc)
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


class OneShot:
    """一个 (模型, 动作组) 的独立会话：只播一次、冻结一次、读一次。"""

    def __init__(self, model, group, port, wait_ms=1400):
        self.model = model
        self.group = group
        self.port = port
        self.wait_ms = wait_ms
        self.profile = os.path.join(P.ROOT, ".diag",
                                    "gatev2", f"{model}__{group}".replace("/", "_")[:80])
        self.ws = None
        self._id = 0

    def _kill(self):
        ps = ("$ErrorActionPreference='SilentlyContinue';"
              "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
              "Where-Object { $_.CommandLine -like '*%s*' } | "
              "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
              % self.profile.replace("\\", "\\\\"))
        subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def ev(self, expr, tmo=300):
        self._id += 1
        self.ws.send(json.dumps({"id": self._id, "method": "Runtime.evaluate",
                                 "params": {"expression": expr, "awaitPromise": True,
                                            "returnByValue": True,
                                            "timeout": tmo * 1000}}))
        end = time.time() + tmo
        while time.time() < end:
            try:
                m = json.loads(self.ws.recv())
            except Exception:
                return {"err": "recv"}
            if m.get("id") == self._id:
                r = m.get("result", {})
                if "exceptionDetails" in r:
                    return {"err": json.dumps(r["exceptionDetails"],
                                              ensure_ascii=False)[:300]}
                return r.get("result", {}).get("value")
        return {"err": "timeout"}

    def rpc(self, method, params=None, tmo=120):
        self._id += 1
        mid = self._id
        d = {"id": mid, "method": method}
        if params:
            d["params"] = params
        self.ws.send(json.dumps(d))
        end = time.time() + tmo
        while time.time() < end:
            try:
                m = json.loads(self.ws.recv())
            except Exception:
                return None
            if m.get("id") == mid:
                return m.get("result")
        return None

    def run(self):
        self._kill()
        time.sleep(0.4)
        url = f"{BASE_URL}?ship={self.model}"
        chrome_tree.launch([
            BROWSER, f"--remote-debugging-port={self.port}", "--remote-allow-origins=*",
            f"--user-data-dir={self.profile}", "--no-first-run",
            "--no-default-browser-check", "--headless=new",
            "--window-size=1400,950", url],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(120):
            try:
                for t in json.load(urllib.request.urlopen(
                        f"http://127.0.0.1:{self.port}/json")):
                    if "gallery_v2" not in t.get("url", ""):
                        continue
                    if t.get("webSocketDebuggerUrl"):
                        self.ws = websocket.create_connection(
                            t["webSocketDebuggerUrl"], timeout=90)
                        break
            except Exception:
                pass
            if self.ws:
                break
            time.sleep(0.5)
        if not self.ws:
            return None

        ready = ("(()=>{try{const a=(typeof l2State!=='undefined'&&l2State)?l2State.app:null;"
                 "const m=a&&a.stage&&a.stage.children&&a.stage.children[0];"
                 "return !!(m&&m.internalModel);}catch(e){return false}})()")
        for _ in range(140):
            if self.ev(ready) is True:
                break
            time.sleep(0.5)
        else:
            self.ws.close()
            return None
        time.sleep(2.2)

        box = self.ev("""(()=>{const a=l2State&&l2State.app; const v=a&&a.view;
          if(!v) return null; const r=v.getBoundingClientRect();
          return {x:r.left,y:r.top,w:r.width,h:r.height};})()""")

        # 只播一次（不先播 idle —— 减少一次 startMotion）
        # 🔴 2026-11-04 关键修正（基线不可复现的最终原因）：
        #   初版「轮询到执行时间 ≥ 1.7s 就冻结」 ⇒ 实测 ct=2 vs 2.017
        #   ⇒ 差 0.017s ≈ 1 帧 @60fps ⇒ 动作曲线值全不同 ⇒ 一切都不一致。
        #   **修法：直接设 `_stateTimeSeconds = _startTimeSeconds + 目标`**，
        #   把帧位置精确锚定到同一时间点，再冻结。
        #   真源依据（vendor + 页面 `_timingOf`）：
        #     elapsed = _stateTimeSeconds - _startTimeSeconds
        if self.group != "idle":
            self.ev("(()=>{ try{ window.__l2play&&window.__l2play(%s); }catch(e){} return true; })()"
                    % json.dumps(self.group))
            time.sleep(0.45)          # 等动作入场（只影响是否已 startMotion）
        else:
            time.sleep(2.2)

        # ① 先停 ticker（冻结时钟）——必须在设帧**之前**，否则 ticker 会继续推进时间
        fz = self.ev(FREEZE_JS)
        time.sleep(0.12)

        # ② 设精确帧（此时 ticker 已停，值不会被覆盖）
        target = self.wait_ms / 1000
        self.ev("""(()=>{
          const a=l2State&&l2State.app;
          const im=a.stage.children[0].internalModel;
          const mm=im.motionManager;
          const qm=mm.queueManager||null;
          const arr=(qm&&(qm._motions||qm.motions))||[];
          const e=arr[0]||null;
          if(!e) return {err:'no entry'};
          const st=e._startTimeSeconds;
          if(typeof st!=='number') return {err:'no start'};
          try{ e._stateTimeSeconds = st + %s; }catch(x){}
          return {ok:true, start:st, target:%s};
        })()""" % (target, target))
        time.sleep(0.1)

        # ③ 用设好的时间求值一次，然后读快照
        time.sleep(0.18)
        # 强制出帧
        self.ev("""(()=>{ const a=l2State&&l2State.app;
          try{ a.stage.children[0].internalModel.coreModel.update(); }catch(e){}
          try{ a.renderer.render(a.stage); }catch(e){} return true; })()""")
        time.sleep(0.15)

        snap = self.ev(SNAP_JS)
        img1 = (self.rpc("Page.captureScreenshot", {
            "format": "png", "fromSurface": True,
            "clip": {"x": box["x"], "y": box["y"], "width": box["w"],
                     "height": box["h"], "scale": 1}})
                if isinstance(box, dict) else None)
        img1 = base64.b64decode(img1["data"]) if (img1 and "data" in img1) else None
        time.sleep(0.2)
        img2 = self.rpc("Page.captureScreenshot", {
            "format": "png", "fromSurface": True,
            "clip": {"x": box["x"], "y": box["y"], "width": box["w"],
                     "height": box["h"], "scale": 1}})
        img2 = base64.b64decode(img2["data"]) if (img2 and "data" in img2) else None
        static = diff_ratio(img1, img2)

        self.ws.close()
        if not isinstance(snap, dict) or snap.get("err"):
            return None
        snap["freezeInfo"] = fz
        snap["static"] = round(static * 100, 4) if static is not None else None
        snap["stable"] = bool(static is not None and static < 0.002)
        snap["pxHash"] = hashlib.sha1(img1 or b"").hexdigest()[:16] if img1 else None
        return snap


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('gate_v2_baseline'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default=None)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--out", default=None)
    ap.add_argument("--port", type=int, default=13000)
    ap.add_argument("--wait", type=int, default=1400)
    args = ap.parse_args()

    l2d_dir = P.LIVE2D_OUT
    if args.models:
        models = [x.strip() for x in args.models.split(",")]
    else:
        models = sorted(d for d in os.listdir(l2d_dir)
                        if os.path.isdir(os.path.join(l2d_dir, d)))
    out = args.out or os.path.join(P.ROOT, ".diag", "gate", "v2_default.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)

    result = {}
    port = args.port
    total = unstable = failed = 0

    for mi, model in enumerate(models):
        # 先拿动作组清单（借一个临时会话）
        probe = OneShot(model, "idle", port, args.wait)
        port += 2
        if not probe.run():
            print(f"  !! {model} 打不开，跳过")
            continue
        # probe.run 只返回快照，不返回组清单 —— 用产物目录读
        mdir = os.path.join(l2d_dir, model, "motion")
        groups = ([f[:-len(".motion3.json")] for f in sorted(os.listdir(mdir))
                   if f.endswith(".motion3.json")] if os.path.isdir(mdir) else [])
        if args.limit:
            groups = groups[:args.limit]
        mres = result.setdefault(model, {})
        mres["idle"] = probe.run() or mres.get("_noop", {})
        print(f"\n{'='*88}\n模型 {mi+1}/{len(models)}: {model}  动作组 {len(groups)}\n{'='*88}")

        for gi, g in enumerate(groups):
            if g == "idle":
                continue
            s = OneShot(model, g, port, args.wait)
            port += 2
            snap = s.run()
            if not snap:
                failed += 1
                print(f"  [{gi+1}/{len(groups)}] {g:<18} 🔴 失败")
                continue
            mres[g] = snap
            total += 1
            if not snap.get("stable"):
                unstable += 1
            tag = "" if snap.get("stable") else "  ⚠️ UNSTABLE"
            print(f"  [{gi+1}/{len(groups)}] {g:<18} "
                  f"cg={snap.get('cg')} ct={snap.get('curTime')} "
                  f"static={snap.get('static')}%{tag}")

    with open(out, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False)
    print(f"\n{'='*88}")
    print(f"基线 v2 写入: {out}")
    print(f"  {total} 个动作组快照 / {unstable} 不稳定 / {failed} 失败")
    print(f"  大小 {os.path.getsize(out)/1024/1024:.2f} MB")
    return 0 if (unstable == 0 and failed == 0) else 1


if __name__ == "__main__":
    sys.exit(main())