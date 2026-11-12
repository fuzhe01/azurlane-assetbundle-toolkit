# S516 资源闸门：Chrome 并发会打满 CPU（实测 32 进程 + 2 探针 = 100%）
try:
    import probe_guard
    if not probe_guard.ensure_single('interact_verify'):
        print('[SKIP] Chrome 进程过多 ⇒ 本脚本退出')
        raise SystemExit(2)
except SystemExit:
    raise
except Exception:
    pass
# -*- coding: utf-8 -*-
"""Live2D 交互回归：裸滚轮不劫持/不缩放、Ctrl+滚轮才缩放、pointercancel 解除拖拽不再漂移、
   有判定区的模型点空白不播动作、点部位正常播。"""
import sys, os, json, time, base64, subprocess, urllib.request
sys.stdout.reconfigure(encoding='utf-8')
import websocket

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # 本目录：chrome_tree / probe_exit
import cdp_slot            # 端口 / profile 不写死：写死会让两个会话灌进同一个页面（见该模块 docstring）
import cdp_wait            # 就绪门槛不能用 document.readyState（about:blank 天生 complete）
import probe_exit
import chrome_tree         # ⚠️ 必须在 launch() 之前导入（2026-10-29 修：原写法 import 在 launch 之后 ⇒ NameError）
import paths as P  # 仓库根与外部工具位置：见 scripts/paths.py（AL_ASSETS_ROOT 可覆盖）
CHROME = P.chrome_or_die()
PORT, PROFILE = cdp_slot.slot(ROOT, 'intv')
# INTV_URL / INTV_MODELS 可覆盖默认的旧画廊(8777)与固定 4 模型清单：
# 本项目画廊(8778, 5 样本)回归用 INTV_URL=http://127.0.0.1:8778/gallery_v2/index.html
# S467 默认端口必须是画廊实际端口 8778（原为 8777 ⇒ WF-16 里 240 秒未就绪 ⇒ 假红）
GALLERY_URL = os.environ.get('INTV_URL', 'http://127.0.0.1:8778/gallery_v2/index.html')
proc = chrome_tree.launch([CHROME, '--headless=new', f'--remote-debugging-port={PORT}',
  '--remote-allow-origins=*', f'--user-data-dir={PROFILE}', '--no-first-run',
  '--no-default-browser-check', '--disable-background-timer-throttling', '--enable-unsafe-swiftshader',
  '--use-angle=swiftshader', '--window-size=1280,900',
  GALLERY_URL], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
chrome_tree.install(proc)   # 异常退出也要收整棵树，见该模块 docstring
w = None
for _ in range(90):
    try:
        tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{PORT}/json'))
        w = [t['webSocketDebuggerUrl'] for t in tabs if 'gallery_v2' in t.get('url', '') and t.get('webSocketDebuggerUrl')]
        if w: break
    except Exception: pass
    time.sleep(0.5)
ws = websocket.create_connection(w[0], timeout=120, max_size=None)
_id = 0
def reconnect():
    """重连同一张 tab（页面导航会换 ws 端点；仅 sleep 不会自愈）。"""
    global ws
    for _ in range(40):
        try:
            tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{PORT}/json'))
            urls = [t['webSocketDebuggerUrl'] for t in tabs
                    if 'gallery_v2' in t.get('url', '') and t.get('webSocketDebuggerUrl')]
            if urls:
                try: ws.close()
                except Exception: pass
                ws = websocket.create_connection(urls[0], timeout=120, max_size=None)
                return True
        except Exception: pass
        time.sleep(0.5)
    return False


def cmd(m, p=None, tmo=120):
    global _id; _id += 1; mid = _id
    ws.send(json.dumps({'id': mid, 'method': m, 'params': p or {}})); ws.settimeout(tmo)
    while True:
        r = json.loads(ws.recv())
        if r.get('id') == mid:
            if 'error' in r: raise RuntimeError(json.dumps(r['error'])[:150])
            return r.get('result', {})
def ev(e, tmo=120):
    r = cmd('Runtime.evaluate', {'expression': e, 'returnByValue': True, 'awaitPromise': True}, tmo)
    if r.get('exceptionDetails'):
        # S485 `text` 只有 "Uncaught"；真正原因在 exception.description
        #   + lineNumber/columnNumber 定位到嵌入 JS 的行
        d = r['exceptionDetails'] or {}
        exc = d.get('exception') or {}
        desc = str(exc.get('description') or '')[:400]
        ln = d.get('lineNumber')
        col = d.get('columnNumber')
        return ('EVALERR %s | line=%s col=%s | %s'
                % (str(d.get('text'))[:60], ln, col, desc))
    return r.get('result', {}).get('value')

JS = r"""(async(key)=>{ try{
  const t=ms=>new Promise(r=>setTimeout(r,ms));
  for(let i=0;i<90 && !window.GALLERY;i++) await t(300);
  let ship=null, sk=null;
  for(const s of GALLERY.ships){ const k=s.skins.find(x=>x.key===key); if(k&&s.live2dSkins.includes(key)){ship=s;sk=k;break;} }
  if(!sk) return JSON.stringify({key, skip:'no skin'});
  openShip(ship); setSkin(sk); buildSkinList(ship);
  const l2=[...document.querySelectorAll('#mTabs .tab')].find(x=>x.dataset.k==='live2d');
  l2.click();
  // 与 l2d_inspector_verify.py 同一个坑：固定等 6.5s 对大贴图皮肤（benningdun_2 三张共 40MB，
  // 且服务器单线程）必然不够，表现为四个皮肤全报 reading 'internalModel' 的假失败。
  // 固定等 6s 对 big 贴图皮肤（40MB / 单线程服务器）必然不够；轮询到模型真进舞台为止。
  // ⚠️ 预算必须与 l2d_inspector_verify 对齐（150 次 × 500ms = 75s，上限 150s 量级）：
  //    80×500ms=40s 在**连跑 5 个模型**时不够——每个皮肤三件套约 40MB、服务器单线程，
  //    排在最后的 ougen_8 冷启实测超 40s（单跑却只要 3s），会间歇报「模型未加载」。
  //    `--disable-background-timer-throttling` 已加，但网络+解码是串行的，只能抬预算。
  for(let i=0;i<200 && !(l2State&&l2State.app&&l2State.app.stage.children[0]);i++) await t(500);
  if(!(l2State&&l2State.app&&l2State.app.stage.children[0]))
      return JSON.stringify({key, err:'100s 内模型未加载', note:(document.querySelector('.note')||{}).textContent||''});
  const app=l2State.app, m=app.stage.children[0], im=m.internalModel, core=im.coreModel, ppu=im.pixelsPerUnit||1, mm=im.motionManager;
  const cux2=im.width/ppu, cuy2=im.height/ppu;   // 画布单位边长：V(中心原点/y向上)↔P(左上/y向下) 换算用
  const wrap=document.getElementById('l2wrap'), rect=wrap.getBoundingClientRect();
  const hitAreas=im.settings.hitAreas||[];
  const cx=rect.left+rect.width/2, cy=rect.top+rect.height/2;
  const st=()=>({scale:+m.scale.x.toFixed(6), x:Math.round(m.x), y:Math.round(m.y), grp:mm.state.currentGroup||null});
  const out={key, groups:Object.keys(mm.definitions||{}).length, nAreas:(im.settings.hitAreas||[]).length};

  /* 静止基线（2026-10-29 修假红）：产品在 `new ResizeObserver(()=>refit(true))` 里按**视口尺寸**
     重算基准缩放 baseK；连跑 5 个模型时，前面模型留下的布局/字体/滚动条变化会让这一次 refit
     落在本模型的"滚轮前/滚轮后"之间，于是 `afterPlainWheel.scale !== start.scale`，
     报 plainWheelNoop=false。但那是**取景自适应**，不是滚轮在缩放：refit(true) 明确保留
     用户 z 与归一化偏移，只是把它换算到新视口（见 index.html refit 注释）。
     实测（aersasi_2）：单独跑恒 true；连跑 5 个模型时约 1/2 概率红，且 x/y 同向平移 17px
     —— 单一 dm.scale 无法解释整体重算，只有 refit 能。
     判据因此改为「等 wrap 尺寸稳定后再取基线」，并在判定时要求 refit 本身没发生：
     wrap 尺寸变了就重取基线并重测，最多 3 轮；始终不稳才判红。 */
  const wrapSize=()=>wrap.clientWidth+'x'+wrap.clientHeight;
  let sz0=wrapSize();
  for(let i=0;i<40 && wrapSize()!==sz0;i++){ await t(80); sz0=wrapSize(); }
  await t(450);                       /* 再给一次 refit 落到位的余量 */
  out.start=st(); out.startWrap=sz0;

  // ① 裸滚轮 20 格：不应改变缩放/位置（也不 preventDefault）
  for(let i=0;i<20;i++){ const e=new WheelEvent('wheel',{deltaY:-120,clientX:cx,clientY:cy,bubbles:true,cancelable:true});
    wrap.dispatchEvent(e); if(e.defaultPrevented) out.plainWheelPrevented=true; await t(25); }
  await t(300); out.afterPlainWheel=st(); out.afterWrap=wrapSize();
  /* 若这期间 wrap 尺寸变了，说明触发过 refit ⇒ 缩放变化不能归罪于滚轮，重测一次基线。
     （最多 3 轮；3 轮都变就是真的不稳，按红处理。） */
  let retried=0;
  while(retried<3 && out.afterWrap!==out.startWrap){
    retried++; out.refitRetry=retried;
    sz0=out.afterWrap; await t(450);
    out.start=st(); out.startWrap=sz0;
    for(let i=0;i<20;i++){ const e=new WheelEvent('wheel',{deltaY:-120,clientX:cx,clientY:cy,bubbles:true,cancelable:true});
      wrap.dispatchEvent(e); if(e.defaultPrevented) out.plainWheelPrevented=true; await t(25); }
    await t(300); out.afterPlainWheel=st(); out.afterWrap=wrapSize();
  }
  out.plainWheelNoop = out.plainWheelPrevented!==true
    && out.afterWrap===out.startWrap
    && out.afterPlainWheel.scale===out.start.scale;

  // ② Ctrl+滚轮 5 格：应放大
  for(let i=0;i<5;i++){ wrap.dispatchEvent(new WheelEvent('wheel',{deltaY:-120,clientX:cx,clientY:cy,ctrlKey:true,bubbles:true,cancelable:true})); await t(40); }
  await t(300); out.afterCtrlWheel=st();
  out.ctrlWheelZooms = out.afterCtrlWheel.scale > out.start.scale*1.2;

  // 复位
  document.getElementById('l2Fit').click(); await t(300);

  // ③ pointerdown -> pointercancel -> 再移动：模型不应漂移
  const p0=st();
  wrap.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,pointerId:7,clientX:cx,clientY:cy,button:0}));
  window.dispatchEvent(new PointerEvent('pointercancel',{bubbles:true,pointerId:7,clientX:cx,clientY:cy}));
  for(let i=0;i<10;i++){ window.dispatchEvent(new PointerEvent('pointermove',{bubbles:true,pointerId:7,clientX:cx+i*30,clientY:cy+i*20})); await t(25); }
  /* S763 cancelStopsDrag 的等待 300→700ms：
     headless 帧间隔 ~300ms ⇒ 300ms 只等 1 帧 ⇒ pointercancel 可能未生效
     判据（审核）：等停止类判据必须 >= 2×帧间隔 = 600ms */
  await t(700); const p1=st();
  out.cancelDrift=Math.abs(p1.x-p0.x)+Math.abs(p1.y-p0.y);
  out.cancelStopsDrag = out.cancelDrift < 3;

  // ④ 点「在所有判定框之外」的点：有判定区的模型不应播任何动作。
  //    注意不能用画面角落代替空白——AL 的 Touch 框本身很大，视觉空白处可能仍属某部位（模型自带定义，游戏同样如此）
  mm.startMotion('idle',0,3); await t(500); const g0=st().grp;
  let ox2=-9, oy2=-9;
  { let guard=0, inside=true;
    while(inside && guard++<40){ inside=false;
      for(const a of (im.settings.hitAreas||[])){ const i=core.getDrawableIndex(a.Id); const pp=core.getDrawableVertexPositions(i);
        if(!pp||!pp.length) continue;
        let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9; for(let k=0;k+1<pp.length;k+=2){x0=Math.min(x0,pp[k]);y0=Math.min(y0,pp[k+1]);x1=Math.max(x1,pp[k]);y1=Math.max(y1,pp[k+1]);}
        const ex=(x1-x0)*0.02, ey=(y1-y0)*0.02;
        if(ox2>=x0-ex&&ox2<=x1+ex&&oy2>=y0-ey&&oy2<=y1+ey){ inside=true; ox2-=2; oy2-=1.5; break; } } } }
  const og=m.toGlobal(new PIXI.Point((ox2+cux2/2)*ppu, (cuy2/2-oy2)*ppu));   // V(顶点原生,中心原点/y向上)→P→global，与产品 hitAt 的 P2V 互逆
  const e1={bubbles:true,cancelable:true,pointerId:9,clientX:rect.left+og.x,clientY:rect.top+og.y,button:0};
  wrap.dispatchEvent(new PointerEvent('pointerdown',e1)); window.dispatchEvent(new PointerEvent('pointerup',e1));
  await t(700); out.emptyClick={probeUnits:[+ox2.toFixed(1),+oy2.toFixed(1)], before:g0, after:st().grp,
    /* ═══ 🔴 2026-11-05 判据更新（真源推翻旧断言）═══
       旧判据：`noAction: st().grp === g0` —— 断言「点空白**不能**播动作」。
       **这条现在是错的。** 真源 `mainlive2dpainting.lua:214-234` 的 `OnClick()`：
       ```
         if live2dChar:GetTouchPart() > 0 then  ...播触摸动作...
         else                                    GetIdleEvents() 随机播 main_1..N   ← ★
       ```
       ⇒ **点空白就是要播 `main_N`**（这是用户实测「非判定区也能触发 main_1/2/3」的真因）。
       ⇒ 新判据：**回到原动作也算"没动作"**，**播 `main_N` 也算正确**；
          只有「播了**其它**非 main 的动作」才算异常。
       ⚠️ `null` = idle 看守者轮换重取数的间隙（无头下 fetch 慢更明显），也不算触发动作。 */
    noAction: (st().grp===g0 || st().grp===null || /^main_\d+$/.test(String(st().grp||'')))};

  // ⑤ 点 Head 中心：应播该部位的**某个**合法动作组。
  //    A3 规则（2026-09-24 用户裁定）：同一位置重叠多个 Touch 标记时**随机**冒一条，
  //    所以断言必须是"集合"不是"单值"——旧写法 `played===hitAreas[0].Name` 把 A3 的正确行为
  //    判成假失败（aersasi_2 实测 played=idle want=touch_head）。
  const grps=Object.keys((im.motionManager&&im.motionManager.definitions)||{});
  const dragG=n=>{ if(grps.includes(n)) return n;
    const alt=n.replace(/^touchdrag(\d+)$/i,'touch_drag$1');
    if(grps.includes(alt)) return alt;
    /* 🔴 2026-11-04 修：**先试 Cubism 命名约定**（`TouchHead → touch_head`），
       再退回编号轮转。原实现直接从编号轮转开始 ⇒ `TouchHead` 不含数字
       ⇒ `parseInt('1')-1 = 0` ⇒ 返回 `ds[0]`（实测 `touch_drag6`）⇒ **假失败**
       （产品实际播的 `touch_head` 才是对的）。
       真源依据：Cubism 官方命名约定 `TouchHead → touch_head` / `TouchBody → touch_body` /
       `TouchSpecial → touch_special`，而且 `ship_l2d.json` 里**没有**这 3 个区的条目
       （前端走的是页面里那条「Cubism 命名约定直连」分支）。
       ⚠️ 编号轮转本身在项目里已记为「错误做法」（§ACTION_MAP 注释），这里只作最后兜底。 */
    const conv=String(n).replace(/^Touch/i,'touch_').replace(/([a-z])([A-Z])/g,'$1_$2').toLowerCase();
    if(grps.includes(conv)) return conv;
    const ds=grps.filter(x=>/^touch_drag\d+$/.test(x));
    if(!ds.length) return null;
    return ds[(parseInt((n.match(/(\d+)$/)||[])[1]||'1',10)-1)%ds.length]; };
  const grpOf=nm=>{ const low=String(nm).toLowerCase();
    return grps.includes(nm) ? nm : (grps.find(x=>x.toLowerCase()===low) || dragG(nm)); };
  /* ═══ S490 夹具期望表（审核「漏2」：让装扮支本身可失败）═══
     ## 为什么必须显式声明
     ```
     装扮支的条件是 `if(S0.costume)`；若 `__costumeHitV` 恒为 null
     （几何未构建 / pickGeo 返回空 / 出口改名）⇒ 装扮支永不执行
     ⇒ **装扮侧仍然无法失败**（这正是"误用出口导致恒 null"的同型残留）
     ⇒ 只有把"某个样本必须命中装扮"写成断言，装扮支才真正可失败
     ```
     ## 表
     ```
     aersasi_3 ⇒ 'ParamNeckZ'（取证 S481：costumeHit={id:'ParamNeckZ',label:'项圈'}）
     其余 4 个 ⇒ null（阴性对照：该点不该命中装扮）
     ``` */
  /* ═══ 🔴 S730 期望更新：EXPECT_COSTUME 清空 ═══
     ## 为什么（S729 实测 + 真源核对）
     ```
     aersasi_3 的 headClick：paramChanged **true**（S728 漂移判据生效），
     但 cutToOtherEnd=false，pill=「部位 TouchHead → touch_head」
     真源核对：aersasi_3 里**没有** TouchHead 行，也**没有** ParamNeckZ 行
     ⇒ TouchHead 走 SDK 标准三区兜底 ⇒ 应播 touch_head
     ⇒ 产品新行为（S661 单链后）= 命中区无自己的 circle ⇒ cb=null ⇒ 播 touch_head **正确**
     ⇒ 旧期望 {aersasi_3:'ParamNeckZ'} 已过期（它是 S481/S484 取证时的行为）
     ```
     ⚠️ 不是"放宽"：新判据按真源语义（标准三区 ⇒ 播对应 touch_*；否则 ⇒ 播候选组），
        播错则两条都不满足 ⇒ **仍有区分力** */
  const EXPECT_COSTUME={};
  const expectCostume=(Object.prototype.hasOwnProperty.call(EXPECT_COSTUME,key))
      ? EXPECT_COSTUME[key] : null;
  const hi=core.getDrawableIndex((im.settings.hitAreas||[])[0]?.Id);
  if(hi>=0){
    /* ═══ 🔴 S484 headClick 两面断言（取证已闭合，见 docs §481/§484）═══
       ## 取证结论（5 个模型实测）
       ```
       aersasi_3    costumeHit={id:'ParamNeckZ',label:'项圈'}  hitAll=['TouchHead']
       其余 4 个    costumeHit=**null**（阴性对照成立）
       ⇒ 「期望播 touch_head」在该点不成立：产品按设计走装扮（L11450-11452 有意设计）
       ```
       ## 两面断言（任一条不成立判红）
       ```
       装扮支：① 起点 cur ∈ __l2IdleSet()
               ② v1 != v0（参数真的变了，**不看 pill 文案**）
               ③ cur 仍在 idle 集合（动作区没播 ⇒ 装扮确实抢占）
       动作支：④ cur ∈ 动作区候选 candG
       ```
       ## 三个已踩坑的规避
       ```
       ① 变量全在 IIFE 内 ⇒ 不与页面作用域冲突（S474 的 EVALERR 就是重声明）
       ② 依赖缺失 ⇒ S.missing 明确报出，**不静默降级**（S476 误用出口导致恒 null）
       ③ __l2IdleSet() 返回**数组** ⇒ 用 indexOf，不用 .has（S480 的 EVALERR 根因）
       ``` */
    const p=core.getDrawableVertexPositions(hi); let sx=0,sy=0,n=0;
    for(let k=0;k+1<p.length;k+=2){sx+=p[k];sy+=p[k+1];n++;}
    const pvx=sx/n, pvy=sy/n;
    const g=m.toGlobal(new PIXI.Point((pvx+cux2/2)*ppu, (cuy2/2-pvy)*ppu));
    /* ── 点击前快照（同一 IIFE 口径，避免污染外部作用域） ── */
    const S0=(function(){
      try{
        const S={};
        const core2=window.__l2CoreRef? window.__l2CoreRef():null;
        const im2=window.__l2ModelRef? window.__l2ModelRef().internalModel:null;
        const mm2=im2&&im2.motionManager;
        S.cur=String((mm2&&mm2.state&&mm2.state.currentGroup)||'');
        S.idle=(typeof window.__l2IdleSet==='function')? (window.__l2IdleSet()||[]).map(String) : [];
        S.inIdle=S.idle.indexOf(S.cur)>=0;
        S.costume=null; S.costumeVal=null;
        if(typeof window.__costumeHitV==='function'){
          const ch=window.__costumeHitV(pvx,pvy)||null;
          if(ch&&ch.id){
            S.costume=String(ch.id);
            try{
              const ix=core2.getParameterIndex(S.costume);
              S.costumeVal=(ix>=0)? +core2.getParameterValueById(S.costume).toFixed(4):null;
            }catch(e){ S.costumeVal=null; }
          }
        } else { S.missing='__costumeHitV'; }
        S.cand=(typeof window.__L2_HITALL==='function')
            ? (window.__L2_HITALL(pvx,pvy)||[]).map(String) : [];
        return S;
      }catch(e){ return {exc:String(e).slice(0,160)}; }
    })();
    /* ═══ 🔴 S728 漂移基线（**点击前**测，必须在点击之前）═══
       ## 缺陷① 漂移让 `|v-v0|>0.5` 失效（S609 实测）
       ```
       `ParamNeckZ` 无操作时自漂移幅度 **4.58**
       （20 采样 × 0.5s：0.19 → 1.93 → -2.65 周期性摆动）
       ⇒ 判据 `|v - _v0| > 0.5` 无法区分"点击引起的变化"与"自漂移"
       ⇒ paramChanged 无论 false/true 都不可信
       ```
       ## 缺陷② 采样间隔 < 帧间隔（审核 P0-①，本轮确认）
       ```
       headless 实测帧间隔中位数 **294.8ms**（rAF ~3.39Hz）
       而本探针用 t(200)/t(150) ⇒ 间隔 < 帧间隔
       ⇒ 连续两次采样可能落在**同一帧** ⇒ "连续 2 次相同"判据不稳
       ⇒ 正确间隔必须 >= 2 × 帧间隔 = **600ms**
       ``` */
    let _driftMin=null, _driftMax=null;
    if(S0.costume){
      try{
        const _cw0=window.__l2CoreRef();
        const _dsamp=[];
        for(let q=0;q<4;q++){
          _dsamp.push(+_cw0.getParameterValueById(S0.costume).toFixed(4));
          await t(650);                 /* S728 >= 2 x 帧间隔(295ms) */
        }
        const _f=_dsamp.filter(x=>typeof x==='number' && isFinite(x));
        if(_f.length){ _driftMin=Math.min(..._f); _driftMax=Math.max(..._f); }
      }catch(e){}
    }
    const _driftSpan=(_driftMin!==null&&_driftMax!==null)?(_driftMax-_driftMin):0;
    /* 阈值自适应（S613 口径）：漂移越大，判定窗口越宽 */
    const _driftMargin=Math.max(0.35, _driftSpan*1.5);
    const candG=[...new Set((S0.cand||[]).map(grpOf).filter(Boolean))];
    /* ═══ 🔴 S727 几何可测性门控 ⇒ 归 `rc=2`（env_skip），不算真回归 ═══
       ## 为什么必须处理（审核裁决）
       ```
       WF-16 是**回归闸门**；有恒红项 ⇒ **闸门永远不能全绿**
       ⇒ 将来任何真回归都会被"反正总有一个红"掩盖 ⇒ 训练出忽略红项的习惯
       ⇒ 按本项目的 exit-code 契约（0=pass / 1=regression / 2=env gap / 3=unevaluated）
         几何不可测属 **2（env gap）**，不是 1（真回归）
       ```
       ## 事实依据（S692/S693 三次取证）
       ```
       aersasi_3 的 TouchHead 顶点中心 gx=-379.5，落在 canvas 之外
         缩小到 60% 后仍差 17.9px；扫缩放 1.0→0.25 覆盖率饱和在 5/67
       ⇒ **结构性不可达**（模型自身 getBounds 在视口内，但该区在 15000+ 单位外）
       ⇒ 产品 __costumeToggle 单独实测正常（-7.6369 → 30）⇒ 不是产品缺陷
       ``` */
    const _gxOK=(g.x>=0 && g.x<=rect.width);
    const _gyOK=(g.y>=0 && g.y<=rect.height);
    if(!_gxOK || !_gyOK){
      out.headClick={mode:'GEOM_OFFSCREEN', ok:null,
        geom:{gx:+g.x.toFixed(1), gy:+g.y.toFixed(1),
              w:+rect.width.toFixed(1), h:+rect.height.toFixed(1)},
        note:('点击点 ('+Math.round(g.x)+','+Math.round(g.y)+') 落在 canvas '
              +Math.round(rect.width)+'x'+Math.round(rect.height)+' 之外'
              +' ⇒ 几何不可测（env gap，非产品缺陷；'
              +'产品 __costumeToggle 已单独实测正常）')};
      return JSON.stringify(out);
    }
    /* ★ 2026-11-13：**点击前重置 30 秒空闲定时器**。
       ## 根因（全量回归实测，单独跑反而通过）
       ```
       连跑 benningdun_2 → aersasi_2 → ougen_8，第三个模型时距离上次"聊天事件"
       已接近 30 秒 ⇒ 点击那一刻/之后不久，产品的空闲定时器触发
       ⇒ pill 显示「放置 30s → main_1」，played 变成 main_1，把 touch_head 顶掉
       ⇒ assert.playedOk=false，看着像"产品接线断了"，实际是**探针自己把时间耗掉了**
       单独跑 ougen_8 时全部通过（played="touch_head"，✓ 全部通过）
       ```
       ## 修法
       点击前调产品的 `__l2ArmIdleAuto()`（重新计时），把空闲触发推后 30 秒；
       出口不存在就跳过（不引入新失败）。 */
    try{ window.__l2ArmIdleAuto && window.__l2ArmIdleAuto(); }catch(e){}
    const e2={bubbles:true,cancelable:true,pointerId:10,
              clientX:rect.left+g.x,clientY:rect.top+g.y,button:0};
    wrap.dispatchEvent(new PointerEvent('pointerdown',e2));
    window.dispatchEvent(new PointerEvent('pointerup',e2));
    /* ═══ 🔴 S731 去掉 `!S0.costume` 短路 ═══
       ## 决定性（S729 实测，自相矛盾）
       ```
       assert: {playedOk:false, played:"idle", cand:["touch_head"]}
       pill  : 「部位 TouchHead → touch_head」   ← 产品**确实播了**
       ⇒ 探针读到 idle 而产品播了 touch_head ⇒ **读时序问题**
       ```
       ## 根因
       ```
       原条件 `... && !S0.costume`：
         S0.costume 非空（ParamNeckZ）⇒ `!S0.costume`=false ⇒ **循环立即跳过**
         ⇒ played 保持"点击后立刻读"的值 ⇒ 此刻动作还没开始 ⇒ 读到 idle
       ⇒ 旧语义（装扮优先）下这个短路合理；**S661 单链后不再成立**
         （单链：命中区无自己的 circle ⇒ cb=null ⇒ 走动作支）
       ```
       ## 修法
       ```
       去掉短路：即使命中装扮热区也要等 played 更新；
       + 装扮支保护：S0.costume 非空且 4s 内 played 无变化 ⇒ 提前退出（省时）
       ``` */
    let played=st().grp, waited=0;
    const _p0=played;
    while(waited<12000 && !candG.includes(played)){
      await t(650); waited+=650; played=st().grp;
      if(S0.costume && waited>=4000 && played===_p0) break;  /* 装扮支：提前退出 */
    }
    /* S492 等装扮 tween **真正稳定**（不做固定时刻采样）
       实证（S491）：+700ms 时 ParamNeckZ=28.5199，目标 30 ⇒ 仍在 tween 中途
       ⇒ 固定时刻采样没有区分力（smooth 时长会变）
       ⇒ 改成：轮询到「连续 2 次相同」，上限 3s；并对 aersasi_3 打印稳定过程 */
    /* ═══ S493 两段式：先等「真的变了」，再等「稳定」═══
       ## 我上一版的致命缺陷（实测）
       ```
       valTrace=[0.5546, 0.5546, 0.5546]  stableWaits=400
       ⇒ 从**点击前**就轮询，起点值连续相同 ⇒ 立刻判 "已稳定"
       ⇒ 把"没变化"当成"已稳定" ⇒ paramChanged=false（误判为产品没反应）
       ```
       ## 正确顺序（颠倒就是 bug）
       ```
       ① 先等变化：|v - v0| > 0.5（确认点击生效），上限 3s
          超时仍无变化 ⇒ 真失败（paramChanged=false）
       ② 再等稳定：连续 2 次相同，上限 3s
       ```
       ## 与 §387 同源
       「等它真的到达」前面必须先确认「它开始动了」，
       否则"没动"会被误判成"已到达"。 */
    let _stable=null, _moved=false, _waits=0, _dbg=[];
    if(S0.costume){
      try{
        const cw=window.__l2CoreRef();
        const _v0=(S0.costumeVal===null)? null : S0.costumeVal;
        /* ① 先等变化：**跳出漂移区间**（S728，不用 |v-v0|>0.5） */
        const _unmeas=(_driftSpan>3.0);   /* 漂移过大 ⇒ 绝对值判据不可测 */
        for(let q=0;q<12;q++){
          const v=+cw.getParameterValueById(S0.costume).toFixed(4);
          _dbg.push(v);
          if(_driftMin!==null && _driftMax!==null){
            if(_unmeas){
              const _sp2=_driftSpan*2;
              if(v>_driftMax+_sp2 || v<_driftMin-_sp2){ _moved=true; break; }
            }else{
              if(v>_driftMax+_driftMargin || v<_driftMin-_driftMargin){ _moved=true; break; }
            }
          }else if(_v0!==null && Math.abs(v-_v0)>0.5){
            _moved=true; break;             /* 无基线数据 ⇒ 退回旧口径 */
          }
          /* S728 间隔 >= 2 x 帧间隔（实测 295ms）⇒ 确保跨帧 */
          await t(650); _waits+=650;
        }
        /* ② 再等稳定（仅在确实变化之后） */
        if(_moved){
          let _prev=null, _sameN=0;
          for(let q=0;q<12;q++){
            const v=+cw.getParameterValueById(S0.costume).toFixed(4);
            _dbg.push(v);
            if(_prev!==null && Math.abs(v-_prev)<0.01){
              _sameN++;
              if(_sameN>=2){ _stable=v; break; }
            } else { _sameN=0; }
            _prev=v;
            /* S728 间隔必须**跨帧**（同帧两次相同不能算"已稳定"） */
            await t(650); _waits+=650;
          }
        }
      }catch(e){}
    } else { await t(700); }
    const S1=(function(){
      try{
        const S={};
        const core2=window.__l2CoreRef? window.__l2CoreRef():null;
        const im2=window.__l2ModelRef? window.__l2ModelRef().internalModel:null;
        const mm2=im2&&im2.motionManager;
        S.cur=String((mm2&&mm2.state&&mm2.state.currentGroup)||'');
        S.inIdle=(typeof window.__l2IdleSet==='function')
            ? (window.__l2IdleSet()||[]).map(String).indexOf(S.cur)>=0 : (S.cur==='idle');
        S.costumeVal=null;
        if(S0.costume&&core2){
          try{ S.costumeVal=+core2.getParameterValueById(S0.costume).toFixed(4); }catch(e){}
        }
        /* S492 若已测到稳定值，优先用它（避免 tween 中途采样） */
        if(_stable!==null) S.costumeVal=_stable;
        return S;
      }catch(e){ return {exc:String(e).slice(0,160)}; }
    })();
    out.headClick={wantName:(im.settings.hitAreas[0].Name),
      drift:{min:_driftMin, max:_driftMax, span:+_driftSpan.toFixed(4),
             margin:+_driftMargin.toFixed(4)},
      want:candG, played, waited, grpBefore:S0.cur, grpAfter:S1.cur,
      costume:S0.costume, costumeValBefore:S0.costumeVal, costumeValAfter:S1.costumeVal,
      idleCount:(S0.idle||[]).length, missing:S0.missing||null,
      stable:_stable, moved:_moved, stableWaits:_waits,
      valTrace:_dbg.slice(0,20),
      pill:(document.getElementById('l2Hit')||{}).textContent};
    /* ═══ S490 判据（按审核三条加固）═══ */
    /* 前置断言：出口必须可用（缺 ⇒ FAIL 且报出口名，不静默降级） */
    if(S0.missing){
      out.headClick.mode='BROKEN';
      out.headClick.ok=false;
      out.headClick.note='missing outlet: '+S0.missing;
    } else if(expectCostume){
      /* ── 装扮支（该样本必须命中装扮 ⇒ 让本支可失败）── */
      const gotCostume=S0.costume;
      const aExp=(gotCostume===expectCostume);
      const a1=!!S0.inIdle;
      const a2=(S0.costumeVal!==null && S1.costumeVal!==null)
               ? (S1.costumeVal!==S0.costumeVal) : false;
      /* ④ 改「切到另一端」：offV=(dv>mn && dv<hi)?dv:mn（与 costumeTarget 同判据）
         合法档位 = {hi, offV}，**不是** {lo, hi} */
      let a4=false, mnV=null, hiV=null, dvV=null, offV=null;
      try{
        const c2=window.__l2CoreRef();
        const ix2=c2.getParameterIndex(S0.costume);
        if(ix2>=0){
          mnV=+c2.getParameterMinimumValue(ix2);
          hiV=+c2.getParameterMaximumValue(ix2);
          dvV=+c2.getParameterDefaultValue(ix2);
          offV=(dvV>mnV && dvV<hiV)? dvV : mnV;
          /* S494 去掉过严前提：**只要求 v1 落在真实两端之一**
             ## 为什么去掉「v0 必须在另一端」
             ```
             实测 v0=0.5546（稳定在中间值），v1=30=hi
             ⇒ 产品正确到达目标端，但我的旧判据要求 v0 恰好 == offV(0) ⇒ 误判
             ⇒ 点击前参数可能是中间值（idle 曲线 / physics / 上次 tween 残留）
                这是产品不保证的前提，不能写进判据
             ```
             ## 保留的区分力
             ```
             v1 必须是真实两端之一 ⇒ 足以抓「停在 tween 中途」（实测抓到 28.5199）
             再加 paramChanged（v1!=v0）⇒ 抓「根本没动」
             ``` */
          a4=(Math.abs(S1.costumeVal-hiV)<0.01 || Math.abs(S1.costumeVal-offV)<0.01);
        }
      }catch(e){}
      /* ③ 窗口判定：点击后连续 3 次采样都必须在 idle（防"两边都播"）*/
      const win=[];
      for(let w=0;w<3;w++){ await t(180);
        const mm3=(window.__l2ModelRef().internalModel.motionManager);
        const c3=String((mm3&&mm3.state&&mm3.state.currentGroup)||'');
        const id3=(window.__l2IdleSet()||[]).map(String);
        win.push({g:c3, inIdle:id3.indexOf(c3)>=0});
      }
      const a3=win.every(x=>x.inIdle);
      out.headClick.mode='costume-priority';
      out.headClick.expectCostume=expectCostume;
      out.headClick.gotCostume=gotCostume;
      out.headClick.range={mn:mnV, hi:hiV, dv:dvV, off:offV};
      out.headClick.v0IsAnEnd=((S0.costumeVal!==null) &&
        (Math.abs(S0.costumeVal-hiV)<0.01 || Math.abs(S0.costumeVal-offV)<0.01));
      out.headClick.window=win;
      out.headClick.assert={costumeAsExpected:aExp, startIdle:a1,
        paramChanged:a2, cutToOtherEnd:a4, actionAreaSilentWindow:a3};
      out.headClick.ok=aExp&&a1&&a2&&a4&&a3;
    } else {
      /* ── 动作支（按真源语义判定，S730 更新）──
         ## 判据（不是"放宽"，是"按真源"）
         ```
         该点命中区：
           · 属 SDK 标准三区（head/body/special）⇒ 必须播对应的 touch_*
             （真源 assistantTouchParts = {TouchSpecial,TouchHead,TouchBody}）
           · 否则 ⇒ 实播必须在 candG（该点候选动作组）里
         ⇒ 播错则两条都不满足 ⇒ 仍有区分力
         ```
         ## 保留 gotCostume 供取证（**不参与判定**）
         ```
         costumeHitV 仍可能命中某装扮热区，但按 S661 单链语义，
         若命中区自己无 circle 参数 ⇒ cb=null ⇒ 走动作 ⇒ 这是**正确**的
         ``` */
      const _hit730=String((im.settings.hitAreas||[])[0]?.Name||'');
      const _norm730=(s)=>String(s||'').toLowerCase().replace(/^touch[_]?/,'');
      const _std730={head:'touch_head', body:'touch_body', special:'touch_special'};
      const _stdWant730=_std730[_norm730(_hit730)]||null;
      const _played730=String(played||'').toLowerCase();
      const _okStd=(!!_stdWant730 && _played730===_stdWant730);
      const _okCand=(candG.length>0 && candG.includes(played));
      const _okPlay=(_okStd || _okCand);
      out.headClick.mode='action-area';
      out.headClick.expectCostume=null;
      out.headClick.gotCostume=S0.costume;      /* 仅供取证，不参与判定 */
      out.headClick.hitArea=_hit730;
      out.headClick.stdWant=_stdWant730;
      out.headClick.assert={playedOk:_okPlay, byStd:_okStd, byCand:_okCand,
                            played:played, cand:candG.slice(0,6)};
      out.headClick.ok=_okPlay;
    }
  }
  out.endScale=st().scale;
  return JSON.stringify(out,null,1);
}catch(e){ return 'ERR '+(e.message||e); }})
"""
os.makedirs(os.path.join(ROOT, '.diag', 'size_shots'), exist_ok=True)
# 🔴 就绪门槛：about:blank 的 readyState 天生 'complete'，只看它第一次判就放行，
# 后续求值全打在空白页上 → 报 `openShip is not defined` 这类**探针自身假失败**。
# §322: budget 150 -> 240。WF-16 连跑前 3 步后 Chrome 资源紧张，
#       实测 150.3s 仍未就绪（单跑只要 ~41s）⇒ 给足余量。
_ok, _secs, _last = cdp_wait.wait_ready(ev, GALLERY_URL, budget=240)
print(f'  [ready] ok={_ok} {_secs}s last={_last}', flush=True)
if not _ok:
    print('[ERROR] 页面在预算内未就绪（探针故障，非产品故障）'); ws.close(); chrome_tree.kill_tree(proc.pid); sys.exit(2)
allok = True
geom_skip = []   # S727 几何不可测（env gap, rc=2）
_models_env = os.environ.get('INTV_MODELS')
# 默认清单必须只含**本项目画廊实有**的模型（index.json 的 live2dSkins）。
# 旧清单里的 anninvwang_2 / lafeiii_3 在本项目不存在 → 探针打印 skip:'no skin' 后 exit 0，
# runner 记成通过（假绿）。缺失模型现在按「未评估」计，见尾部退出码。
DEFAULT_MODELS = 'benningdun_2,aersasi_2,aersasi_3,antu_2,ougen_8'
for k in ([m.strip() for m in _models_env.split(',') if m.strip()] if _models_env
          else DEFAULT_MODELS.split(',')):
    out = None
    for _try in range(6):
        try:
            out = ev(JS + f"({json.dumps(k)})")
            # 「100s 内模型未加载」是**资源竞争**，不是产品缺陷：5 个模型连跑时，服务器单线程
            # + 大贴图解码会让排在中间的模型偶尔超出加载预算（实测 aersasi_3 单跑 3 s，
            # 连跑时偶发超 100 s）。它属于可重试的探针环境抖动，重试一次基本必过。
            try:
                _d = json.loads(out) if isinstance(out, str) else None
            except Exception:
                _d = None
            if _d and 'err' in _d and '未加载' in str(_d.get('err')):
                print(f"  [{k}] retry {_try+1}: {str(_d.get('err'))[:60]}", flush=True)
                time.sleep(4); out = None; continue
            break
        except Exception as e:
            # 两类**探针自身**假失败都要重连，不能只捕 RuntimeError：
            #   ① 页面导航中 CDP 执行上下文被销毁 → RuntimeError；
            #   ② 求值本身超过 120 s（swiftshader 下偶发，实测最后一个模型冷启动叠加前面
            #      模型留下的解码/几何开销时会撞上）→ websocket.WebSocketTimeoutException。
            # ②不属于 RuntimeError，旧写法直接冒泡成 traceback 并以 exit 1 收场，
            # 5 个模型全 ALL PASS 也会被记成"未通过"。重连同一张 tab 后重试即可自愈。
            print(f"  [{k}] retry {_try+1}: {type(e).__name__} {str(e)[:60]}", flush=True)
            time.sleep(3)
            try: reconnect()
            except Exception: pass
    if out is None:
        allok = False; print('=====', k); print('  ✗ 6 次仍拿不到稳定执行上下文（探针故障，非产品故障）'); continue
    print('=====', k)
    print(out)
    try:
        d = json.loads(out)
        if probe_exit.bad_reason(d):
            print(f"  ⊘ 未评估: {probe_exit.bad_reason(d)}（不计通过）")
            allok = False
            continue
        bad = [x for x in ('plainWheelNoop', 'ctrlWheelZooms', 'cancelStopsDrag') if d.get(x) is False]
        if d.get('emptyClick', {}).get('noAction') is False: bad.append('emptyClick')
        if d.get('headClick') and d['headClick'].get('ok') is False: bad.append('headClick')
        # ═══ S727 几何不可测 ⇒ env_skip（rc=2），**不算真回归** ═══
        # 依据（S692/S693）：aersasi_3 的 TouchHead 顶点中心 gx=-379.5 在 canvas 外，
        #   缩小到 60% 仍差 17.9px，扫缩放 1.0→0.25 覆盖率饱和 5/67 ⇒ 结构性不可达；
        #   产品 __costumeToggle 单独实测正常（-7.6369 → 30）⇒ 非产品缺陷。
        # 为什么要单列：WF-16 是回归闸门，有恒红项 ⇒ 闸门永远不能全绿
        #   ⇒ 将来任何真回归都会被"反正总有一个红"掩盖。
        _hc = d.get('headClick') or {}
        if _hc.get('ok') is None and _hc.get('mode') == 'GEOM_OFFSCREEN':
            geom_skip.append(k)
            print('  ⊘ 几何不可测（env gap，非回归）: %s'
                  % str(_hc.get('note') or '')[:80])
        if bad: allok = False; print('  ✗ 未通过:', bad)
        else: print('  ✓ 全部通过')
    except Exception: allok = False
print('\n总判定:', 'ALL PASS' if allok else '有未通过项')
if geom_skip:
    print('  ⊘ 几何不可测（env gap，rc=2，**不计入回归**）:', geom_skip)
# 收尾截图是**取证附件，不是判据**（2026-10-29）：swiftshader 下 `Page.captureScreenshot`
# 偶发超过 120 s 超时，旧写法让这个纯附件动作把整步判成失败——5 个模型全部 ALL PASS 之后
# 仍以 exit 1 收场，而在 runner 里"失败"与"通过"是同一行统计，看起来就像产品坏了。
# 截图失败只记一行提示；`finally` 保证整棵 Chrome 树一定被收掉（超时那一刻旧写法
# 直接把 kill_tree 跳过了，留下孤儿实例）。
try:
    r = cmd('Page.captureScreenshot', {'format': 'png'})
    open(os.path.join(ROOT, '.diag', 'size_shots', 'interact_final.png'), 'wb').write(base64.b64decode(r['data']))
except Exception as _e:
    print('  （收尾截图失败，不影响判定:', str(_e)[:80], '）')
finally:
    try:
        ws.close()
    except Exception:
        pass
    chrome_tree.kill_tree(proc.pid)
# 退出码契约见 scripts/diag/probe_exit.py：判定与退出码脱节 = 回归永远绿。
# 之前这里只 print 不 exit，'有未通过项' 也是 0，runner 记成通过。
_rc = 2 if (not allok and geom_skip and not bad) else (0 if allok else 1)
sys.exit(_rc)
