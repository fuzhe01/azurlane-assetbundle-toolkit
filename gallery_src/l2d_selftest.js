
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
            if(cc && cc.getParameterIndex){
              hasBanzi = cc.getParameterIndex('BANZI') >= 0;
              var an = ['touch_drag11','touch_drag12','touch_drag13','touch_drag14'];
              for(var k2 = 0; k2 < an.length; k2++){
                if(cc.getParameterIndex(an[k2]) >= 0) axisN++;
              }
            }
          }catch(e){}
          R.info.preAxisN = axisN;
          R.info.preHasBanzi = hasBanzi;

          var needPalette = (axisN > 0 && hasBanzi);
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
      var p = s.palette;
      if(p){
        R.info.axes = p.axes;
        ok('palette① axes === axisIds 长度',
           p.axes === (p.axisIds || []).length,
           'axes=' + p.axes + ' ids=' + (p.axisIds || []).length);
        ok('palette② count === values 键数',
           p.count === Object.keys(p.values || {}).length, 'count=' + p.count);
        ok('palette③ form="full"', p.form === 'full', p.form);
      }else{
        /* 归因：必须同时查 BANZI 与色轴
           （audit-carry-split 指出：只看色轴会误判——
             aerbien_3 有色轴但无 BANZI，设计上就永不挂载） */
        var core = m.internalModel && m.internalModel.coreModel;
        var hasBanzi = false, axisN = 0;
        try{
          if(core && core.getParameterIndex){
            hasBanzi = core.getParameterIndex('BANZI') >= 0;
            var ids = ['touch_drag11','touch_drag12','touch_drag13','touch_drag14'];
            for(var i = 0; i < ids.length; i++){
              if(core.getParameterIndex(ids[i]) >= 0) axisN++;
            }
          }
        }catch(e){}
        R.info.hasBanzi = hasBanzi;
        R.info.axisN = axisN;
        ok('palette④ null 归因：只有「无 BANZI 或 无色轴」才允许 null',
           (!hasBanzi || axisN === 0),
           'BANZI=' + hasBanzi + ' 色轴=' + axisN);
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
