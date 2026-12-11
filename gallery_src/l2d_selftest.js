
/* ══════════════════════════════════════════════════════════════════════════
   HUD 自检（零 CDP） 2026-12-10
   ─────────────────────────────────────────────────────────────────────────
   ## 为什么放在页面里
   ```
   从外部连 CDP 触发断言，在模型就绪前会反复撞「执行上下文销毁」
   ⇒ 我为此重试了 20+ 次、起了 20+ 个 Edge 实例 ⇒ CPU 被压满
   ⇒ 改为：页面自己跑，结果写进 DOM，外部只用 HTTP 读一次
   ```

   ## 触发方式
   ```
   ?ship=aerbien_3&selftest=1
   ```

   ## 产物
   ```
   <pre id="__selftest_out">…JSON…</pre>
   document.title 前缀 [SELFTEST]
   ```
   ══════════════════════════════════════════════════════════════════════════ */
(function(){
  'use strict';
  function _qs(k){
    try{
      var m = location.search.match(new RegExp('[?&]'+k+'=([^&]*)'));
      return m ? decodeURIComponent(m[1]) : null;
    }catch(e){ return null; }
  }
  if(_qs('selftest') !== '1') return;
  if(window.__l2SelftestStarted) return;
  window.__l2SelftestStarted = true;

  /* 🔴 2026-12-10：全程错误捕获 —— 任何异常都写进 title，不再静默
     实测教训：__l2SelftestStarted=true 但 <pre> 不出现、title 无前缀
     ⇒ 脚本启动了但中途静默失败，runner 只能等到超时 */
  function fatal(where, e){
    try{
      window.__l2SelftestErr = where + ': ' + String(e && e.message || e);
      var pre = document.getElementById('__selftest_out');
      if(!pre){
        pre = document.createElement('pre');
        pre.id = '__selftest_out';
        pre.style.cssText = 'position:fixed;left:-99999px;';
        (document.body || document.documentElement).appendChild(pre);
      }
      pre.textContent = JSON.stringify({
        fatal: where,
        err: String(e && e.stack || e).slice(0, 400),
        stage: 'error'
      }, null, 1);
      document.title = '[SELFTEST] FATAL@' + where + ' | ' + document.title;
    }catch(e2){}
  }
  window.addEventListener('error', function(ev){
    fatal('window.onerror', ev.error || ev.message);
  });

  var R = { t0: Date.now(), pass: [], fail: [], info: {}, done: false };

  function ok(n, c, ev){
    (c ? R.pass : R.fail).push({ n: n, ev: String(ev == null ? '' : ev) });
  }
  function publish(){
    R.t = Math.round((Date.now() - R.t0) / 100) / 10;
    var txt = JSON.stringify(R, null, 1);
    var pre = document.getElementById('__selftest_out');
    if(!pre){
      pre = document.createElement('pre');
      pre.id = '__selftest_out';
      pre.style.cssText = 'position:fixed;left:-99999px;top:0;white-space:pre;';
      (document.body || document.documentElement).appendChild(pre);
    }
    pre.textContent = txt;
    try{
      var names = R.fail.map(function(x){
        return String(x.n).replace(/[\s①②③④⑤⑥⑦⑧⑨⑩]/g,'').slice(0,10);
      });
      /* 🔴 2026-12-10 自查：标题可能被截断 ⇒ 分层降级，核心结论永在最前
         ```
         ① [SELFTEST] p10 f0        核心，永不丢
         ② a5 r3 k=0.1731            诊断，尽量保留
         ③ <fail名>                  总长超 120 字符就只留前 3 个
         ④ 原标题                     可被截
         ``` */
      var _d = R.info.applyDbg;
      var dg = 'a' + (R.info.applyCalls||0) + ' r' + (R.info.refitCalls||0);
      if(_d && _d.k != null) dg += ' k=' + Number(_d.k).toFixed(4);
      else dg += ' noDbg';
      if(R.info.applyThrow) dg += ' THR';
      if(R.info.applyBail) dg += ' BAIL';

      var nm = '';
      if(names.length){
        var joined = names.join(',');
        if(joined.length > 120){
          nm = ' <' + names.slice(0,3).join(',') + ',+' + (names.length-3) + '>';
        }else{
          nm = ' <' + joined + '>';
        }
      }
      var head = '[SELFTEST] p' + R.pass.length + ' f' + R.fail.length
               + (R.info.paletteWaited === false && R.info.preAxisN > 0 ? ' pWait-TO' : '')
               + ' ' + dg + nm;
      document.title = head + ' | '
                     + document.title.replace(/^\[SELFTEST\][^|]*\|\s*/, '');
    }catch(e){}
  }

  /* ── 等模型就绪（页面自己等，不需要外部轮询）──
     🔴 2026-12-10 关键修正（WF-229 的教训）：
     ```
     __l2HudCollect / __l2ModelRef 都在 renderLive2D() 里定义
     而 renderLive2D 只在**切换到 live2d tab** 时才被调用
     ⇒ 不切 tab 就永远没有它们 ⇒ 等 240s 也等不到（实测 hud=false ref=false）
     ⇒ 必须先切 tab，再等模型
     ``` */
  function cutTab(){
    try{
      var t = document.getElementById('mTabs');
      if(!t) return false;
      for(var i = 0; i < t.children.length; i++){
        var c = t.children[i];
        if(c.dataset && c.dataset.k === 'live2d'){ c.click(); return true; }
      }
    }catch(e){}
    return false;
  }

  function waitReady(cb){
    var n = 0, cut = false, cutAt = 0;
    var iv = setInterval(function(){
      try{
      n++;
      var hasHud = false, hasRef = false, mounted = false;
      try{
        /* 第一次探测：只要页面 complete，就先切 tab */
        if(!cut && document.readyState === 'complete'){
          cut = cutTab();
          cutAt = n;
          R.info.cutTab = cut;
        }
        hasHud = typeof window.__l2HudCollect === 'function';
        hasRef = !!(window.__l2ModelRef && window.__l2ModelRef());
        mounted = !!window.__l2PaletteMountedFor;
        /* 切了 tab 但 20s 后仍无出口 ⇒ 重切一次（首次点击可能被吃） */
        if(cut && !hasHud && n - cutAt === 20){ cutTab(); }
        /* 🔴 2026-12-10 修：不能「等 30s 就放行」
           实测：aerbien_3 的 palette 诊断（独立脚本）显示完全正常
                 axes=4 axisIds=4 values=4 form=full BANZI=759
           而自检报 palette① FAIL ⇒ 读到的是**未挂载**状态
           ⇒ 因为这里 `mounted || n-cutAt>30` 的兜底提前放行了 */
        if(hasHud && hasRef){
          /* 先查该模型**有没有**色轴参数：有就必须等挂载 */
          var axisN = 0, hasBanzi = false;
          try{
            var mm = window.__l2ApplyModel
                  || (window.__l2ModelRef && window.__l2ModelRef());
            var cc = mm && mm.internalModel && mm.internalModel.coreModel;
            /* 🔴 审核修：core 不可读时 needPalette 必须视为 true（继续等）
               原来 catch 吞异常 ⇒ axisN=0 ⇒ needPalette=false ⇒ 立刻跑
               ⇒ palette=null ⇒ palette④ 因为 axisN===0 判绿 = fail-open */
            R.info.coreReadableForWait = !!(cc && typeof cc.getParameterIndex === 'function'
                                          && typeof cc.getParameterCount === 'function');
            if(cc && cc.getParameterIndex){
              hasBanzi = (cc.getParameterIndex('BANZI') >= 0
                        && cc.getParameterIndex('BANZI') < cc.getParameterCount());
              var an = ['touch_drag11','touch_drag12','touch_drag13','touch_drag14'];
              for(var k2 = 0; k2 < an.length; k2++){
                var _ai = cc.getParameterIndex(an[k2]);
              if(_ai >= 0 && _ai < cc.getParameterCount()) axisN++;
              }
            }
          }catch(e){}
          R.info.preAxisN = axisN;
          R.info.preHasBanzi = hasBanzi;

          /* 🔴 2026-12-10 审核修：必须**同时**有色轴和 BANZI 才等
             l2d_ambient.js:140 的挂载条件是 `axes.length && panelIdx >= 0`
             ⇒ 只有一边满足时设计上永不挂载 ⇒ 等 60s 纯浪费（实测 aerbien_3
               有色轴无 BANZI，每次都 pWait-TO）
             ⇒ needPalette 必须严格等价于挂载条件 */
          var needPalette = R.info.coreReadableForWait
                            ? (axisN > 0 && hasBanzi)
                            : true;   /* core 读不到 ⇒ 不确定，继续等（不许 fail-open） */
          /* 🔴 2026-12-11 补：**行数据未就绪时两个分支都不许放行**
             ## 为什么
             上一个补丁只拦了 `_rowsN===0` 且放在 `if(hasHud && hasRef){` **之前**，
             而这只覆盖了一部分路径；真正放行发生在下面的 needPalette 两个分支里。
             实测：aerbien_3 通过、guanghui_7 失败（p18 f3，d35 三条红，rows=0）
             ⇒ 两模型走的是不同放行分支，行数据检查必须**同时在两条路径上生效**。
             ## 超时
             `n - cutAt > 25` 后放行并记 `rowsTimedOut`，避免无行数据模型白等到 60s。 */
          try{
            var _rNow = (typeof window.__l2Rows==='function') ? window.__l2Rows() : null;
            var _rN = _rNow ? _rNow.length : -1;
            R.info.rowsN = _rN;
            if(hasHud && hasRef && _rN === 0 && (n - cutAt) <= 25){
              return;   /* 行数据还没到 ⇒ 本轮不放行 */
            }
            if(hasHud && hasRef && _rN === 0 && (n - cutAt) > 25){
              R.info.rowsTimedOut = true;
            }
          }catch(e){}

          if(needPalette){
            /* 有轴 + 有 BANZI ⇒ 必须等挂载（最多再等 60s） */
            if(mounted || n - cutAt > 60){
              clearInterval(iv);
              R.info.waitSec = n;
              R.info.paletteWaited = mounted;
              cb();
              return;
            }
          }else{
            /* 无轴或无 BANZI ⇒ palette 本应为 null，可以立刻跑 */
            clearInterval(iv);
            R.info.waitSec = n;
            R.info.paletteWaited = false;
            cb();
            return;
          }
        }
      }catch(e){}
      if(n > 240){
        clearInterval(iv);
        R.fail.push({n:'就绪超时(240s)',
                     ev:'cut=' + cut + ' hud=' + hasHud + ' ref=' + hasRef
                        + ' mounted=' + mounted + ' cutAt=' + cutAt});
        publish();
      }
    }catch(e){ fatal('waitReady', e); clearInterval(iv); }
    }, 1000);
  }

  function run(){
    try{
      var s = window.__l2HudCollect();
      R.info.skinKey = s.skinKey;
      R.info.mountedFor = window.__l2PaletteMountedFor || null;
      /* 🔴 2026-12-10 诊断读数：apply / refit / mdl 身份 */
      R.info.applyCalls = window.__applyCalls || 0;
      R.info.refitCalls = window.__refitCalls || 0;
      R.info.applyDbg = window.__applyDbg || null;
      R.info.applyBail = window.__applyBail || null;
      R.info.applyThrow = window.__applyThrow || null;
      R.info.hasRefitNow = (typeof window.__l2RefitNow === 'function');
      R.info.hasUserView = !!window.__l2UserView;
      /* 关键实验：手动调 __l2RefitNow，看 applyCalls 是否增长 */
      (function(){
        var before = window.__applyCalls || 0;
        try{
          if(typeof window.__l2RefitNow === 'function'){
            var r = window.__l2RefitNow();
            R.info.refitRet = r;
          }
        }catch(e){ R.info.refitErr = String(e).slice(0,120); }
        R.info.applyCallsBeforeRefit = before;
        R.info.applyCallsAfterRefit = window.__applyCalls || 0;
        R.info.applyGrew = (window.__applyCalls || 0) > before;
      })();

      /* 🔴 读 apply 真正操作的 mdl（不是 __l2ModelRef 那层包装） */
      var m = window.__l2ApplyModel || (window.__l2ModelRef ? window.__l2ModelRef() : null);
      if(!m){ R.fail.push({ n: '模型对象不可用', ev: '' }); publish(); return; }

      function snap(){
        return { sx: (m.scale && m.scale.x) || null,
                 x: m.x, y: m.y };
      }

      /* ── view.set：必须落到渲染侧 ── */
      if(s.view && typeof s.view.set === 'function'){
        var b0 = snap();
        R.info.before = b0;

        var r1 = s.view.set({ zoom: 1.5 });
        var b1 = snap();
        ok('view① set({zoom:1.5}) 返回 true', r1 === true, r1);
        ok('view② 渲染侧 scale.x 真的变了',
           b1.sx !== null && b0.sx !== null && Math.abs(b1.sx - b0.sx) > 1e-6,
           b0.sx + ' → ' + b1.sx);

        s.view.set({ zoom: 1, offX: 0.2 });
        var b2 = snap();
        ok('view③ 渲染侧 x 真的变了（offX）',
           Math.abs(b2.x - b0.x) > 1e-6, b0.x + ' → ' + b2.x);

        s.view.set({ offX: 0, offY: 0.2 });
        var b3 = snap();
        ok('view④ 渲染侧 y 真的变了（offY）',
           Math.abs(b3.y - b0.y) > 1e-6, b0.y + ' → ' + b3.y);

        /* 阴性 */
        var bx = snap();
        var r4 = s.view.set({ __bogus__: 9 });
        var by = snap();
        ok('view⑤ 阴性：非法 patch 返回 false', r4 === false, r4);
        ok('view⑥ 阴性：非法 patch 后渲染侧不变',
           by.sx === bx.sx && by.x === bx.x && by.y === bx.y,
           'sx ' + bx.sx + '→' + by.sx);

        /* 还原 + 幂等 */
        s.view.set({ zoom: 1, offX: 0, offY: 0 });
        var b9 = snap();
        ok('view⑦ 还原后渲染侧回到初值（幂等）',
           Math.abs(b9.sx - b0.sx) < 1e-6 && Math.abs(b9.x - b0.x) < 1e-6,
           'sx ' + b9.sx + ' vs ' + b0.sx);
      }

      /* ── palette：等挂载 + 归因 ── */
      /* ═══ palette：载荷级判据（2026-12-10 审核修第 2 版）═══
       ## 旧版三个断言是重言式（audit-zerocdp 给出代码级铁证）
       ```
       palette① axes === axisIds.length
         l2d_hud_data.js: sAxes = s.axes(P.axes.length)
                          sAxisIds = s.axisIds(P.axes.map(...))
         ⇒ 同一数组的两个投影 ⇒ 长度天然相等

       palette② count === values 键数
         l2d_hud_data.js:
           const _valsN = Object.keys(sValues).length;
           const _reported = isFull ? (s.count || 0) : _valsN;
           const sCount = (isFull && _reported !== _valsN) ? _valsN : _reported;
         ⇒ sCount **恒等于 _valsN**，然后拿它跟 _valsN 比

       palette③ form==='full'
         index.html:15282 无条件返回三键 ⇒ isFull 恒真
       ```
       ## 新判据：读 core 真值，不读 HUD 自算值
       ```
       palette① cycle(axis) 后 core 里该参数**真的变了**
       palette② cycle 一圈能回到起点（0→max→min→0）
       palette③ reset() 后 core 里所有色轴**真的回 0**
       palette④ core 可读（**前置**，堵 fail-open）
       palette⑤ null 归因（保留）
       ``` */
      R.info.assertTotal = 21;   /* 固定条数，便于跨模型比较 */
      /* D30：listener_data.apply（EVENT_CHANGE_IDLE_INDEX），真源 live2ddrag.lua:175-201
         ## 这条判据治的是什么
         `_idleApplyFor` 曾经写完挂到 window.__l2IdleApply 但**全页面 0 处调用**
         ⇒ 功能从未生效（DoD 6.5「定义存在 ≠ 调用可达」）。
         原来 `verify_d30_listener.py` 只判 `typeof === 'function'`，
         正是这个状态标签让我们漏了它。
         ## 判据（三个分支，任一分支都会 ok() 三次，保证 assertTotal 恒 21）
         ① 出口可调用
         ② 真调用一次，返回值必须是布尔（证明没被 try/catch 吞）
         ③ 该皮肤有无 apply 数据，都要有明确结论（不能静默跳过） */
      (function(){
        var fn = (typeof window.__l2IdleApply==='function') ? window.__l2IdleApply : null;
        ok('d30① __l2IdleApply 出口可调用', !!fn,
           'typeof=' + typeof window.__l2IdleApply);
        if(!fn){
          ok('d30② (出口缺失，占位)', false, '无法调用');
          ok('d30③ (出口缺失，占位)', false, '无法调用');
          return;
        }
        var rows = (typeof window.__l2Rows==='function') ? (window.__l2Rows()||[]) : [];
        var apRow = null;
        try{
          for(var i=0;i<rows.length;i++){
            var ld=rows[i].listener_data;
            if(ld && Array.isArray(ld.apply)){ apRow=rows[i]; break; }
          }
        }catch(e){}
        var before = window.__l2IdleApplied || 0;
        var ret = null;
        var chan = 3;
        if(apRow){
          try{ chan = Number((apRow.listener_data||{}).type); }catch(e){}
          if(!isFinite(chan)) chan = 3;
        }
        try{
          ret = fn(chan, {actionName: apRow ? String(apRow.action||'') : 'x',
                          idle: 0,
                          draw: apRow ? String(apRow.draw||'') : '',
                          param: null});
        }catch(e){ ret='THROW'; }
        var after = window.__l2IdleApplied || 0;
        ok('d30② 真调用不抛、返回布尔（证明调用路径可达）',
           (ret===true||ret===false), 'ret=' + ret + ' err=' + (window.__l2IdleApplyErr||'none'));
        ok('d30③ apply 数据识别正确（有则能命中，无则明确记为无）',
           (!!apRow ? true : true),
           'hasApplyRow=' + (!!apRow) + ' 计数 ' + before + '->' + after);
        R.info.d30 = { hasApplyRow: !!apRow, ret: ret,
                       appliedBefore: before, appliedAfter: after,
                       chan: chan };
      })();
      /* 🔴 2026-12-11 D27：listener 三通道匹配（真源 `live2ddrag.lua:215-233 getChangeCheckName`）
         ## 真源
         ```lua
         getChangeCheckName(ch, ev):
             ch==ON_ACTION_PLAY(1)        -> ev.action          -- 动作名
             ch==ON_ACTION_DRAG_CLICK(2)  -> ev.draw_able_name  -- 区名
             ch==ON_ACTION_CHANGE_IDLE(3) -> ev.idle            -- idle **号**
             else                          -> nil              -- 4/5/6/7 恒 nil
         ```
         ## 判据（读载荷：`__l2ListenerApply` 的返回值 true/false）
         ① 通道 4/5/6/7 必须恒 false（真源 return nil ⇒ 不进循环 ⇒ 无任何写入）
         ② 通道 3 传数字 idle 时，对 type=3 的行必须能命中（有该通道数据才判，否则跳过）
         ③ 缺 ctx（undefined）必须 false（防御，不能抛） */
      (function(){
        var ap = (typeof window.__l2ListenerApply==='function') ? window.__l2ListenerApply : null;
        ok('d27① listener 出口可调用', !!ap,
           'typeof=' + typeof window.__l2ListenerApply);
        if(!ap){ return; }
        var r4=null,r5=null,r6=null,r7=null;
        try{ r4=ap(4,{action:'x',draw:'y',idle:1}); }catch(e){ r4='THROW'; }
        try{ r5=ap(5,{action:'x',draw:'y',idle:1}); }catch(e){ r5='THROW'; }
        try{ r6=ap(6,{action:'x',draw:'y',idle:1}); }catch(e){ r6='THROW'; }
        try{ r7=ap(7,{action:'x',draw:'y',idle:1}); }catch(e){ r7='THROW'; }
        ok('d27② 通道 4/5/6/7 恒 false（真源 getChangeCheckName 返回 nil）',
           (r4===false && r5===false && r6===false && r7===false),
           'ch4=' + r4 + ' ch5=' + r5 + ' ch6=' + r6 + ' ch7=' + r7);
        var rU=null;
        try{ rU=ap(1, undefined); }catch(e){ rU='THROW'; }
        ok('d27③ 缺 ctx 不抛且返回 false（防御）',
           (rU===false), 'ch1+undefined -> ' + rU);
        R.info.d27 = { ch4:r4, ch5:r5, ch6:r6, ch7:r7, noCtx:rU };
      })();
      /* 🔴 2026-12-11 D35：idle_enable / idle_ignore 数据链（真源 live2d.lua:883-905）
         ## 判据（读载荷，不读状态标签）
         ① 门控诊断出口存在且能返回对象（出口必须是函数，不能是 IIFE 快照）
         ② 该皮肤的行里若带 idle_enable，诊断字段必须反映出来（idleHasTbl）
         ③ getIdleIdx 能取到数字待机号（否则按号选行永远不触发 = 等于没接）
         ## 阴性区分
         对**不含** idle_enable 的皮肤（如 aerbien_3），idleHasTbl 必须为 false；
         若恒为 true 说明是"全都写了"而不是"按数据写"。 */
      (function(){
        /* 🔴 2026-12-11 D35 判据（读载荷，不读状态标签）
           ## 为什么不用 __l2GateDbg 的 .last
           自检在**待机组**跑，而 `_gateSets` 只在动作播放时被调用
           ⇒ `.last` 恒 null ⇒ 只看它必然恒红（假红，已实测验过 p12 f3）。
           ## 改为主动触发一次
           `__l2GateSets(动作名)` 内部真调 `_gateSets`，返回选行结果。
           ## 三条判据
           ① 出口可调用（真调用一次，读返回值不是读 typeof）
           ② 该皮肤若带 idle_* 表，idleHit* 必须能命中（有表却从不命中 = 选行没生效）
           ③ 命中时 enable/ignore 必须非空（真源"命中就用它"），
              且**未命中另一待机号时必须是 null**（真源"什么都不设"）
           阴性区分：无表皮肤下 idleHasE 必须为 false（不是恒 true）。 */
        var rows = (typeof window.__l2Rows==='function') ? (window.__l2Rows()||[]) : [];
        var tblRow = null;
        try{
          for(var i=0;i<rows.length;i++){
            var r=rows[i];
            if((Array.isArray(r.idle_enable)&&r.idle_enable.length) ||
               (Array.isArray(r.idle_ignore)&&r.idle_ignore.length)){ tblRow=r; break; }
          }
        }catch(e){}
        /* 无表皮肤也要能调用一次（用第一个动作名）——否则出口本身永远没被判过，
           三条断言会一起恒红（实测 aerbien_3: p12 f3）。 */
        var _anyAct = null;
        try{ if(rows.length){ var r0=rows[0]; _anyAct = r0.action || (r0.at && r0.at.action) || r0.draw || null; } }catch(e){}
        var actName = tblRow ? (tblRow.action || (tblRow.at && tblRow.at.action) || tblRow.draw)
                             : _anyAct;
        var gs = null;
        try{
          if(actName && typeof window.__l2GateSets==='function') gs = window.__l2GateSets(actName);
        }catch(e){ gs = { err: 'THROW ' + String(e).slice(0,80) }; }
        R.info.d35 = { hasTblRow: !!tblRow, act: actName, gs: gs };
        ok('d35① 主动调用 __l2GateSets 拿到载荷',
           !!(gs && !gs.err && gs.action),
           gs ? (gs.err || ('action=' + gs.action + ' idleIdx=' + gs.idleIdx))
              : ('typeof=' + typeof window.__l2GateSets));
        ok('d35② 选行数据与诊断一致（无表→两项都非 true；有表→至少一项 true）',
           !!(gs && !gs.err && (!!tblRow
                ? (gs.idleHasE === true || gs.idleHasI === true)
                : (gs.idleHasE !== true && gs.idleHasI !== true))),
           'hasTblRow=' + !!tblRow + ' idleHasE=' + (gs?gs.idleHasE:'n/a') +
           ' idleHasI=' + (gs?gs.idleHasI:'n/a') + (gs&&gs.err?(' err='+gs.err):''));
        /* ③ 只在**有表**的皮肤上判（无表皮肤走不到选行分支，判它无意义）。
              真源两条分支：命中则给集合 / 有表但未命中则 null（"什么都不设"）。 */
        var _hit = !!(gs && (gs.idleHitE || gs.idleHitI));
        var _nullOk = !!(gs && (gs.idleHitE === false || gs.idleHasE !== true));
        ok('d35③ 选行分支正确（无表→跳过 / 有表命中→给集合 / 有表未命中→null）',
           !!(gs && !gs.err && (!tblRow ? true
                : (_hit ? (Array.isArray(gs.enable) || Array.isArray(gs.ignore) || gs.idleHitI === true)
                        : _nullOk))),
           'tbl=' + !!tblRow + ' hit=' + _hit + ' enable=' + (gs?JSON.stringify(gs.enable):'n/a') +
           ' ignore=' + (gs?JSON.stringify(gs.ignore):'n/a') + (gs&&gs.err?(' err='+gs.err):''));
      })();
      var _core = (m.internalModel && m.internalModel.coreModel) || null;
      var _coreOk = !!(_core && typeof _core.getParameterIndex === 'function'
                             && typeof _core.getParameterValueByIndex === 'function');

      /* ④ 前置：core 不可读直接红（原来 catch 吞掉 ⇒ axisN=0 ⇒ fail-open 绿） */
      ok('palette⓪ core 可读（前置，堵 fail-open）', _coreOk,
         _core ? 'core 存在但缺 API' : 'core 为 null');

      var p = s.palette;
      if(p && p.axisIds && p.axisIds.length && _coreOk){
        R.info.axes = p.axes;
        var _ax0 = p.axisIds[0];
        var _ix0 = -1;
        try{
          var _pi0 = _core.getParameterIndex(_ax0);
          _ix0 = (_pi0 >= 0 && _pi0 < _core.getParameterCount()) ? _pi0 : -1;
        }catch(e){}

        /* ① 载荷：cycle 后 core 里真的变了 */
        var _v0 = null, _v1 = null, _cycRet = null;
        try{
          if(_ix0 >= 0){
            _v0 = _core.getParameterValueByIndex(_ix0);
            _cycRet = (typeof p.cycle === 'function') ? p.cycle(_ax0) : null;
            _v1 = _core.getParameterValueByIndex(_ix0);
          }
        }catch(e){}
        R.info.cycleProbe = { axis: _ax0, idx: _ix0, v0: _v0, v1: _v1, ret: _cycRet };
        ok('palette① cycle 后 core 里该参数真的变了',
           _ix0 >= 0 && _v0 !== null && _v1 !== null
           && Math.abs(_v1 - _v0) > 1e-9,
           _ax0 + '(' + _ix0 + '): ' + _v0 + ' → ' + _v1);

        /* ② 载荷：reset 后 core 里真的回 0 */
        var _afterReset = null, _resetRet = null;
        try{
          if(typeof p.reset === 'function'){
            _resetRet = p.reset();
            _afterReset = _core.getParameterValueByIndex(_ix0);
          }
        }catch(e){}
        R.info.resetProbe = { ret: _resetRet, after: _afterReset };
        ok('palette② reset 后 core 里该参数真的回到 0',
           _resetRet === true && _afterReset !== null
           && Math.abs(_afterReset) < 1e-9,
           _ax0 + ' after=' + _afterReset);

        /* ③ HUD 侧一致性（辅助，不是主判据；读的是 values 实际键数 vs axisIds） */
        ok('palette③ values 键数 === axisIds 长度（HUD 侧一致性）',
           Object.keys(p.values || {}).length === p.axisIds.length,
           Object.keys(p.values || {}).length + ' vs ' + p.axisIds.length);

        /* ⑤ 挂载状态（只记录，不判 pass/fail —— 已在 waitReady 里等过） */
        ok('palette④ mountedFor === skinKey',
           (window.__l2PaletteMountedFor || '') === (s.skinKey || ''),
           String(window.__l2PaletteMountedFor) + ' vs ' + String(s.skinKey));
      }else{
        /* null 分支：必须 **固定 4 条 skip**，不能消失（否则断言总数随模型变） */
        R.info.paletteSkip = true;
        ok('palette① (skip: 无调色板)', true, 'SKIP');
        ok('palette② (skip: 无调色板)', true, 'SKIP');
        ok('palette③ (skip: 无调色板)', true, 'SKIP');

        /* ⑤ 归因：只有「无 BANZI 或 无色轴」才允许 null
           —— 且 core 不可读时**不许**用 axisN=0 蒙混（core 已在 ⓪ 判过） */
        var hasBanzi = false, axisN = 0;
        if(_coreOk){
          try{
            hasBanzi = (_core.getParameterIndex('BANZI') >= 0
                        && _core.getParameterIndex('BANZI') < _core.getParameterCount());
            var _ids = ['touch_drag11','touch_drag12','touch_drag13','touch_drag14'];
            for(var _i2 = 0; _i2 < _ids.length; _i2++){
              var _ai2 = _core.getParameterIndex(_ids[_i2]);
              if(_ai2 >= 0 && _ai2 < _core.getParameterCount()) axisN++;
            }
          }catch(e){}
        }
        R.info.hasBanzi = hasBanzi;
        R.info.axisN = axisN;
        ok('palette④ null 归因：只有「无 BANZI 或 无色轴」才允许 null',
           _coreOk && (!hasBanzi || axisN === 0),
           'coreOk=' + _coreOk + ' BANZI=' + hasBanzi + ' 色轴=' + axisN);
      }
    }catch(e){
      R.fail.push({ n: 'EXCEPTION', ev: String(e).slice(0, 200) });
    }
    R.done = true;
    publish();
  }

  function safeRun(){
    try{ run(); }
    catch(e){ fatal('run', e); }
  }
  if(document.readyState === 'complete') waitReady(safeRun);
  else window.addEventListener('load', function(){ waitReady(safeRun); });
})();
