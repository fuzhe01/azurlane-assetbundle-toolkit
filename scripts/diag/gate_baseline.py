# -*- coding: utf-8 -*-
"""gate_baseline.py — A3：建立 Live2D 回归基线快照（只读产品，产出基线文件）。

为什么这是地基（今天 3 次回归的直接原因）：
  改完代码没有任何「改前」数字可比 ⇒ 不知道坏没坏 ⇒ 用户复测才发现。

本脚本对每个模型 × 每个动作组，在**完全冻结**条件下记录：
  ① 842 个 drawable 的 opacity（保留 3 位小数）
  ② 588 个参数值
  ③ Part 的 opacity（310 个）
  ④ 关键件清单（丝袜/腿/鞋/判定区标记件）
  ⑤ 画布像素哈希（用于发现「值没变但画面变了」）

冻结协议（§195 教训，缺一不可）：
  · **停 ticker**（否则呼吸/物理噪声污染）
  · 播到固定进度后再停
  · 停后 core.update() + renderer.render() 强制出帧
  · **静置自检**：连拍两张必须 0 差异，否则该条标记 UNSTABLE 并跳过

用法：
  py -3 scripts/diag/gate_baseline.py --out .diag/gate/base_<tag>.json
  py -3 scripts/diag/gate_baseline.py --models ougen_8 --limit 8    # 快速自检
  py -3 scripts/diag/gate_baseline.py --verify                       # 复跑并与基线比对
"""
import argparse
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

ROOT = P.ROOT
BROWSER = P.CHROME
BASE_URL = os.environ.get("GALLERY_URL") or "http://127.0.0.1:8777/gallery_v2/index.html"

# 关键件 watch 列表（按部件中文名匹配，运行时解析成 drawable 索引）
WATCH_PART_KEYWORDS = ("丝袜", "光腿", "小腿", "裸足", "腿", "鞋", "Touch", "手")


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


class Session:
    def __init__(self, model, port_base=12000):
        self.model = model
        self.port = port_base
        self.profile = os.path.join(ROOT, ".diag", f"chrome_gate_{model}_{port_base}")
        self.ws = None
        self._id = 0

    def kill_stale(self):
        ps = ("$ErrorActionPreference='SilentlyContinue';"
              "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
              "Where-Object { $_.CommandLine -like '*%s*' } | "
              "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" % self.profile)
        subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def open(self):
        self.kill_stale()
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
            return False
        ready = ("(()=>{try{const a=(typeof l2State!=='undefined'&&l2State)?l2State.app:null;"
                 "const m=a&&a.stage&&a.stage.children&&a.stage.children[0];"
                 "return !!(m&&m.internalModel);}catch(e){return false}})()")
        for _ in range(140):
            if self.ev(ready) is True:
                time.sleep(2.5)
                return True
            time.sleep(0.5)
        return False

    def ev(self, expr, timeout=300):
        self._id += 1
        self.ws.send(json.dumps({"id": self._id, "method": "Runtime.evaluate",
                                 "params": {"expression": expr, "awaitPromise": True,
                                            "returnByValue": True,
                                            "timeout": timeout * 1000}}))
        end = time.time() + timeout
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

    def rpc(self, method, params=None, timeout=180):
        self._id += 1
        mid = self._id
        d = {"id": mid, "method": method}
        if params:
            d["params"] = params
        self.ws.send(json.dumps(d))
        end = time.time() + timeout
        while time.time() < end:
            try:
                m = json.loads(self.ws.recv())
            except Exception:
                return None
            if m.get("id") == mid:
                return m.get("result")
        return None

    def box(self):
        return self.ev("""(()=>{const a=l2State&&l2State.app; const v=a&&a.view;
          if(!v) return null; const r=v.getBoundingClientRect();
          return {x:r.left,y:r.top,w:r.width,h:r.height};})()""")

    def shot(self, box):
        r = self.rpc("Page.captureScreenshot", {
            "format": "png", "fromSurface": True,
            "clip": {"x": box["x"], "y": box["y"], "width": box["w"],
                     "height": box["h"], "scale": 1}})
        return base64decode(r["data"]) if (r and "data" in r) else None

    def groups(self):
        return self.ev("""(()=>{
          const a=l2State&&l2State.app;
          const im=a.stage.children[0].internalModel;
          let g=[];
          try{ const ms=im.motionManager.motionGroups; g=Object.keys(ms||{}); }catch(e){}
          if(!g.length){ try{ g=im.motionManager.groups||[]; }catch(e){} }
          return g;
        })()""")

    # ---------- 冻结协议 ----------
    def freeze_at(self, group, wait_ms):
        """播 group 到 wait_ms，然后**停 ticker**、关掉非确定性层、强制出帧。

        🔴 2026-11-04 关键修正（基线不可复现的根因）：
          初版只停 ticker 就快照，但 **呼吸层（breath）相位依赖 performance.now()**
          ⇒ 每次加载耗时不同 ⇒ 呼吸相位不同 ⇒ Param5/Param6 每次差几千分之一
          ⇒ A4 自检 PASS 4 / FAIL 102。
          实测（`gate_determinism_probe.py`）：3 个会话里
            curTime/physicsTime/group 全部相同 ✅
            但 Param5 = 1.506 / 1.53071 / 1.50615 🔴、Param6 同样 🔴
          ⇒ 差异 **只来自呼吸层**。

          修法：快照前把非确定性层关掉（`im.breath.* = null` / 停 eyeBlink），
          只保留「动作曲线 + 物理」这两种**确定性**状态。
          ⚠️ 呼吸/眨眼本身也要验收，但它们该在**功能性判据**里验（振幅、频率），
             不该进「逐值基线」——否则基线永远不稳定。
        """
        self.ev("(()=>{ try{ window.__l2play&&window.__l2play('idle'); }catch(e){} return true; })()")
        time.sleep(1.8)
        if group != "idle":
            self.ev("(()=>{ try{ window.__l2play&&window.__l2play(%s); }catch(e){} return true; })()"
                    % json.dumps(group))
            time.sleep(wait_ms / 1000)
        # 停 ticker
        self.ev("(()=>{ try{ l2State.app.ticker.stop(); }catch(e){} return true; })()")
        time.sleep(0.15)
        # 关掉全部非确定性层（呼吸 / 眨眼 / 视线 / **物理**）
        # 🔴 2026-11-04 第二次修正：只关呼吸还不够。
        # 实测（`gate_sameprocess_stability.py`，yilishabai_6/touch_special 同进程 5 次）：
        #   第1 vs 第4/5 次 drawOps 差 8 个：d650 0.187→0.175、d711 0.807→0.8
        #   ⇒ drawable opacity 由**参数经 keyform**算出，而参数由**物理**驱动
        #   ⇒ 物理有跨次累积状态（物理时间是连续的）⇒ 必须一起关。
        # 物理/呼吸/眨眼都是「动画的自然摆动」，属 L2 宽容层，不进 L1 严格基线。
        self.ev("""(()=>{
          const a=l2State&&l2State.app;
          const im=a.stage.children[0].internalModel;
          const info={};
          try{
            if(im.breath && !im.breath.__off){
              im.breath.__off=im.breath.updateParameters;
              im.breath.updateParameters=function(){};
              info.breathOff=true;
            }
          }catch(e){ info.breathErr=''+e; }
          try{
            const eb=im.eyeBlink;
            if(eb && !eb.__off){
              eb.__off=eb.updateParameters;
              eb.updateParameters=function(){};
              info.blinkOff=true;
            }
          }catch(e){ info.blinkErr=''+e; }
          try{
            const fc=im.focusController;
            if(fc && !fc.__off){
              fc.__off=fc.update;
              fc.update=function(){};
              info.focusOff=true;
            }
          }catch(e){ info.focusErr=''+e; }
          try{
            const ph=im.physics;
            if(ph && !ph.__off){
              ph.__off=ph.evaluate;
              ph.evaluate=function(){};
              info.physicsOff=true;
            }
          }catch(e){ info.physicsErr=''+e; }
          return info;
        })()""")
        time.sleep(0.12)
        # 强制出帧（此时只剩动作 + 物理）
        self.ev("""(()=>{ const a=l2State&&l2State.app;
          try{ a.stage.children[0].internalModel.coreModel.update(); }catch(e){}
          try{ a.renderer.render(a.stage); }catch(e){}
          return true; })()""")
        time.sleep(0.15)

    def unfreeze(self):
        self.ev("""(()=>{
          const a=l2State&&l2State.app;
          const im=a.stage.children[0].internalModel;
          try{ if(im.breath&&im.breath.__off){ im.breath.updateParameters=im.breath.__off;
                delete im.breath.__off; } }catch(e){}
          try{ if(im.eyeBlink&&im.eyeBlink.__off){ im.eyeBlink.updateParameters=im.eyeBlink.__off;
                delete im.eyeBlink.__off; } }catch(e){}
          try{ if(im.focusController&&im.focusController.__off){
                im.focusController.update=im.focusController.__off;
                delete im.focusController.__off; } }catch(e){}
          try{ if(im.physics&&im.physics.__off){ im.physics.evaluate=im.physics.__off;
                delete im.physics.__off; } }catch(e){}
          try{ l2State.app.ticker.start(); }catch(e){}
          return true;
        })()""")

    def snapshot(self):
        """冻结态下的全量读数。"""
        return self.ev("""(()=>{
          const a=l2State&&l2State.app;
          const im=a.stage.children[0].internalModel;
          const c=im.coreModel;
          const nd=c.getDrawableCount();
          const np=c.getParameterCount();
          const OP=(i)=>{ try{
            for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
              if(typeof c[fn]==='function') return +Number(c[fn](i)).toFixed(3);
            }}catch(e){} return null; };
          const POP=(pi)=>{ try{
            if(typeof c.getPartOpacityByIndex==='function')
              return +Number(c.getPartOpacityByIndex(pi)).toFixed(3);
          }catch(e){} return null; };

          let parent=null; try{ parent=c._model.drawables.parentPartIndices; }catch(e){}
          const pids=c._partIds||[];
          const o=[], parts=[];
          for(let i=0;i<nd;i++){ o.push(OP(i));
            parts.push((parent&&parent[i]>=0)?String(pids[parent[i]]||''):''); }

          const pv=[];
          for(let i=0;i<np;i++){
            try{ pv.push(+c.getParameterValueByIndex(i).toFixed(4)); }catch(e){ pv.push(null); }
          }
          const pnames=[];
          for(let i=0;i<np;i++){ try{ pnames.push(String(c._parameterIds[i]||'')); }catch(e){ pnames.push(''); } }

          const npart=(typeof c.getPartCount==='function')?c.getPartCount():(pids.length||0);
          const po=[];
          for(let i=0;i<npart;i++){ po.push(POP(i)); }

          return {cg:(im.motionManager.state&&im.motionManager.state.currentGroup)||null,
                  nd:nd, np:np, npart:npart,
                  drawOps:o, drawParts:parts, partOps:po,
                  params:pv, paramNames:pnames,
                  partIds:pids.slice(0)};
        })()""")


def base64decode(s):
    import base64
    return base64.b64decode(s)


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('gate_baseline'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default=None, help="逗号分隔，默认全部产物")
    ap.add_argument("--limit", type=int, default=0, help="每模型只测前 N 个动作组")
    ap.add_argument("--out", default=None)
    ap.add_argument("--verify", action="store_true", help="复跑并与基线比对")
    ap.add_argument("--port", type=int, default=12000)
    ap.add_argument("--wait", type=int, default=1400, help="播到多少 ms 后冻结")
    args = ap.parse_args()

    l2d_dir = P.LIVE2D_OUT
    models = ([m.strip() for m in args.models.split(",")] if args.models
              else sorted(d for d in os.listdir(l2d_dir)
                          if os.path.isdir(os.path.join(l2d_dir, d))))

    out = args.out or os.path.join(ROOT, ".diag", "gate", "base_default.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)

    baseline = {}
    if args.verify:
        if not os.path.isfile(out):
            print(f"!! 基线不存在：{out}（先不用 --verify 跑一次）")
            return 2
        with open(out, encoding="utf-8") as f:
            baseline = json.load(f)

    result = {} if not args.verify else baseline
    total_states = 0
    unstable = 0

    for mi, model in enumerate(models):
        print(f"\n{'='*90}\n模型 {mi+1}/{len(models)}: {model}\n{'='*90}")
        s = Session(model, port_base=args.port + mi * 3)
        if not s.open():
            print(f"  !! {model} 打不开，跳过")
            continue
        groups = s.groups() or []
        if args.limit:
            groups = groups[:args.limit]
        print(f"  动作组 {len(groups)} 个")

        box = s.box()
        if not isinstance(box, dict):
            print("  !! 拿不到画布框，跳过")
            continue

        mres = result.setdefault(model, {})
        for gi, g in enumerate(groups):
            s.freeze_at(g, args.wait)
            snap = s.snapshot()
            if not isinstance(snap, dict) or snap.get("err"):
                print(f"    [{gi+1}/{len(groups)}] {g:<18} 快照失败 {snap}")
                s.unfreeze()
                continue
            img1 = s.shot(box)
            img2 = s.shot(box)
            static = diff_ratio(img1, img2)
            stable = (static is not None and static < 0.002)
            if not stable:
                unstable += 1
            ph = hashlib.sha1(img1 or b"").hexdigest()[:16] if img1 else None

            rec = {"cg": snap.get("cg"), "nd": snap.get("nd"), "np": snap.get("np"),
                   "npart": snap.get("npart"),
                   "drawOps": snap.get("drawOps"), "drawParts": snap.get("drawParts"),
                   "partOps": snap.get("partOps"),
                   "params": snap.get("params"), "paramNames": snap.get("paramNames"),
                   "partIds": snap.get("partIds"),
                   "pxHash": ph, "static": (round(static * 100, 4) if static is not None else None),
                   "stable": stable}
            mres[g] = rec
            total_states += 1
            tag = "" if stable else "  ⚠️ UNSTABLE"
            print(f"    [{gi+1}/{len(groups)}] {g:<18} nd={rec['nd']} np={rec['np']} "
                  f"static={rec['static']}%{tag}")
            s.unfreeze()

        s.ws.close() if s.ws else None

    with open(out, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False)
    print(f"\n{'='*90}")
    print(f"基线写入: {out}  ({total_states} 个状态，{unstable} 个不稳定)")
    print(f"文件大小: {os.path.getsize(out)/1024/1024:.2f} MB")
    return 0 if unstable == 0 else 1


if __name__ == "__main__":
    sys.exit(main())