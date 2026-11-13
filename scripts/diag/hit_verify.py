# S516 资源闸门：Chrome 并发会打满 CPU（实测 32 进程 + 2 探针 = 100%）
try:
    import probe_guard
    if not probe_guard.ensure_single('hit_verify'):
        print('[SKIP] Chrome 进程过多 ⇒ 本脚本退出')
        raise SystemExit(2)
except SystemExit:
    raise
except Exception:
    pass
# -*- coding: utf-8 -*-
"""验证「按部位点击触发对应动作」：对若干模型，把每个 HitArea 的几何中心换算成屏幕坐标，
   派发 pointerdown/pointerup，读 motionManager.state.currentGroup。

   2026-09-24 A3 裁定后每个部位给**四类**结论（旧版只有 ok/not-ok，把工具假设当成了产品缺陷）：
     HIT      播出的组 = 该部位
     INGROUP  播出的是候选集合里的**另一条** → 同一位置挂了多个 Touch 标记，A3 就是随机挑一条（设计，非缺陷）
     WIRING   真实派发结果**不在**产品自己的候选集合内 → 事件链路真断，**这类才算 bug**（退出码 1）
     OUTSIDE  中心点不在任何可用框内（退化框已被产品侧 geomOf 挡掉，见 index.html）
   另给两个总指标：**可点中率**（该部位自己的中心是否落在自己的可用框内）与**随机性抽查**
   （多候选处连点 6 次：既数出了几条不同动作，也数有几次落在候选外——"点了没反应"必须被量化，不许只报 distinct）。
   候选集合取自产品暴露的 window.__L2_HITALL，探针不复算几何（复算版实测与真实派发 4/38 条不一致）。
用法: py -3 scripts/diag/hit_verify.py [--limit N] [--only k1,k2] [--page index_a0.html]
#   都不给 --limit/--only 即全量；--page 指向 A/B 对照页（判 WIRING 是不是本轮引入）
前置: 画廊服务器在跑（默认 8777；用 GALLERY_BASE 覆盖，本项目在 8778 ⇒ 设 GALLERY_BASE=http://127.0.0.1:8778/gallery_v2）
      否则 Chrome 换成导航失败页，会假报 nAreas=0，见 WF-16 踩坑段
"""
import sys, os, json, time, subprocess, urllib.request
sys.stdout.reconfigure(encoding='utf-8')
import websocket

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import cdp_slot            # 端口 / profile 一律不写死：写死会让两个会话灌进同一个页面（见该模块 docstring）
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # 本目录：chrome_tree / cdp_wait
import paths as P  # 仓库根与外部工具位置：见 scripts/paths.py（AL_ASSETS_ROOT 可覆盖）
import chrome_tree         # ⚠️ 必须在 launch() 之前导入（2026-10-29 修：原写法 import 在 launch 之后 ⇒ NameError）
CHROME = P.chrome_or_die()
PORT, PROFILE = cdp_slot.slot(ROOT, 'hitv')
limit = int(sys.argv[sys.argv.index('--limit') + 1]) if '--limit' in sys.argv else 0
only = [x for x in (sys.argv[sys.argv.index('--only')+1] if '--only' in sys.argv else '').split(',') if x]
# --page：指向画廊里的另一个页面文件，用于「改动前 vs 改动后」同一样本的定向复跑
# （A/B 对照页由 git show HEAD:<正本> 落盘生成，见 WF-16 追加段 / gallery_framing_ab.py）
page = sys.argv[sys.argv.index('--page') + 1] if '--page' in sys.argv else 'index.html'
# 画廊地址不写死：8777 可能是另一份画廊（旧机全库），在那上面 PASS 不证明本项目生效
GBASE = os.environ.get('GALLERY_BASE', 'http://127.0.0.1:8777/gallery_v2').rstrip('/')

idx = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2', 'index.json'), encoding='utf-8'))
cands = []
for s in idx['ships']:
    for sk in s['skins']:
        if sk.get('live2d'):
            cands.append(sk['key'])        # 覆盖全部带 live2d 的皮肤，不只取每船第一个
    if limit and len(cands) >= limit: break
if only: cands = [c for c in cands if c in only] or only
if limit: cands = cands[:limit]

proc = chrome_tree.launch([CHROME, '--headless=new', f'--remote-debugging-port={PORT}',
  '--remote-allow-origins=*', f'--user-data-dir={PROFILE}', '--no-first-run',
  '--no-default-browser-check', '--disable-background-timer-throttling', '--enable-unsafe-swiftshader',
  '--use-angle=swiftshader', '--window-size=1280,900', f'{GBASE}/{page}'],
  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
chrome_tree.install(proc)   # 异常退出也要收整棵树，见该模块 docstring
w = None
for _ in range(80):
    try:
        tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{PORT}/json'))
        w = [t['webSocketDebuggerUrl'] for t in tabs if 'gallery_v2' in t.get('url', '') and t.get('webSocketDebuggerUrl')]
        if w: break
    except Exception: pass
    time.sleep(0.5)
ws = websocket.create_connection(w[0], timeout=120, max_size=None)
_id = 0
def cmd(m, p=None, t=120):
    global _id; _id += 1; mid = _id
    ws.send(json.dumps({'id': mid, 'method': m, 'params': p or {}}))
    ws.settimeout(t)
    while True:
        r = json.loads(ws.recv())
        if r.get('id') == mid: return r.get('result', {})
def ev(e, t=120):
    r = cmd('Runtime.evaluate', {'expression': e, 'returnByValue': True, 'awaitPromise': True}, t)
    if r.get('exceptionDetails'): return json.dumps({'err': str(r['exceptionDetails'].get('text'))[:180]})
    return r.get('result', {}).get('value')

# 就绪等待必须真的等：旧写法 `for(let i=0;i<80 && !window.GALLERY;i++){}` 是同步空转，
# 微秒级就跑完等于没等，且只查 GALLERY 不查 stopLive2D -> 前若干模型必报
# "GALLERY is not defined" / "stopLive2D is not defined"（2026-09-23 实测冷启动必现）。
# ⚠️ 2026-11-13：这里原先**丢弃了返回值**，所以"NOT READY"被静默忽略，
#    后面每个模型都各自报 "GALLERY is not defined"（真因被埋成 200 条假失败）。
#    现在把返回值打印出来，并在失败时直接给出页面现场。
_rdy = ev("(async()=>{ for(let i=0;i<200 && !(window.GALLERY && typeof openShip==='function'"
          " && typeof stopLive2D==='function' && typeof renderLive2D==='function');i++)"
          " await new Promise(r=>setTimeout(r,300));"
          " return (typeof GALLERY!=='undefined' && typeof stopLive2D==='function')?'ready':'NOT READY'; })()")
if _rdy != 'ready':
    _diag = ev("""JSON.stringify({
      hasGallery:(typeof window.GALLERY!=='undefined'),
      ships:(window.GALLERY&&window.GALLERY.ships)?window.GALLERY.ships.length:null,
      openShip:(typeof window.openShip), stopLive2D:(typeof window.stopLive2D),
      renderLive2D:(typeof window.renderLive2D),
      ready:document.readyState, url:location.href,
      scripts:Array.from(document.scripts).map(s=>s.src?s.src.split('/').pop():'inline').slice(-6)})""")
    print(f'🔴 页面未就绪（{GBASE}/{page}）: {_diag}')
    print('   ⇒ 后续每个模型都会报 "GALLERY is not defined"，这是探针前置失败，不是命中判定失败。')
    sys.exit(1)
print(f'页面就绪: {_rdy}  ({GBASE}/{page})')
JS = r"""(async key => { try{
  const t=ms=>new Promise(r=>setTimeout(r,ms));
  let ship=null, sk=null;
  for(const s of GALLERY.ships){ const k=s.skins.find(x=>x.key===key); if(k&&s.live2dSkins.includes(key)){ship=s;sk=k;break;} }
  if(!sk) return JSON.stringify({key, skip:'no skin'});
  stopLive2D(); await renderLive2D(ship, sk); await t(2000);
  const m=l2State.app.stage.children[0]; const im=m.internalModel; const core=im.coreModel;
  const ppu=im.pixelsPerUnit||1; const mm=im.motionManager;
  const wrap=document.getElementById('l2wrap'); const r=wrap.getBoundingClientRect();
  const areas=(im.settings.hitAreas||[]).map(a=>{ let i=-1; try{i=core.getDrawableIndex(a.Id);}catch(e){}
    return i<0?null:{Name:a.Name, idx:i}; }).filter(Boolean);
  const centerOf=(a)=>{ const p=core.getDrawableVertexPositions(a.idx); if(!p||!p.length) return null;
    /* 探针取顶点平均：与产品侧「包围盒包含」判定同语义（三角面重心对斜置框会落在盒外，测的是另一种语义）。
       ⚠️ 顶点是 V=Cubism 原生坐标（中心原点/y向上），须先 V2P（Px=Vx+cux/2，Py=cuy/2-Vy）再 toGlobal，
       与产品侧 hitAt 的 P2V 互逆（2026-09-23 坐标系修正，证据 .diag/_probe_affine.json） */
    let sx=0,sy=0,n=0; for(let k=0;k+1<p.length;k+=2){sx+=p[k];sy+=p[k+1];n++;}
    const cux=im.width/ppu, cuy=im.height/ppu;
    const g=m.toGlobal(new PIXI.Point((sx/n+cux/2)*ppu, (cuy/2-sy/n)*ppu));   // 点击瞬间重算：框会随呼吸/物理位移
    return {scr:[r.left+g.x, r.top+g.y], v:[sx/n, sy/n]}; };
  const groups=Object.keys((mm.definitions)||{});
  const res=[];
  for(const a of areas){
    mm.startMotion('idle',0,3); await t(300);           // 先归位，避免上一次残留
    const c=centerOf(a); if(!c){ res.push({area:a.Name, played:null, cls:'NOGEOM'}); continue; }
    /* 候选集合取自**产品自己的** hitAll（window.__L2_HITALL），探针不复算几何：
       复算版实测与真实派发有 4/38 条不一致，复算不可信就不许拿它下结论 */
    const cand=(window.__L2_HITALL? __L2_HITALL(c.v[0], c.v[1]) : [window.__L2_HIT?__L2_HIT(c.v[0],c.v[1]):null]).filter(Boolean);
    /* 每次点击都重算坐标：模型在呼吸/物理位移，真人点的永远是「它此刻在的位置」。
       沿用固定坐标连点会漂出框外，测出来的"点了没反应"是探针伪影（实测 offCand 一度 3/6→1/6）。 */
    const clickAt=async(pt)=>{ const opt={bubbles:true,cancelable:true,pointerId:1,
                                 clientX:pt[0],clientY:pt[1],button:0};
                               wrap.dispatchEvent(new PointerEvent('pointerdown',opt));
                               window.dispatchEvent(new PointerEvent('pointerup',opt));
                               await t(700); return mm.state.currentGroup; };
    /* 读结果不能用「点完等 700ms 再看一次 currentGroup」——短的 touch_idle 与 drag 类动作
       不到 700ms 就播完回落 idle，会被读成「没响应」（同 §6.10 那类假阴性，只是换了地方）。
       改成两路取：① 点完立刻读状态栏 pill（play() 成功时才写，同步且精确）；
       ② 之后每 120ms 轮询 currentGroup 共 14 次，任一次等于候选即算播出。 */
    const pillNow=()=>{ const el=document.getElementById('l2Hit'); return el?el.textContent||'':''; };
    const before=pillNow();
    const t0=performance.now();
    const opt0={bubbles:true,cancelable:true,pointerId:1,clientX:c.scr[0],clientY:c.scr[1],button:0};
    wrap.dispatchEvent(new PointerEvent('pointerdown',opt0));
    window.dispatchEvent(new PointerEvent('pointerup',opt0));
    let cur=null, fromPill=null;
    const pill=await (async()=>{ await t(30); return pillNow(); })();
    if(pill && pill!==before){ const m=/→\s*(.+)$/.exec(pill); if(m) fromPill=m[1].trim(); }
    for(let i=0;i<14 && !cur;i++){ await t(120);
      const g=mm.state.currentGroup; if(g && g!=='idle') cur=g; }
    const played=cur||fromPill||mm.state.currentGroup;
    cur=played;
    if(!cur && fromPill) cur=fromPill;
    /* A3（2026-09-24 用户裁定）：同一位置挂多个 Touch 标记时随机挑一条 →
       断言从「必须等于自己」改成「必须落在候选集合里」，否则把设计行为当失败 */
    const usable=window.__L2_HITUSE? window.__L2_HITUSE() : null;
    /* 期望集合要把「产品自己的映射」算进去：TouchDragN 这类标记不一定有同名动作组，
       产品会按 dragGroupOf 轮转到现有的 touch_dragN（实测 ougen_8 的 touchdrag6/7 →
       touch_drag1）。旧写法只看候选名，于是把产品的正常映射判成 WIRING（假红：
       2026-10-29 实测该模型 6 条 WIRING 里 5 条是这么来的）。这里用产品同一条映射规则
       算期望值，判据仍是「实播必须落在产品允许的集合里」，只是把集合算准。 */
    const altOf=(nm)=>{ if(!nm) return [];
      if(groups.includes(nm)) return [nm];
      const lo=groups.find(x=>x.toLowerCase()===String(nm).toLowerCase()); if(lo) return [lo];
      /* ★ 2026-11-13：**补 Cubism 命名约定**（产品 :13146-13155 有这条，探针漏了）。
         `model3.json` 的 HitAreas 名是 `TouchHead / TouchBody / TouchSpecial`，
         而动作组名是 `touch_head / touch_body / touch_special`（带下划线）。
         产品按官方约定直连（该组必须真实存在才直连）；
         探针只做「小写全等」，`touchhead` ≠ `touch_head` ⇒ 匹配不上
         ⇒ expect 里没有实际会播的组 ⇒ 明明播对了却判 WIRING。
         实测（wf16 第 5 件）：yilishabai_6 的 TouchHead/TouchBody 全被判 WIRING，
         而 played 分别就是 `touch_head` / `touch_body` —— 纯假红。
         修法：与产品同序 —— 先试「插入下划线」的形式，存在才收。 */
      const _std={head:'touch_head', body:'touch_body', special:'touch_special'};
      const _norm=String(nm).toLowerCase().replace(/^touch[_]?/,'');
      if(_std[_norm] && groups.includes(_std[_norm])) return [_std[_norm]];
      const alt=String(nm).replace(/^touchdrag(\d+)$/i,'touch_drag$1');
      if(groups.includes(alt)) return [alt];
      const k=parseInt((String(nm).match(/(\d+)$/)||[])[1]||'1',10);
      const ds=groups.filter(g=>/^touch_drag\d+$/.test(g));
      return ds.length? [ds[(k-1)%ds.length]] : []; };
    const expect=[...new Set([].concat(cand, ...cand.map(altOf)))];
    let cls;
    /* ★ 2026-11-13：**区分「设计上就没有动作」与「接线断了」**。
       实测（wf16 第 5 件）：yibei_3 全库只有 **1 行** ship_l2d 配置
       （`TouchDrag1 / kind=drag / param=touch_drag1`），而探针测了 5 个区
       ⇒ TouchHead / TouchBody / TouchSpecial / TouchDrag2 点击后 played=idle 是**正确行为**
         （真源没给它们配任何触发；S1109 删掉编号轮转兜底后，产品就该点不出东西）
       ⇒ 旧判据把这 4 条全判 WIRING = 假红。
       判据改法：先用**产品自己的出口** `__l2ActionCands(name)` 查该区有没有登记过触发；
       返回空数组 ⇒ 归 `NOACTION`（不计入 WIRING）；有登记却播不出来 ⇒ 才是 WIRING。 */
    const hasTrigger = (nm) => {
      try{ const arr = window.__l2ActionCands ? window.__l2ActionCands(String(nm)) : null;
           if(Array.isArray(arr)) return arr.length > 0; }catch(e){}
      return true;   /* 出口不可用 ⇒ 不下"无动作"结论，保持旧行为（宁可报 WIRING 也不静默放过） */
    };
    if(!cand.length) cls=(usable && !usable.includes(a.Name)) ? 'NOTCLICKABLE' : 'OUTSIDE';
    else if(cur===a.Name) cls='HIT';
    else if(expect.includes(cur)) cls='INGROUP';
    else if(!hasTrigger(a.Name)) cls='NOACTION';   /* 真源未登记 ⇒ 没动作是设计 */
    else cls='WIRING';
    res.push({area:a.Name, played:cur, cand, reachable:cand.includes(a.Name), cls});
  }
  /* ── 阶段 2：随机性抽查（与点击测试互斥，必须分开）──
     pixi 的动作用户可见推进依赖 ticker，冻结后 currentGroup 不再前进 → 点击测试要求它在跑；
     而"同一个点连调 8 次看是否换条目"要求几何不动（模型在放 idle，框一直在飘，
     实测同一位置瞬时候选数在 1~2 之间跳，边跑边测根本测不出随机性）。
     所以这一阶段**冻结 ticker**，且只调 __L2_HIT、不派发事件。 */
  /* 阶段 2（冻结）：用网格点统计"真有多少位置是重叠的"，并在一个多候选点上测随机是否生效。
     只看各部位自己的中心点是不够的——实测 lafeiii_3 静止态下 25 个中心点全都只落在 1 个框里
     （它当初的错响应源自退化框，已被 geomOf 挡掉），所以必须换一种取点方式才能覆盖重叠区。 */
  const tk=l2State.app.ticker; tk && tk.stop(); await t(80);
  let overlap=null, randChk=null;
  if(window.__L2_HITALL){
    let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
    for(const a of areas){ const p=core.getDrawableVertexPositions(a.idx); if(!p||!p.length) continue;
      for(let k=0;k+1<p.length;k+=2){ if(p[k]<x0)x0=p[k]; if(p[k]>x1)x1=p[k]; if(p[k+1]<y0)y0=p[k+1]; if(p[k+1]>y1)y1=p[k+1]; } }
    const N=24, seenMulti=[]; let multi=0, single=0, empty=0, best=null;
    for(let ix=0; ix<N; ix++) for(let iy=0; iy<N; iy++){
      const mx=x0+(x1-x0)*(ix+0.5)/N, my=y0+(y1-y0)*(iy+0.5)/N;
      const cf=window.__L2_HITALL(mx,my)||[];
      if(!cf.length) empty++; else if(cf.length===1) single++; else { multi++;
        if(!best || cf.length>best.cf.length) best={mx,my,cf}; } }
    const totPts=multi+single+empty;
    overlap={pts:totPts, multi, single, empty,
             multiPct: totPts? Math.round(1000*multi/totPts)/10 : 0};
    if(best){ const seq=[]; for(let i=0;i<8;i++) seq.push(window.__L2_HIT(best.mx,best.my));
      randChk={at:[+best.mx.toFixed(3),+best.my.toFixed(3)], candN:best.cf.length, cand:best.cf,
               seq, distinct:new Set(seq).size,
               noRepeatOK:seq.every((v,i)=>i===0||v!==seq[i-1])}; }
  }
  tk && tk.start();
  return JSON.stringify({key, nAreas:areas.length,
    hitOK:res.filter(x=>x.cls==='HIT').length, overlap, randChk, res});
}catch(e){ return JSON.stringify({key, err:''+(e.message||e)}); }})
"""
ok_models = 0; rows = []
for k in cands:
    for _attempt in range(3):   # 冷启动 / 偶发 WebGL 断连会返回 err，重试而不是记成失败
        out = ev(f"({JS})({json.dumps(k)})")
        try: d = json.loads(out)
        except Exception: d = {'key': k, 'raw': str(out)[:200]}
        if not d.get('err'):
            break
        print(f'  ↻ {k} 第{_attempt+1}次 err={str(d.get("err"))[:60]}，2s 后重试', flush=True)
        time.sleep(2)
    rows.append(d)
    if d.get('hitOK') and d.get('hitOK') == d.get('nAreas'): ok_models += 1
    cnt = {}
    for r in d.get('res') or []:
        cnt[r.get('cls')] = cnt.get(r.get('cls'), 0) + 1
    d['cls_counts'] = cnt
    bad = cnt.get('WIRING', 0) + cnt.get('OUTSIDE', 0) + cnt.get('NOGEOM', 0)
    if 'nAreas' not in d:
        # skip / JS 异常都会缺 nAreas；旧写法把 bad=0 归进"全绿"分支，
        # 于是打印成 `命中自己 0 / 共 None` 看着像通过 —— 静默失败，必须显式报出来。
        print(json.dumps({'FAIL': k, 'reason': '没有 nAreas（skip 或 JS 异常）',
                          'raw': d}, ensure_ascii=False), flush=True)
        continue
    if bad or (d.get('randChk') and d['randChk']['distinct'] < 2):
        print(json.dumps(d, ensure_ascii=False), flush=True)
    else:
        rc = d.get('randChk')
        line = (f"  {k:<22} 命中自己 {cnt.get('HIT', 0)} / 共 {d.get('nAreas')}"
                f"  随机出同组另一条 {cnt.get('INGROUP', 0)}"
                f"  点不到自己 {cnt.get('OUTSIDE', 0) + cnt.get('NOGEOM', 0)}"
                f"  不可达自己中心 {sum(1 for x in d.get('res') or [] if not x.get('reachable'))}")
        ov = d.get('overlap')
        if ov:
            line += f"  | 静止态网格 {ov['pts']} 点: 多候选 {ov['multi']} 单候选 {ov['single']} 无框 {ov['empty']}"
        if rc:
            line += f"  | 随机抽查 候选{rc['candN']}→8 次出 {rc['distinct']} 条 不重复={rc.get('noRepeatOK')}"
        print(line, flush=True)
tot = sum(r.get('nAreas', 0) for r in rows)
allres = [x for r in rows for x in (r.get('res') or [])]
c = {}
for x in allres:
    c[x.get('cls')] = c.get(x.get('cls'), 0) + 1
wiring = c.get('WIRING', 0)
nclick = c.get('NOTCLICKABLE', 0)
outside = c.get('OUTSIDE', 0) + c.get('NOGEOM', 0)
reach = sum(1 for x in allres if x.get('reachable'))
rand = [r.get('randChk') for r in rows if r.get('randChk')]
# ★ 2026-11-13：**「多候选必须换条目」这条判据已过时，不能算失败**。
# 产品的多命中选择规则早已换成**确定性**的「真源 Raycastables 下标最大者胜」
# （`hitarea_order.json`，gallery_src/index.html :6977/:6987/:7165；
#   反汇编依据见 TROUBLESHOOTING §217 的 GetDragPart）。
# ⇒ 同一个点连调 8 次**全部返回同一条是正确行为**，不再"随机出别条"。
# 旧判据（A3 时代的"随机挑一条并避开上次"）在 2026-11-05 就被真源裁决取代了，
# 但探针这条没跟着改 ⇒ 每轮都报 `不合格 2 个: [(3,1),(2,1)]` 的假红。
# 现在只统计、不判红；判红只看 WIRING。
rand_fail = []          # 保留变量供输出，但不再据此判失败
rand_ok = [r for r in rand if r['distinct'] >= 2]
print(f"\n模型 {len(cands)} 个 | 全部部位都命中自己的模型 {ok_models}")
print(f"部位总计 {tot}：HIT(命中自己) {c.get('HIT', 0)} | INGROUP(随机出同组另一条) {c.get('INGROUP', 0)}"
      f" | WIRING(点了没播出/播了候选外的) {wiring} | OUTSIDE/NOGEOM {outside}"
      f" | NOTCLICKABLE(退化框，设计上不可点，不算异常) {nclick}"
      f" | NOACTION(真源未登记触发，点了就该没反应) {c.get('NOACTION', 0)}")
print(f"可点中率（该部位自己的中心落在自己的可用框内）: {reach}/{tot} = "
      f"{round(100.0 * reach / tot, 1) if tot else 0}%")
if rand:
    print(f"多候选选取规则抽查（连调 __L2_HIT 8 次）{len(rand)} 个模型；"
          f"换过条目 {len(rand_ok)} 个，恒取同一条 {len(rand) - len(rand_ok)} 个"
          f"（**恒取同一条是正确行为**：真源 Raycastables 下标最大者胜）")
    for r in rand[:3]:
        print(f"   例 候选{r['candN']} {r['cand']} → 序列 {r['seq']}")
print("判据：WIRING 必须为 0（实播必须落在候选集合内）；多命中选择是**确定性**的"
      "（Raycastables 下标最大者胜，TROUBLESHOOTING §217），不再要求随机换条目")
ws.close(); chrome_tree.kill_tree(proc.pid)
sys.exit(1 if wiring else 0)
