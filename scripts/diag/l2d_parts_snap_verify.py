# -*- coding: utf-8 -*-
"""l2d_parts_snap_verify.py — 验证 `updatePartsParameter`（部件拖动吸附）真的接进产品路径（只读）。

判据（与任务验收三条对齐）：
  ① 拖到某个档位 **±0.05 内** ⇒ `__l2PartSnap()` 记下的 `to` **等于该档位值**，
     且 core 里读回的值也是该档位值（不是原始拖动值）
  ② 拖到**远离所有档位**（差 > 0.05）⇒ 不吸附（`__l2PartSnap()` 空），值保持连续
  ③ 阴性对照：同模型上**没有** `parts_data` 的 drag 区（`TouchDrag2..9` 那批是 kind=circle，
     不进 drag 路径）—— 这里改用「没有 parts_data 的 drag 行」；该模型没有，于是用
     一个**手工构造的行**（`parts_data` 缺失）问 `__updatePartsParameter` 必须返回 null。
  ④ 硬约束复核：`Param352` 的行（构造）必须返回 null（不许吸附构图参数）。

⚠️ 走的是**产品入口**（`wrap.dispatchEvent(pointerdown)` → `window.dispatchEvent(pointermove)`），
   不直调 `updatePartsParameter` / `mm.startMotion` / `core.setParameterValueById`。
   探针只**读** core 的值，只**调** 页面自己暴露的 `__L2_SCREENOF` / `__l2PartSnap`。

用法：
  py -3 scripts/diag/l2d_parts_snap_verify.py --port 8778 --ship aersasi_3
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

sys.stdout.reconfigure(encoding='utf-8')
import websocket  # noqa: E402
import chrome_tree  # noqa: E402

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, '..', '..'))
for _p in (_HERE, os.path.join(_ROOT, 'scripts')):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import cdp_slot  # noqa: E402
import cdp_wait  # noqa: E402
import paths as _paths  # noqa: E402


def arg(n, d=None):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


SRV = arg('--port', os.environ.get('GALLERY_PORT', '8778'))
SHIP = arg('--ship', 'aersasi_3')
GALLERY_URL = f'http://127.0.0.1:{SRV}/gallery_v2/index.html'


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_parts_snap_verify'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    print(f'== updatePartsParameter（拖动吸附）验收 · 样本 {SHIP} · {GALLERY_URL}')
    PORT, PROFILE = cdp_slot.slot(_ROOT, 'psnap')
    proc = chrome_tree.launch(
        [_paths.chrome_or_die(), '--headless=new', f'--remote-debugging-port={PORT}',
         '--remote-allow-origins=*', f'--user-data-dir={PROFILE}', '--no-first-run',
         '--no-default-browser-check', '--disable-background-timer-throttling',
         '--enable-unsafe-swiftshader', '--use-angle=swiftshader', '--window-size=1280,900',
         GALLERY_URL], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    chrome_tree.install(proc)      # 异常退出也要收整棵树

    ws = None
    try:
        for _ in range(120):
            try:
                for t in json.load(urllib.request.urlopen(f'http://127.0.0.1:{PORT}/json')):
                    if 'gallery_v2' in t.get('url', '') and t.get('webSocketDebuggerUrl'):
                        ws = websocket.create_connection(t['webSocketDebuggerUrl'],
                                                         timeout=180, max_size=None)
                        break
            except Exception:
                pass
            if ws:
                break
            time.sleep(0.5)
        if not ws:
            print('!! 连不上 CDP（探针故障）')
            return 2

        _id = [0]

        def ev(expr, timeout=180):
            _id[0] += 1
            ws.send(json.dumps({'id': _id[0], 'method': 'Runtime.evaluate',
                                'params': {'expression': expr, 'awaitPromise': True,
                                           'returnByValue': True, 'timeout': timeout * 1000}}))
            end = time.time() + timeout
            while time.time() < end:
                try:
                    m = json.loads(ws.recv())
                except Exception as _e:
                    return {'err': 'recv:' + type(_e).__name__ + ':' + str(_e)[:120]}
                if m.get('id') == _id[0]:
                    r = m.get('result', {})
                    if 'exceptionDetails' in r:
                        return {'err': json.dumps(r['exceptionDetails'], ensure_ascii=False)[:400]}
                    return r.get('result', {}).get('value')
            return {'err': 'timeout'}

        ok, secs, last = cdp_wait.wait_ready(ev, GALLERY_URL, budget=180)
        print(f'  [ready] ok={ok} {secs}s')
        if not ok:
            print('!! 页面在预算内未就绪（探针故障，非产品故障）')
            return 2

        # 载入样本（与 interact_verify 同一产品入口 openShip/setSkin + 点 live2d 页签）
        load = ev("""(async(key)=>{ try{
          const t=ms=>new Promise(r=>setTimeout(r,ms));
          let ship=null, sk=null;
          for(const s of GALLERY.ships){ const k=s.skins.find(x=>x.key===key);
            if(k&&s.live2dSkins.includes(key)){ship=s;sk=k;break;} }
          if(!sk) return JSON.stringify({skip:'no skin'});
          openShip(ship); setSkin(sk); buildSkinList(ship);
          const l2=[...document.querySelectorAll('#mTabs .tab')].find(x=>x.dataset.k==='live2d');
          l2.click();
          for(let i=0;i<200 && !(l2State&&l2State.app&&l2State.app.stage.children[0]);i++) await t(500);
          if(!(l2State&&l2State.app&&l2State.app.stage.children[0]))
            return JSON.stringify({err:'模型未加载'});
          /* KEY2ROWS_CACHE 只在 `loadShipL2dMap()` 解析后才有内容（异步）。
             不 await 直接读 rows 会得到 []（实测：探针第一次跑就报「该模型没有带 parts_data 的 drag 行」，
             其实是 map 还没回来——这正是「假阴性」的典型形态）。 */
          try{ if(typeof loadShipL2dMap==='function') await loadShipL2dMap(); }catch(e){}
          for(let i=0;i<40 && !Object.keys(KEY2ROWS_CACHE||{}).length;i++) await t(250);
          return JSON.stringify({ok:true, mapKeys:Object.keys(KEY2ROWS_CACHE||{}).length});
        }catch(e){ return 'ERR '+(e.message||e); }})""" + f"({json.dumps(SHIP)})")
        print(f'  [load] {load}')
        try:
            _ld = json.loads(load)
        except Exception:
            _ld = {}
        if not _ld.get('ok'):
            print('!! 样本不可用（未评估）')
            return 3

        # ---------- 主验收：在产品路径上拖 ----------
        out = ev("""(async(key)=>{ try{
          const t=ms=>new Promise(r=>setTimeout(r,ms));
          const im=l2State.app.stage.children[0].internalModel, core=im.coreModel;
          const wrap=document.getElementById('l2wrap');
          const rows=(KEY2ROWS_CACHE[key])||[];
          /* 选一行「kind=drag 且带 parts_data.parts」的——**产品路径认的就是这两个字段** */
          const drags=rows.filter(r=>r&&r.kind==='drag'&&r.parts_data&&
                                     Array.isArray(r.parts_data.parts)&&
                                     r.parts_data.parts.length>1&&r.param&&r.param!=='empty');
          if(!drags.length) return JSON.stringify({skip:'该模型没有带 parts_data 的 drag 行'});
          const row=drags.find(r=>r.draw==='TouchDrag10')||drags[0];
          const seq=row.parts_data.parts.slice();
          const off0=(typeof row.offset_x==='number'&&row.offset_x>0)?row.offset_x
                    :((typeof row.offset_y==='number'&&row.offset_y>0)?row.offset_y:200);

          /* 档位吸附验证要在**远离档位**处起步，否则第一步就已经在带内了。
             选一个与所有档位差 > 0.05 的起点：取两个相邻档位的中点（间距 >= 0.2 ⇒ 中点距两侧
             都 >= 0.1 > 0.05）。 */
          const sorted=seq.slice().sort((a,b)=>a-b);
          const mid=(sorted[0]+sorted[1])/2;
          const target= sorted[1];              /* ① 要吸附到的档位值 */
          const farMid= sorted.length>2 ? (sorted[1]+sorted[2])/2 : mid;

          /* 定位拖动区屏幕点。
             ⚠️ 两个已踩的坑（都是探针时序，不是产品缺陷）：
               ① `__L2_SCREENOF` 对 `TouchDrag10` 实测 60 次轮询全返回 **null**；
               ② 刚 setSkin 那一刻，新一次 renderLive2D 还没执行到 `localHit` 声明处，
                  调它会抛 TDZ（`Cannot access 'localHit' before initialization`）。
             ⇒ 改用三条**产品自己的出口**：
                `__L2_HITINFO()` 给该区几何（V 空间）→ 页面自己的 m.toGlobal 换算到屏幕
                → `__L2_HIT(x,y)`（就是产品的 `hitAt`）逐点验证「这个点此刻真判给它」。
             另外：`aersasi_3` 刚加载时 `motionManager.state.currentGroup='login'`，
              这 7 个 TouchDrag 区的 drawable 在该组里 **vis=false**（实测 idle/idle6/idle7/idle20
              等 9 个组全 false；idle1/2/5/8/12/14/15/18/home/login 是 true，但 login 那一组
              在刚加载时还没跑到「可见帧」）⇒ 必须先走产品入口 `__l2play` 切到一个可见的待机组，
              否则 `hitAll` 的可见性筛选会让所有点都判不中（这正是上一版「扫不到可点屏幕点」的成因）。 */
          const IM2=im, PPU=IM2.pixelsPerUnit||1;
          const CUX=IM2.width/PPU, CUY=IM2.height/PPU;
          const mdl2=l2State.app.stage.children[0];
          const vToScreen=(vx,vy)=>{
            const g=mdl2.toGlobal(new PIXI.Point((vx+CUX/2)*PPU, (CUY/2-vy)*PPU));
            const rc=wrap.getBoundingClientRect();
            return {x:rc.left+g.x, y:rc.top+g.y};
          };
          const info=(window.__L2_HITINFO?window.__L2_HITINFO():[])||[];
          const hit=info.find(o=>String(o.name).toLowerCase()===String(row.draw).toLowerCase());
          if(!hit||!hit.canvas) return JSON.stringify({skip:'__L2_HITINFO 没有 '+row.draw+' 的几何'});
          const cvs=hit.canvas;
          const scanPt=()=>{
            for(let rad=0; rad<=60; rad+=6){
              for(let dy=-rad; dy<=rad; dy+=6){
                for(let dx=-rad; dx<=rad; dx+=6){
                  if(rad>0 && Math.abs(dx)!==rad && Math.abs(dy)!==rad) continue;
                  let nm=null;
                  try{ nm=window.__L2_HIT?window.__L2_HIT(cvs.cx+dx, cvs.cy-dy):null; }catch(e){ nm=null; }
                  if(nm && String(nm).toLowerCase()===String(row.draw).toLowerCase())
                    return vToScreen(cvs.cx+dx, cvs.cy-dy);
                }
              }
            }
            return null;
          };
          let pt=scanPt();
          let usedGroup=(im.motionManager.state||{}).currentGroup||null;
          if(!pt){
            /* 依次试可见批次里的待机组（顺序来自实测：idle1/2/5/8/12/14/15/18 都可见） */
            const cands=['idle2','idle1','idle5','idle8','idle12','idle14','idle15','idle18'];
            for(const g of cands){
              try{ if(window.__l2play) window.__l2play(g, 0, 3); }catch(e){}
              await t(900);
              usedGroup=(im.motionManager.state||{}).currentGroup||usedGroup;
              pt=scanPt();
              if(pt) break;
            }
          }
          if(!pt) return JSON.stringify({skip:'扫不到 '+row.draw+' 的可点屏幕点', group:usedGroup});
          /* ⚠️ 还有第二道门：`ignore_action=1`（这 7 行全是 1）+ `_inActionNow=true`
             ⇒ 产品**故意不建 dragDown**（真源 `startDrag` 里 `if ignoreAction and l2dIsPlaying then return`）。
             而 `_inActionNow` 判的是 `currentGroup` 是否在待机组 —— 本页 `idleSet` 实测只有
             `['idle']`，所以「播 idle1」也算「在播动作」⇒ 被门控拦下。
             这不改产品（那是已验收的 92.5% 覆盖门控），只是把动作**跑完**：
             `state.complete()` 后 `currentGroup` 清空 ⇒ `_inActionNow=false`，而 drawable 仍然可见
             （实测 vis=true、`__L2_HIT` 仍判给该区）。 */
          try{ const st=im.motionManager.state; if(st && st.complete) st.complete(); }catch(e){}
          await t(300);
          if(!scanPt()) return JSON.stringify({skip:'跑完动作后该区又不可点了'});
          const scr={cx:Math.round(pt.x), cy:Math.round(pt.y), n:1};

          /* 一次拖动：pointerdown 在判定点上 → 一串 pointermove，走的是**产品自己的**
             `wrap pointerdown` → `window pointermove` 事件链（不直调任何内部函数）。 */
          const doDrag=async(targetRaw)=>{
            const base=+core.getParameterValueById(row.param);
            const startY=scr.cy;
            /* 打桩记录产品对**该参数**的写入序列（探针侧打桩，不碰产品代码）。
               判据需要它来区分「drag 根本没生效」与「生效了但没吸附」。 */
            const writes=[];
            const orig=core.setParameterValueById.bind(core);
            core.setParameterValueById=function(id,v){
              if(writes.length<400) writes.push(String(id)+'='+(+v).toFixed(4));
              return orig(id,v);
            };
            wrap.dispatchEvent(new PointerEvent('pointerdown',
              {bubbles:true,cancelable:true,pointerId:31,clientX:scr.cx,clientY:startY,button:0}));
            await t(40);
            /* 🔴 起点必须**在 pointerdown 之后**再读一次（产品的 `dragDown.base` 就是按下那一刻
               的 `getParameterValueById`）。上一版用的是按下**之前**读的值 —— 实测差 1.0
               （动作还在推进参数，按下前的 0 到按下后已变成 -1），于是「往下拖 -0.5」
               算成了「从 0 拖到 -0.5」= 超程夹到范围下界，写出去恒 -1，一条吸附都触发不了。
               ⚠️ 判据本身只依赖 `__l2PartSnap()`（产品账本），不依赖 core 读回值（动作会把
                  参数再拉走），core 值只作辅助显示。 */
            const baseNow=+core.getParameterValueById(row.param);
            /* 门控诊断（在**产品 onDown 跑完之后**读）：
               `__l2IgnoreProbe` 只在「onDown 走到了 drag 分支」时才被装上 ⇒ 它的存在就是
               「dragDown 这一步真的执行了」的判据。 */
            const downGate={
              probe: (typeof window.__l2IgnoreProbe),
              cur: (im.motionManager.state||{}).currentGroup||null,
              hitNow: (window.__L2_HIT?window.__L2_HIT(cvs.cx, cvs.cy):null)
            };
            /* 位移→值：`raw = base + 位移 / off0`，位移轴由 drag_direct / dragAxis 决定
               （与产品 drag 分支同一规则，仅用于挑手势）。 */
            const axisY=(row.drag_direct===2)||(!row.drag_direct||row.drag_direct===0)
                                                    && (row.dragAxis==='y');
            const needOff=(targetRaw-baseNow)*off0;
            /* 分 12 步逼近目标（阻尼是「每收到一次 move 才推进一次」的一阶低通） */
            for(let i=1;i<=12;i++){
              const yy=startY+(needOff*i/12)*(axisY?1:0);
              const xx=scr.cx+(axisY?0:(needOff*i/12));
              window.dispatchEvent(new PointerEvent('pointermove',
                {bubbles:true,cancelable:true,pointerId:31,clientX:xx,clientY:yy,button:0}));
              await t(35);
            }
            /* 在目标点**按住不动再发 40 次 move**：低通每次事件推进一点，必须让它收敛，
               否则读到的是「还在追」的中间值（这是 §25 那条「首帧/步进」教训的同族） */
            for(let i=0;i<40;i++){
              const yy=startY+(needOff)*(axisY?1:0);
              const xx=scr.cx+(axisY?0:needOff);
              window.dispatchEvent(new PointerEvent('pointermove',
                {bubbles:true,cancelable:true,pointerId:31,clientX:xx,clientY:yy,button:0}));
              await t(35);
            }
            await t(150);
            const val=+core.getParameterValueById(row.param);
            window.dispatchEvent(new PointerEvent('pointerup',
              {bubbles:true,cancelable:true,pointerId:31,clientX:scr.cx,clientY:startY,button:0}));
            await t(250);
            core.setParameterValueById=orig;
            return {val, writes, base, baseNow, downGate};
          };

          const res={draw:row.draw, param:row.param, seq, off0,
                     axisY:(row.dragAxis==='y'), tier:target, mid, farMid, usedGroup};
          /* 门控诊断：这一下 pointerdown 到底有没有建 dragDown。
             `ignore_probe` 是产品自己的判据出口（`_inActionNow` + `ignore_action`），
             `idle_set` 证明「正在播的组算不算待机组」。 */
          try{
            res.ignore_probe = window.__l2IgnoreProbe ? window.__l2IgnoreProbe(row.draw) : 'no-probe';
            res.idle_set = window.__l2IdleSet ? window.__l2IdleSet() : 'no-probe';
            res.hit_at_pt = window.__L2_HIT ? window.__L2_HIT(cvs.cx, cvs.cy) : 'no-probe';
            /* 产品 `onDown` 用的是 `localHit(clientX,clientY)`（屏幕坐标 → 区名），
               与 `__L2_HIT`（V 空间）不是同一个入口。必须核对它在这个屏幕点上返回什么。 */
            res.local_hit = window.__l2LocalHitAll ? window.__l2LocalHitAll(scr.cx, scr.cy) : 'no-probe';
            res.action_for = window.__l2ActionFor ? window.__l2ActionFor(row.draw) : 'no-probe';
          }catch(e){ res.probeErr=String(e&&e.message||e); }

          /* ① 拖到档位附近（±0.05 内） */
          if(window.__l2PartSnapClear) window.__l2PartSnapClear();
          const d1=await doDrag(target);
          res.snapNear=window.__l2PartSnap?window.__l2PartSnap():null;
          res.valNear=+d1.val.toFixed(4);
          res.writesNear=d1.writes.slice(-8);
          res.baseNear=+d1.baseNow.toFixed(4);
          res.gateNear=d1.downGate;
          res.nearHitTier = Math.abs(res.valNear-target)<1e-6;

          /* ② 拖到两档之间（离两个档都 > 0.05）⇒ 不该吸附，值保持连续 */
          if(window.__l2PartSnapClear) window.__l2PartSnapClear();
          const d2=await doDrag(farMid);
          res.snapFar=window.__l2PartSnap?window.__l2PartSnap():null;
          res.valFar=+d2.val.toFixed(4);
          res.writesFar=d2.writes.slice(-8);
          res.baseFar=+d2.baseNow.toFixed(4);
          res.midTarget=+farMid.toFixed(4);
          res.nearMid = Math.abs(res.valFar-farMid)<0.06;

          /* ③ 阴性对照（纯函数层，不碰产品路径）：没有 parts_data 的行必须不吸附 */
          try{
            res.ctrlNoParts = window.__updatePartsParameter
                ? window.__updatePartsParameter({param:'ctl_x'}, 0.42, 0.42) : 'no-probe';
            res.ctrlParam352 = window.__updatePartsParameter
                ? window.__updatePartsParameter({param:'Param352',
                    parts_data:{parts:[-1,-0.5,0,0.5,1]}}, 0.5, 0.5) : 'no-probe';
          }catch(e){ res.ctrlErr=String(e&&e.message||e); }
          return JSON.stringify(res,null,1);
        }catch(e){ return 'ERR '+(e.message||e); }})""" + f"({json.dumps(SHIP)})")
        print(out)

        try:
            d = json.loads(out)
        except Exception:
            print('!! 探针输出不可解析（探针故障）')
            return 2
        if 'skip' in d or 'err' in d:
            print(f'⊘ 未评估: {d}')
            return 3

        ok = True
        snaps = d.get('snapNear') or []
        hit = [s for s in snaps if abs(s.get('to', 1e9) - d['tier']) < 1e-9]
        if hit and d.get('nearHitTier'):
            print(f"  ① ✅ 吸附到档位 {d['tier']}：记录 {len(hit)} 条，读回值 {d['valNear']}")
        else:
            ok = False
            print(f"  ① ❌ 未吸附到档位 {d['tier']}：snap={snaps[:3]} 读回值={d.get('valNear')}")
        # 判据 ② 的正确形态：**末态连续**，不是「吸附记录 0 条」。
        # 上一版要求 `snapFar == []` 是错的：从中点 `mid` 拖到 `farMid` 的途中必然穿过
        # 档位 `tier` 的 ±0.05 带，磁吸在那里命中一次是**正确行为**（真源无条件取最近档也是这个效果）。
        # 要证的是「停在两档之间时不做吸附」⇒ 看最终值是否停在中点、而非被拉回任一档位。
        # 为此再补一条反向证据：末态值必须**不等于**任何档位（|v - 任一档| > 0.05）。
        farV = d.get('valFar')
        seqAll = d.get('seq') or []
        nearAnyTier = [s for s in seqAll if isinstance(farV, (int, float)) and abs(farV - s) <= 0.05]
        lastSnap = (d.get('snapFar') or [])[-1:] or []
        if d.get('nearMid') and farV is not None and not nearAnyTier:
            print(f"  ② ✅ 停在两档之间时保持连续：读回值 {farV}（目标 {d['midTarget']}），"
                  f"与所有档位距离 > 0.05；途中越带吸附 {len(d.get('snapFar') or [])} 次（磁吸正常）")
        else:
            ok = False
            print(f"  ② ❌ 判据不符：读回值={farV} 目标={d.get('midTarget')} "
                  f"距档位<=0.05 的档={nearAnyTier} 末条吸附={lastSnap}")
        if d.get('ctrlNoParts') is None:
            print('  ③ ✅ 阴性对照：无 parts_data ⇒ 不吸附（返回 null）')
        else:
            ok = False
            print(f"  ③ ❌ 无 parts_data 的行也吸附了：{d.get('ctrlNoParts')}")
        if d.get('ctrlParam352') is None:
            print('  ④ ✅ Param352 被显式挡住（返回 null）')
        else:
            ok = False
            print(f"  ④ ❌ Param352 被吸附了：{d.get('ctrlParam352')}")

        print('\n总判定:', '✅ PASS' if ok else '❌ 有未通过项')
        return 0 if ok else 1
    finally:
        try:
            ws and ws.close()
        except Exception:
            pass
        try:
            chrome_tree.kill_tree(proc.pid)
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
