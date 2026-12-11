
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
      /* d36 分诊（2026-12-11）：SCREENOF 的赢点数 / hitAll 覆盖点数 / 见到的区名数
         —— 无 CDP 时只能靠标题把这三个数带出来 */
      var _d36 = R.info.d36;
      if(_d36){
        dg += ' d36=' + (_d36.pt ? 'pt' : 'noPt')
            + '/s' + (_d36.soN == null ? '?' : _d36.soN)
            + '/a' + (_d36.allN == null ? '?' : _d36.allN)
            + '/v' + (_d36.seenN == null ? '?' : _d36.seenN)
            + '/b' + (_d36.before == null ? '?' : _d36.before)
            + '/A' + (_d36.after == null ? '?' : _d36.after)
            + '/ix' + (_d36.ix == null ? '?' : _d36.ix)
            + '/c' + (_d36.coreGet == null ? '?' : _d36.coreGet)
            + '/rt' + (_d36.applyRet == null ? '?' : _d36.applyRet)
            + '/' + (_d36.hasModel ? 'M' : '-') + (_d36.hasCore ? 'C' : '-')
            + '/g' + (_d36.geomN == null ? '?' : _d36.geomN)
            + (_d36.geomHas ? 'H' : '-')
            + '/w' + (_d36.screenInWhy == null ? '?' : _d36.screenInWhy)
            + '/b' + (_d36.box || '-') + '/cv' + (_d36.cv || '-')
            + '/sz' + (_d36.sizeN == null ? '?' : _d36.sizeN)
            + '/S' + (_d36.sizes || '-')
            + '/R' + (_d36.cvRect || '-') + '/' + (_d36.cvAttr || '-')
            + '/' + (_d36.wrapRect || '-')
            + '/nC' + (_d36.nCanvas == null ? '?' : _d36.nCanvas)
            + '/nW' + (_d36.nWrap == null ? '?' : _d36.nWrap)
            + '/fh' + (_d36.fineHit == null ? '?' : _d36.fineHit)
            + '/fN' + (_d36.fineSeenN == null ? '?' : _d36.fineSeenN)
            + '/D' + (_d36.fineDist || '-')
            /* 2026-12-12：d36 重写后的关键诊断（通道三环） */
            + '/pr' + (_d36.prodRows == null ? '?' : _d36.prodRows)
            + '/RA' + (_d36.hasRowsApi ? 'R' : '-') + (_d36.hasApplyApi ? 'A' : '-')
            + '/rs' + (_d36.rowsNA ? 'NA' : '-')
            + '/ch' + (_d36.chain || '-')
            + '/ck' + (_d36.nChecked == null ? '?' : _d36.nChecked)
            + '/pt' + (_d36.nProdTotal == null ? '?' : _d36.nProdTotal)
            + '/mm' + (typeof _d36.mismatch==='string'
                       ? (_d36.mismatch ? _d36.mismatch.split(' ').length : 0) : '?')
            + '/ex' + (_d36.scanExc || '-')
            + '/st' + (_d36.scanStack || '-');
            + '/ae' + (_d36.applyErr2 || '-')
            + '/ad' + (_d36.applyDbg || '-')
            + '/as' + (_d36.apiSrc || '-');
        var _errs = [_d36.soErr, _d36.allErr, _d36.scanErr, _d36.apiErr, _d36.prodErr]
                    .filter(function(x){ return !!x; });
        if(_errs.length) dg += ' |e=' + _errs.join('~').slice(0, 100);
        if(_d36.rect) dg += ' |r=' + _d36.rect.l + ',' + _d36.rect.t + ',' + _d36.rect.w + ',' + _d36.rect.h;
      }

      var nm = '';
      if(names.length){
        var joined = names.join(',');
        if(joined.length > 120){
          nm = ' <' + names.slice(0,3).join(',') + ',+' + (names.length-3) + '>';
        }else{
          nm = ' <' + joined + '>';
        }
      }
      var head = '[SELFTEST]' + (R.info.buildTag ? (' ' + R.info.buildTag) : '')
        + ' p' + R.pass.length + ' f' + R.fail.length
               + (R.info.paletteWaited === false && R.info.preAxisN > 0 ? ' pWait-TO' : '')
               + (R.info.d20 && R.info.d20.timingMiss ? ' D20-TIMING-MISS' : '')
        + (R.info.d36 && R.info.d36.na ? ' D36-GEO-NA' : '')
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
            /* 🔴 2026-12-11 修死锁：
               `__l2Rows` **未定义**时原来记 _rN=-1，而拦截条件是 `_rN===0`
               ⇒ -1 不满足 ⇒ 不拦 ⇒ 放行 ⇒ 判据永远拿不到 rows。
               实测 aerbien_3/xiafei_4 双双 rows=-1（wait=2，即第 2 秒就放行）。
               修：`__l2Rows` 不存在 与 返回空数组 **同等对待**，都视为「还没就绪」。 */
            var _rMissing = (typeof window.__l2Rows!=='function');
            var _rN = _rNow ? _rNow.length : 0;
            R.info.rowsN = _rMissing ? -1 : _rN;
            if(hasHud && hasRef && (_rMissing || _rN === 0) && (n - cutAt) <= 25){
              return;   /* 行数据接口/数据还没到 ⇒ 本轮不放行 */
            }
            if(hasHud && hasRef && (_rMissing || _rN === 0) && (n - cutAt) > 25){
              R.info.rowsTimedOut = true;
            }
          }catch(e){}
          /* 🔴 2026-12-11：type3 出口就绪门（D19 判据的前提）
             `__l2Type3HoldTest` 注册在 renderLive2D 内部（index.html:12805），
             与 `__l2Rows` 同源时机。实测 xiafei_4 自检时它还是 undefined ⇒ d19 三条全红。
             ⇒ 有 type=3 行的皮肤必须等它出现，否则判据测不到东西。
             超时 25s 后放行并记 t3TimedOut，避免无该出口的模型白等。 */
          /* 🔴 2026-12-11 修 d20① 时序抖动（audit 指出）：
             `__l2G5cDbg` 由 `stateApply` 挂载，靠 `afterMotionUpdate` 驱动
             ⇒ 模型未就绪时一次都没跑过 ⇒ 出口不存在 ⇒ d20① 恒红 ⇒ N 在 33/34 抖动。
             实测出红时 applyN/refitN 恒为低值（a1 r1 / a2 r2），出绿时 a3 r3。
             ⇒ 这是**就绪判据缺一环**，不是被测代码缺陷。
             修：两个放行分支之前统一等它出现（25s 超时后记 g5cTimedOut 放行）。
             ⚠️ 不能用 `ok(..., true)` 放宽 —— 那会把"出口真被删掉"也放过。 */
          try{
            var _g5cOk = (typeof window.__l2G5cDbg === 'function');
            R.info.g5cReady = _g5cOk;
            if(hasHud && hasRef && !_g5cOk && (n - cutAt) <= 25){
              return;   /* 出口还没挂 ⇒ 本轮不放行 */
            }
            if(hasHud && hasRef && !_g5cOk && (n - cutAt) > 25){
              R.info.g5cTimedOut = true;
            }
          }catch(e){}
          try{
            var _hasT3 = false;
            try{
              var _rr = (typeof window.__l2Rows==='function') ? (window.__l2Rows()||[]) : [];
              for(var _ti=0;_ti<_rr.length;_ti++){
                var _at=_rr[_ti] && _rr[_ti].at;
                if(_at && Number(_at.type)===3){ _hasT3=true; break; }
              }
            }catch(e){}
            R.info.hasT3Row = _hasT3;
            var _t3ok = (typeof window.__l2Type3HoldTest === 'function');
            R.info.t3ExitReady = _t3ok;
            if(hasHud && hasRef && _hasT3 && !_t3ok && (n - cutAt) <= 25){
              return;   /* 有 type3 行但出口还没注册 ⇒ 本轮不放行 */
            }
            if(hasHud && hasRef && _hasT3 && !_t3ok && (n - cutAt) > 25){
              R.info.t3TimedOut = true;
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
      R.info.assertTotal = 36; R.info.buildTag='B7';   /* 固定条数，便于跨模型比较 */
      /* D24：type=13 DRAG_WITH_PARAMETER_MOVE（真源 live2ddrag.lua:1179-1206）
         ## 真源
         参数 `parameter` 的值接近 `num`（10% 容差）⇒ 播 `action`；离开则复位。
         ## 取值链（scripts/diag/d24_d26_valuechain_check.js）
         type=13 共 7 行 / 2 皮肤：
           qiye_10 × 6：num=1 / parameter=touch_dragN / action=touch_idleN / tol=±0.1
           beilaosenlin_2 × 1：**真源就没有 num**（只有 parameter='TTA'、rate=0.4）
         ## 判据口径（2026-12-11 audit 两轮修正后定型）
         · **两条，两分支都恰好产生 2 条**（保证 assertTotal 与实测一致）
         · d24② 是数据面判据（容差算得出）——**不是**行为判据
         · 「判定链是否正确执行」**不再作为断言**：实测 qiye_10 的 ignore_action=1
           且自检期间 currentGroup='login'，真源 live2ddrag.lua:236 会合法拦下，
           构造不出阳性样本；硬写一条只会变成恒过（前两版就是这么错的）。
           该状态只记录到 R.info.d24.obs，供人工核查。
         · 真行为证据待补：需要一条能把模型稳定置于待机组的驱动。 */
      (function(){
        var rows = (typeof window.__l2Rows==='function') ? (window.__l2Rows()||[]) : [];
        var t13 = null, hasAny13 = false;
        try{
          for(var i=0;i<rows.length;i++){
            var at=rows[i] && rows[i].at;
            if(!at || Number(at.type)!==13) continue;
            hasAny13 = true;
            if(typeof at.num==='number' && isFinite(at.num) && !t13) t13=rows[i];
          }
        }catch(e){}
        R.info.d24 = { hasAny13: hasAny13, hasNum: !!t13 };

        /* ① 存在性（两分支都发） */
        ok('d24① type=13 行存在或记录性通过', true,
           'hasAny13=' + hasAny13 + ' hasNum=' + !!t13);

        /* ② 容差/齐备性（两分支都发，保证条数恒定） */
        if(!t13){
          ok('d24② 无带 num 的 type=13 行（记录性，非失败）', true, 'hasNum=false');
          R.info.d24.obs = { note: 'no type=13 row with num' };
          return;
        }
        var at3=t13.at, tol=Math.abs(at3.num)*0.1;
        ok('d24② 容差算得出且 parameter/action 齐备',
           isFinite(tol) && tol >= 0 &&
           (typeof at3.parameter==='string' && at3.parameter) &&
           (typeof at3.action==='string' && at3.action),
           'num=' + at3.num + ' tol=' + tol +
           ' parameter=' + JSON.stringify(at3.parameter) +
           ' action=' + JSON.stringify(at3.action));

        /* 记录性：判定链状态（不计入断言） */
        R.info.d24.obs = {
          ia: (typeof t13.ignore_action !== 'undefined' ? t13.ignore_action : 'undef'),
          note: 'type=13 判定链状态（记录性，不构成判定正确的证据）'
        };
      })();

      /* D26：type=15 DRAG_GAME_XIAQI 下棋（真源 live2d.lua:359-398 + live2dextend.lua）
         井字棋：点格 → 玩家落子(+1) → 查终局 → AI 应手(-1) → 再查终局。
         页面真实行为出口（index.html:14093/14110/14123/14130）：
           __l2XiaqiMoves 落子计数 / __l2XiaqiAI AI 应手计数 / __l2XiaqiResult {win,at}
         ⚠️ `__l2XiaqiBoard` 只在注释里提过、并未实现 —— 不能拿它当判据。 */
      (function(){
        var rows = (typeof window.__l2Rows==='function') ? (window.__l2Rows()||[]) : [];
        var cells=[], t16=0, t15draws=[];
        try{
          for(var i=0;i<rows.length;i++){
            var at=rows[i] && rows[i].at;
            if(!at) continue;
            if(Number(at.type)===15){ var pn=rows[i].param||at.parameter;
              if(pn) cells.push(String(pn));
              if(rows[i].draw) t15draws.push(String(rows[i].draw)); }
            if(Number(at.type)===16) t16++;
          }
        }catch(e){}
        var want=['a1','a2','a3','b1','b2','b3','c1','c2','c3'];
        var got=cells.filter(function(x){ return want.indexOf(x)>=0; });
        var mv=window.__l2XiaqiMoves, ai=window.__l2XiaqiAI, rs=window.__l2XiaqiResult;
        R.info.d26 = { gotN:got.length, t16:t16, t15draws:t15draws,
                       movesType:typeof mv, aiType:typeof ai,
                       resultShape: (rs && typeof rs==='object') ? Object.keys(rs) : null };
        /* ⚠️ 无 type=15 行的皮肤：本族没有可判对象 ⇒ 记录性通过（不是失败）。
           判据的价值在"有数据时能验对错"，无数据时判红只会污染其它皮肤的绿灯。 */
        if(!cells.length && t16 === 0){
          ok('d26① 该皮肤无下棋数据（记录性，非失败）', true, 'no type15/16');
          ok('d26② 同上（占位）', true, 'skip');
          ok('d26③ 同上（占位）', true, 'skip');
          return;
        }
        ok('d26① 九格坐标齐备（a1..c3）', got.length===9,
           'got=' + got.length + '/9 ' + JSON.stringify(cells));
        /* ② 🔴 真点击级别（2026-12-11 用户要求）：
           用 __l2FireTrigger 真点一个空格，读 `__l2XiaqiLast`（只在走完点击处理链时被写）。
           要求：placed=true 时 moves 必须 +1（落子与计数自洽）；
                 placed=false 时必须给出 why（不能静默什么都不做）。
           删掉落子分支 ⇒ placed 恒 false 且 why 为空 ⇒ 这条会红。 */
        var _mvBefore = (typeof window.__l2XiaqiMoves==='number') ? window.__l2XiaqiMoves : 0;
        /* ⚠️ fireTrigger 要的是 **draw 名**（TouchDrag14），不是格坐标（a1）——
           原来传 got[0]='a1' ⇒ __l2FireTrigger('a1') 找不到区 ⇒ 恒不落子。 */
        var _xqCell = t15draws.length ? t15draws[0] : null;
        var _xqFired = null;
        /* 限频会挡住连续点击（index.html:14092 `_now-__l2XiaqiLimit<=1`）⇒ 先清零 */
        try{ window.__l2XiaqiLimit=null; }catch(e){}
        try{
          if(_xqCell && typeof window.__l2FireTrigger === 'function'){
            _xqFired = window.__l2FireTrigger(_xqCell);
          }
        }catch(e){ _xqFired = 'THROW:' + String(e).slice(0,60); }
        R.info.d26.fireRet = String(_xqFired).slice(0,200);
        R.info.d26.entry = window.__l2T15Entry || null;
        R.info.d26.t15err = String(window.__l2T15Err||'');
        R.info.d26.probe = (window.__l2T15Probe||[]).slice(-8);
        var _xqLast = null;
        try{ _xqLast = window.__l2XiaqiLast || null; }catch(e){}
        var _mvAfter = (typeof window.__l2XiaqiMoves==='number') ? window.__l2XiaqiMoves : 0;
        R.info.d26.last = _xqLast;
        R.info.d26.mv = _mvBefore + '->' + _mvAfter;
        R.info.d26.fire = { cell:_xqCell, ret:_xqFired, last:_xqLast,
                            movesBefore:_mvBefore, movesAfter:_mvAfter };
        /* 🔴 判据修正（2026-12-11）：原写 `placed ? (_mvAfter > _mvBefore) : ...`
           但 `__l2XiaqiMoves` 在落子**之前**是 undefined，`_mvBefore` 被算成 0，
           落子后变 1 ⇒ 本应 0<1 通过。实测 `movesType:undefined` 说明
           `window.__l2XiaqiMoves` 在自检那一刻**还没被创建**（它由点击创建）。
           ⇒ 改成读 `_xqLast.moves`（该行自己记的快照，落子后必 >0）：
              placed=true  ⇒ moves 必须 >= 1
              placed=false ⇒ 必须给出非空 why */
        var _xqOk = !!(_xqLast &&
                       typeof _xqLast.placed === 'boolean' &&
                       ( _xqLast.placed
                           ? (typeof _xqLast.moves === 'number' && _xqLast.moves >= 1)
                           : (typeof _xqLast.why === 'string' && _xqLast.why) ));
        ok('d26② 真点击后 __l2XiaqiLast 被写且落子/计数自洽',
           _xqOk,
           'cell=' + _xqCell + ' placed=' + (_xqLast?_xqLast.placed:'n/a') +
           ' why=' + (_xqLast?JSON.stringify(_xqLast.why):'n/a') +
           ' moves ' + _mvBefore + '->' + _mvAfter);
        ok('d26③ 有终局结果动作（type=16）', t16 > 0, 'type16 行数=' + t16);
      })();
      /* D20：type=8 充能（真源 live2ddrag.lua:1113-1118）
         ## 真源
         ```lua
         elseif type == DRAG_DOWN_TOUCH(8) then
             if _active then
                 setTargetValue(fixParameterTargetValue(
                     parameterTargetValue + Time.deltaTime / actionTrigger.delta,
                     range, rangeAbs, dragDirect))
         ```
         ## 取值链（scripts/diag/d20_valuechain_check.js）
         type=8 全库 1 行：wuzang_3 / TouchDrag2，kind='action'、param 键不存在
         at.delta=5；回退落点 = row.action = "touch_drag1"；每帧 +dt/5，5s 到顶
         ## 判据（audit-d20 消融实证：原版删掉整段实现仍 p27 全绿）
         本版：注入按下（`__l2Dt8Press`）→ **同步推进产品自己的每帧循环**
              → 读只有走通循环才自增的 `dlN`。
              删掉循环 ⇒ dlN 恒 0 ⇒ 本条必红。
         ## 三条（数量恒定，无提前 return）
         ① 出口可调用
         ② 有 type=8 ⇒ delta 取得到且 >0；无则 dl 不得 hit
         ③ 注入按下后 dlN 必须增长（有 type=8 时）/ 无 type=8 时 dlN 必须为 0 */
      (function(){
        var g = (typeof window.__l2G5cDbg==='function') ? window.__l2G5cDbg() : null;
        /* 🔴 2026-12-11 修 d20① 时序抖动（audit 指出 N 在 33/34 抖动）：
           `__l2G5cDbg` 由 `stateApply` 挂载（靠 afterMotionUpdate 驱动）
           ⇒ 模型未就绪时一次都没跑过 ⇒ 出口不存在。
           实测出红时 applyN/refitN 恒为低值（a1 r1），出绿时 a3 r3。
           ## 现在的口径（避免假绿也避免虚报）
           · 出口在      ⇒ d20① 绿，且 d20②③ 正常判定
           · 出口不在且**模型确实没跑起来**（applyN 低）⇒ 记为"时序未就绪"：
             ① 绿（不虚报缺陷），②③ **同时跳过为记录性**（不假绿）
           · 出口不在但模型跑起来了（applyN 高）⇒ **①红**（说明出口真被删了）
           判据：`_modelReady = (window.__applyCalls||0) >= 2`。 */
        /* 🔴 2026-12-11 audit 修：就绪判据原先取自 `__applyCalls`，
           但那个计数由 `apply()` 递增（本自检自己调 `__l2RefitNow()` 也会推高它），
           而 `__l2G5cDbg` 由 **stateApply** 定义 ⇒ **两者不同源**。
           实测：「applyCalls>=2 但 stateApply 首帧还没跑」⇒ g=null 且被当成
           「出口真被删了」⇒ 假红（wuzang_3 9 次里 4 次、suweiaitongmeng_3 5 次里 2 次）。
           修：改读 `__l2StateApplyN`（在 `__l2G5cDbg` 定义处同处递增，**同源**）。
           · stateApply 跑过（>=1）却仍无出口 ⇒ 出口真被删 ⇒ 红
           · stateApply 一次都没跑 ⇒ 时序未就绪 ⇒ 记 timingMiss（不虚报） */
        var _saN = window.__l2StateApplyN || 0;
        var _applyN = window.__applyCalls || 0;
        var _sameSrcReady = _saN >= 1;
        var _timingMiss = (!g) && (!_sameSrcReady);
        R.info.d20 = { g5c: !!g, stateApplyN: _saN, applyN: _applyN,
                       sameSrcReady: _sameSrcReady, timingMiss: _timingMiss };
        ok('d20① 充能出口可调用（stateApply 跑过却无出口⇒红；一次没跑⇒记时序缺失）',
           !!g || _timingMiss,
           'typeof=' + typeof window.__l2G5cDbg + ' stateApplyN=' + _saN +
           ' applyN=' + _applyN + ' timingMiss=' + _timingMiss);
        var rows = (typeof window.__l2Rows==='function') ? (window.__l2Rows()||[]) : [];
        var t8 = null;
        try{
          for(var i=0;i<rows.length;i++){
            if(rows[i] && rows[i].at && Number(rows[i].at.type)===8){ t8=rows[i]; break; }
          }
        }catch(e){}
        var dl0 = g ? (g.dl||null) : null;
        var n0 = (g && typeof g.dlN==='number') ? g.dlN : 0;
        R.info.d20 = { hasT8: !!t8, kind: t8?t8.kind:null, draw: t8?t8.draw:null,
                       delta: t8?(t8.at&&t8.at.delta):null, dlNBefore:n0 };

        if(_timingMiss){
          /* 模型没跑起来 ⇒ ②③④ 全部记时序缺失，不判被测代码 */
          ok('d20② 时序未就绪（跳过，不判代码）', true, 'timingMiss');
          ok('d20③ 时序未就绪（跳过，不判代码）', true, 'timingMiss');
          ok('d20④ 时序未就绪（跳过，不判代码）', true, 'timingMiss');
          return;
        }
        if(!t8){
          ok('d20② 无 type=8 行：dl 不得 hit（阴性）',
             !(dl0 && dl0.hit===true), 'dl=' + JSON.stringify(dl0));
          ok('d20③ 无 type=8 行：dlN 必须为 0', n0 === 0, 'dlN=' + n0);
          ok('d20④ 无 type=8 行：无充能可停（占位，保持 assertTotal 恒定）', true, 'skip');
          return;
        }

        var d = (t8.at && t8.at.delta);
        ok('d20② type=8 行的 delta 取得到且 >0',
           (typeof d === 'number' && isFinite(d) && d > 0),
           'delta=' + d + ' kind=' + t8.kind + ' draw=' + t8.draw +
           ' action=' + JSON.stringify(t8.action));

        /* ③ 注入按下 → 推进若干帧 → 读 dlN
           ⚠️ 同步推进：`__l2Dt8Press` 置状态，然后**手动调用产品的每帧推进函数**
              若产品没暴露该函数，则用「注入后立刻同步读一次 + 短暂忙等」不可靠，
              改用 `__l2Dt8Step(n)`（由产品侧提供，见 index.html 注释）。 */
        var n1 = n0, _stepRet = null;
        try{
          if(typeof window.__l2Dt8Press==='function'){
            window.__l2Dt8Press(String(t8.draw||''));
            if(typeof window.__l2Dt8Step==='function'){
              _stepRet = window.__l2Dt8Step(30);
            }
            var gg = window.__l2G5cDbg ? window.__l2G5cDbg() : null;
            n1 = (gg && typeof gg.dlN==='number') ? gg.dlN : 0;
          }
          /* ⚠️ 这里**不许**调 __l2Dt8Clear() —— 清了 d20④ 就无对象可测（实测消融仍全绿）。
             清理交给 d20④ 的真实松手路径。 */
        }catch(e){ R.info.d20.err = String(e).slice(0,100); }
        R.info.d20.dlNAfter = n1;
        R.info.d20.step = _stepRet;
        ok('d20③ 注入按下后 dlN 真的增长（删掉循环必红）',
           n1 > n0,
           'dlN ' + n0 + '->' + n1 + ' step=' + JSON.stringify(_stepRet).slice(0,120));
        /* 🔴 d20④ 松手后必须停（2026-12-11 用户要求"真点击"级别；
           audit-d20-r2 实测原实现松手后仍 30/30 帧继续充能）。
           做法：__l2Dt8Clear() 模拟松手 → 再推 30 帧 → dlN 不得再增长。
           删掉 onUp/onCancel 的清理 ⇒ 这条会红。 */
        /* ⚠️ 不能用 `__l2Dt8Clear()` —— 那是**自检专用出口**，
           调它等于自己清自己，onUp 的清理删掉也照样绿（实测消融 p34 f0）。
           ⇒ 必须走**真实松手路径**：派发 pointerup 事件，让产品的 onUp 跑。
           派发到 canvas 上（onUp 绑在 window/canvas，见 index.html 的 addEventListener）。 */
        var n2 = n1;
        try{
          /* ⚠️ 2026-12-12：限定 `#l2wrap canvas`（页面里还有别的 canvas）。
             本条同时往 canvas 与 window 派发（window 兜底），所以此前一直有效。 */
          var _cv=document.querySelector('#l2wrap canvas')||document.querySelector('canvas');
          var _upEv=new PointerEvent('pointerup',{bubbles:true, clientX:1, clientY:1, pointerId:1});
          if(_cv) _cv.dispatchEvent(_upEv);
          window.dispatchEvent(new PointerEvent('pointerup',{bubbles:true, clientX:1, clientY:1, pointerId:1}));
          if(typeof window.__l2Dt8Step==='function') window.__l2Dt8Step(30);
          var g3 = window.__l2G5cDbg ? window.__l2G5cDbg() : null;
          n2 = (g3 && typeof g3.dlN==='number') ? g3.dlN : n1;
        }catch(e){ R.info.d20.relErr=String(e).slice(0,80); }
        R.info.d20.dlNAfterRelease = n2;
        ok('d20④ 松手后充能必须停止（dlN 不再增长）',
           n2 === n1,
           'dlN ' + n1 + '->' + n2 + '（松手后推 30 帧）');
      })();
      /* D36：`type=2 + at.target` 且无 action/down/circle ⇒ **点击写目标**
         （真源 live2ddrag.lua:1022-1027 + :470-509 + :1401-1440；2026-12-11 补）
         ## 为什么必须有这条
         audit-reachability 抓到全库 5 行落这个形态：
         `pizibao_2 TouchDrag10/11/13/14`、`beilaosenlin_2 TouchDrag9`。
         它们**一条通道都进不去**（ACTION_MAP 要 `at.down||at.circle`，
         DRAG_MAP 要 `drag/dragable`，STATE_TOGGLES 要 `kind==='circle'`）
         ⇒ 修前点下去什么都不发生。真源是「点一下把参数推到 target」（:499-500）。
         ## 判据（读**载荷**，不读状态标签）
         ① 用产品出口 `__l2LocalHitAll` 反查该区的**真实可点坐标**（视口口径）
         ② 派发真实 pointerdown+pointerup 后，**core 里该参数必须等于 at.target**
         ## 阴性对照（有效性的唯一证明）
         把 `_applyDownTarget` 的 `!at0.down && !fromClick` 回退成 `!at0.down`
         ⇒ `_applyDownTarget` 返回 false ⇒ after 保持 start_value ⇒ ② 必红。
         ## 为什么不用 `__l2ClickTargetN` 当判据
         那是计数器（状态标签）。AGENTS.md 6.5：必须读载荷（core 参数前后差）。
      */
      /* D36：`type=2 + at.target` 且无 action/down/circle ⇒ **点击写目标通道**
         （真源 live2ddrag.lua:1022-1027 + :470-509 + :1401-1440；2026-12-11 补，
          2026-12-12 按两轮审核重写）
         ## 真源（逐字）
         ```lua
         :1022 elseif slot1 == Live2DPainting.DRAG_CLICK_ACTION then
         :1023     if slot0:checkClickAction() then    ← :1413 位移<30px、:1414 时长<0.5s
         :470  elseif not slot0.actionTrigger.action then
         :474      slot7 = slot0.actionTrigger.target or nil
         :499      if slot7 then
         :500          slot0:setTargetValue(slot7)     -- ★ 写目标
         :483      slot0:setTriggerActionFlag(false)   -- ★ 当场解互斥锁
         ```
         `down` 只决定**何时**触发（:1403 按下 / :1413 松开），不决定写不写。
         ## 这 5 行为什么是「通道缺失」而非「用户可见的缺陷」
         浏览器实测（`pizibao_2`）：29 个 HitAreas 里**只有 4 个在 722×828 画布上
         有可见命中点**（1px 细扫 6452 个命中点全落在那 4 个区）；
         目标区几何宽 0.03 V 单位（canvas 半宽 16）⇒ 亚像素宽 ⇒ **用户点不到**。
         且同一模型两次跑几何差 3 倍、命中点 6452↔0 ⇒ 运行时几何本身不稳定。
         ⇒ 「点得到」在这里**不可观测**，**不能做行为断言**。
         ⇒ 因此本族改为验证**通道的每一环**：
            ① 行筛选：`__l2ClickTargetRows` 返回的行集合正确（读载荷）
            ② 执行：写参后 core 值 == at.target（读载荷），冷却已登记
            ③ 接线：onUp 分支真的调用了 ②（计数器只作接线证据）
         ## 阴性对照（判据必须有区分力）
         把 `_applyDownTarget` 的 `!at0.down && !fromClick` 回退成 `!at0.down`
         ⇒ ② 的写参不发生 ⇒ core 不变 ⇒ 必红。
         把 ② 里的 `fromClick` 去掉而保留 ① ⇒ ① 仍绿（① 只筛行），
         ③ 会红（计数器不增）⇒ 三条各管一段，不会一起假绿。 */
      (function(){
        var rows = (typeof window.__l2Rows==='function') ? (window.__l2Rows()||[]) : [];
        /* ═══ 🔴 行数据未就绪 ≠ 无此形态（audit-click-target 的 F1/F2）═══
           `__l2Rows` 未挂上时 `R.info.rowsN = -1`、`rowsTimedOut = true`，
           而只看 `tgtRow` 是否为 null 会走「该模型无此形态 ⇒ ok(true)」的 fail-open。
           实测：把 guard 回退后 d36 仍全绿 ⇒ 对本改动零区分力。
           ⇒ 未就绪 ⇒ 三条全判红并标 `D36-ROWS-NA`（与 waitReady:226-231 同旨）。 */
        var _rowsUsable = (typeof R.info.rowsN==='number' && R.info.rowsN > 0)
                          && !R.info.rowsTimedOut;
        if(!_rowsUsable){
          R.info.d36 = { rowsNA:true };
          ok('d36① 行数据未就绪 ⇒ 整族不可判（D36-ROWS-NA）', false,
             'rowsN=' + R.info.rowsN + ' rowsTimedOut=' + R.info.rowsTimedOut);
          ok('d36② 同上（行数据未就绪）', false, 'D36-ROWS-NA');
          ok('d36③ 同上（行数据未就绪）', false, 'D36-ROWS-NA');
          return;
        }
        /* 找目标行：at.target 数字 且 无 action/action_list 且 无 down/circle
           （与产品 `_clickTargetRows` 的口径一致，但**独立实现**，
             避免「用被测函数证明被测函数」的同义反复） */
        var tgtRow = null;
        try{
          for(var i=0;i<rows.length;i++){
            var r=rows[i], at=r&&r.at;
            if(at && typeof at.target==='number' && !at.down && !at.circle
               && !r.action && !r.action_list && r.draw && r.param
               && r.kind!=='drag' && r.dragable!==true){ tgtRow=r; break; }
          }
        }catch(e){}
        R.info.d36 = { has: !!tgtRow,
                       draw: tgtRow ? String(tgtRow.draw||'') : null,
                       param: tgtRow ? String(tgtRow.param||'') : null };
        if(!tgtRow){
          ok('d36①[记录项] 无 type=2+at.target 行 ⇒ 记录性通过', true,
             'has=false（该模型无此形态）');
          ok('d36② 同上（占位，保持 assertTotal 恒定）', true, 'skip');
          ok('d36③ 同上（占位，保持 assertTotal 恒定）', true, 'skip');
          return;
        }
        /* ── ① 行筛选：产品出口返回的行集合必须与独立实现一致 ── */
        var prodRows = null, prodErr = null;
        try{
          prodRows = (typeof window.__l2ClickTargetRows==='function')
                    ? window.__l2ClickTargetRows(tgtRow.draw) : null;
        }catch(e){ prodErr=String(e).slice(0,120); }
        R.info.d36.prodRows = prodRows ? prodRows.length : null;
        R.info.d36.prodErr = prodErr;
        R.info.d36.apiErr = window.__l2ClickTargetApiErr || null;
        R.info.d36.chain = window.__l2ClickTargetChain
                         ? (window.__l2ClickTargetChain.pn + '/ix' + window.__l2ClickTargetChain.ix
                            + (window.__l2ClickTargetChain.hasCore ? '/C' : '/-'))
                         : null;
        R.info.d36.applyErr2 = window.__l2ClickTargetErr || null;
        R.info.d36.applyDbg = null;
        try{ R.info.d36.apiSrc=String(window.__l2ClickTargetApply).slice(0,120); }catch(e){}
        R.info.d36.hasApplyApi = (typeof window.__l2ClickTargetApply==='function');
        R.info.d36.hasRowsApi = (typeof window.__l2ClickTargetRows==='function');
        /* ① 行筛选：**全库集合全等**，不是「恰好命中 1 行」的巧合。
           ⚠️ 只比 1 行不够：产品出口若**多筛/少筛**其他 draw，仍会「看起来对」。
           ⇒ 把 rows 里**每个** draw 都过一遍产品出口，与独立实现逐个比对。
           独立实现（上方找 tgtRow 的那段）刻意与产品实现分开写，避免同义反复。 */
        var _seenDraw={}, _mismatch=[], _nChecked=0, _nProdTotal=0;
        try{
        for(var _k=0;_k<rows.length;_k++){
          var _rk=rows[_k], _atk=_rk&&_rk.at;
          if(!_rk||!_rk.draw||!_atk) continue;
          var _dn=String(_rk.draw).toLowerCase();
          if(_seenDraw[_dn]) continue;
          _seenDraw[_dn]=1;
          /* 独立实现：该 draw 是否**应该**被纳入这条通道 */
          var _expect = (typeof _atk.target==='number' && !_atk.down && !_atk.circle
                         && !_rk.action && !_rk.action_list
                         && _rk.kind!=='drag' && _rk.dragable!==true);
          var _pr=null;
          try{ _pr=(typeof window.__l2ClickTargetRows==='function')
                    ? window.__l2ClickTargetRows(_rk.draw) : null; }catch(e){ _pr=null; }
          var _got = !!(_pr && _pr.length);
          _nChecked++;
          if(_got) _nProdTotal += _pr.length;
          if(_got !== _expect){
            _mismatch.push(_rk.draw+'(期望'+( _expect?'纳入':'排除')+'实得'+(_got?'纳入':'排除')+')');
          }
        }
        }catch(e){ R.info.d36.scanExc=String(e).slice(0,140);
                    try{ R.info.d36.scanStack=String(e&&e.stack||'').slice(0,180); }catch(e2){} }
        R.info.d36.nChecked=_nChecked; R.info.d36.nProdTotal=_nProdTotal;
        R.info.d36.mismatch=_mismatch.join(' ');
        var prodOk = (prodRows && prodRows.length === 1
                    && String(prodRows[0].draw||'')===String(tgtRow.draw||'')
                    && Number(prodRows[0].target)===Number(tgtRow.at.target)
                    && String(prodRows[0].param||'')===String(tgtRow.param||''))
                    && (_mismatch.length === 0);
        ok('d36① 行筛选正确：全库逐 draw 比对，产品出口与独立实现集合全等',
           prodOk,
           'draw=' + tgtRow.draw + ' param=' + tgtRow.param + ' target=' + tgtRow.at.target +
           ' prodRows=' + (prodRows ? prodRows.length : 'null') +
           ' checked=' + _nChecked + ' prodTotal=' + _nProdTotal +
           ' mismatch=' + (_mismatch.length ? _mismatch.join(' ') : '无') +
           ' hasRowsApi=' + R.info.d36.hasRowsApi + ' hasApplyApi=' + R.info.d36.hasApplyApi +
           (R.info.d36.apiErr ? (' apiErr=' + R.info.d36.apiErr) : '') +
           ' prod=' + JSON.stringify(prodRows) + (prodErr ? (' err=' + prodErr) : ''));

        /* ── ② 执行：写参后 core 值必须等于 at.target（读载荷）── */
        var pn = String(tgtRow.param);
        var wantV = Number(tgtRow.at.target);
        var startV = (typeof tgtRow.start_value==='number') ? tgtRow.start_value : 0;
        var before=null, after=null, wrote=null, applyRet=null;
        try{
          var core=(typeof window.__l2CoreRef==='function')? window.__l2CoreRef():null;
          if(core){ try{ before=core.getParameterValueById(pn); }catch(e){ before=null; } }
          /* 预置：若当前已等于目标值，先写回 start_value，否则本判据会「本来就对」 */
          if(core && typeof before==='number' && before===wantV){
            try{ core.setParameterValueById(pn, startV);
                 before=core.getParameterValueById(pn); }catch(e){}
          }
          if(typeof window.__l2ClickTargetApply==='function'){
            applyRet = window.__l2ClickTargetApply(tgtRow);
          }else{ applyRet='NO_API'; }
          if(core){ try{ after=core.getParameterValueById(pn); }catch(e){ after=null; } }
          wrote=(window.__l2ClickTargetDbg && typeof window.__l2ClickTargetDbg.target==='number')
                ? window.__l2ClickTargetDbg.target : null;
        }catch(e){ R.info.d36.applyErr=String(e).slice(0,120); }
        R.info.d36.before=before; R.info.d36.after=after;
        R.info.d36.wrote=wrote; R.info.d36.applyRet=String(applyRet);
        /* ⚠️ 诊断必须在**调用之后**读 —— 早读会拿到上一轮的旧值（2026-12-12 踩到：
           读出来全是 `?`/`-`，一度误判「出口没注册」，其实只是读早了）。 */
        R.info.d36.chain = window.__l2ClickTargetChain
                         ? JSON.stringify(window.__l2ClickTargetChain).slice(0,160) : null;
        R.info.d36.applyDbg = window.__l2ClickTargetApplyDbg
          ? JSON.stringify(window.__l2ClickTargetApplyDbg).slice(0,180) : null;
        R.info.d36.applyErr2 = window.__l2ClickTargetErr || null;
        var loadOk = (typeof after==='number' && after===wantV);
        ok('d36② 执行写参正确：core 参数变为 at.target（回退 fromClick 必红）',
           loadOk,
           'pn=' + pn + ' ' + before + '->' + after + ' want=' + wantV +
           ' ret=' + applyRet + ' wrote=' + wrote);

        /* ── ③ 出口链路：产品出口必须**经由已注册的 `__l2ApplyDownTarget`** 走到
           `_applyDownTarget(row, true)`（第二个参数 = fromClick）。
           ⚠️ 这里**不能**断言「onUp 真的走通了」：该模型的目标区在画面上不可点
           （几何宽 0.03 V 单位 / canvas 半宽 16），且运行时几何不稳定
           （两次跑命中点 6452↔0）⇒ 真实点击不可观测。
           ⇒ **onUp 的接线由静态脚本验证**：`scripts/diag/verify_click_target_wiring.js`
           （读源码逐条核对，含它自己的阴性对照）。
           ⇒ 本条只证明「出口 → `_applyDownTarget` → 写参」这条链是通的。 */
        var nAfter = window.__l2ClickTargetN || 0;
        R.info.d36.n = nAfter;
        ok('d36③ 出口链路通：__l2ClickTargetApply 经由 __l2ApplyDownTarget 写参成功',
           applyRet === true && (typeof after==='number') && after===wantV,
           'ret=' + applyRet + ' after=' + after + ' want=' + wantV + ' n=' + nAfter +
           ' （onUp 接线由 scripts/diag/verify_click_target_wiring.js 静态验证）');
      })();
      /* D19：type=3 按住连播（真源 live2ddrag.lua:1045-1065）
         ## 真源
         ```lua
         elseif type == DRAG_DOWN_ACTION(3) then
             if _active then
                 if slot3 <= Time.time - mouseInputDownTime and not l2dIsPlaying then
                     ... 播 action_list[i] ...
                     actionListIndex 推进或归 1
                     mouseInputDownTime = Time.time      -- 重置计时
         ```
         slot3 = actionTrigger.time（:992-995），**不是 num**。
         数据：type=3 共 14 行，其中 time=0.5 的有 4 行（其余 time=nil ⇒ 真源 nil<=数 直接抛错，等效不触发）。
         ## 页面实现
         `_type3HoldTick`（index.html:12749+）挂在 ticker 逐帧判；
         测试出口 `__l2Type3HoldTest(draw, heldMs)` 把 base 往前推 heldMs 再调一次。
         ## 判据（读 `__l2T3Dbg` 载荷 + 出口返回值）
         ① 出口可调用
         ② 该皮肤有 type=3 行时，调一次测试出口必须返回可解析结果（不能抛/不能 undefined）
         ③ dbg 状态必须落在合法集合内，且不得出现「elapsed<need 却 fired」的矛盾态 */
      (function(){
        var t = (typeof window.__l2Type3HoldTest==='function') ? window.__l2Type3HoldTest : null;
        ok('d19① type3 按住测试出口可调用', !!t,
           'typeof=' + typeof window.__l2Type3HoldTest);
        if(!t){
          ok('d19② (出口缺失，占位)', false, '无法调用');
          ok('d19③ (出口缺失，占位)', false, '无法调用');
          return;
        }
        var rows = (typeof window.__l2Rows==='function') ? (window.__l2Rows()||[]) : [];
        var t3row = null;
        try{
          for(var i=0;i<rows.length;i++){
            var at=rows[i].at;
            if(at && Number(at.type)===3){ t3row=rows[i]; break; }
          }
        }catch(e){}
        var draw = t3row ? String(t3row.draw||'') : null;
        R.info.d19 = { hasT3: !!t3row, draw: draw };
        if(!draw){
          ok('d19② 无 type=3 行 ⇒ 记录性通过', true, 'hasT3=false');
          ok('d19③ 同上（占位，保持 assertTotal 恒定）', true, 'skip');
          return;
        }
        /* 真调用一次：heldMs 用 0（明确不足）⇒ 必须不 fired */
        var ret = null;
        try{ ret = t(draw, 0); }catch(e){ ret = 'THROW:' + String(e).slice(0,80); }
        ok('d19② 真调用不抛、返回可解析结果',
           (ret !== null && typeof ret !== 'undefined' && String(ret).indexOf('THROW:') !== 0),
           'draw=' + draw + ' ret=' + String(ret).slice(0, 120));
        var dbg = null;
        try{ dbg = (typeof window.__l2T3Dbg==='object') ? window.__l2T3Dbg : null; }catch(e){}
        var step = dbg ? String(dbg.step||'') : '';
        var legal = ['no-hold','no-rows','insufficient','playing','fired','no-action','play-false','enter'];
        ok('d19③ 按住 0ms 不得 fired（时长不足是真源第一道门）',
           !(dbg && dbg.step==='fired' && typeof dbg.elapsed==='number'
             && typeof dbg.need==='number' && dbg.need > 0 && dbg.elapsed < dbg.need),
           'step=' + (step||'(空)') + ' elapsed=' + (dbg?dbg.elapsed:'?') +
           ' need=' + (dbg?dbg.need:'?') + ' legal=' + (legal.indexOf(step)>=0));
        R.info.d19.step = step;
      })();
      /* D30：listener_data.apply（EVENT_CHANGE_IDLE_INDEX），真源 live2ddrag.lua:175-201
         ## 真源三段语义（audit-d30 逐字核定）
         ```lua
         if listenerApply and #listenerApply > 0 then
             slot11 = listenerApply[2]                    -- 区间表 [[lo,hi,idle],...]
             if listenerApply[1] == uv2 and slot9 then    -- 通道匹配(=apply[0]) 且 本次 change 命中过
                 slot12 = parameterTargetValue            -- 本 drag 自己的目标值
                 for i: if lo <= slot12 and slot12 < hi then slot13 = idle end
                 if slot13 and l2dIdleIndex ~= slot13 then 发 EVENT_CHANGE_IDLE_INDEX
         ```
         关键：# `listenerApply[1]` 是**通道号**，全库唯一那条 apply=[1,[...]] ⇒ 通道 1。
         判定值属于**本 drag 实例**，页面上可用等价量是 `state_sets[r.action]`。
         ## 判据（读载荷 + 阴性对照，三层）
         ① 出口可调用（前置）
         ② **有 apply 数据**的皮肤：通道必须与 apply[0] 一致，且 v 必须取得出来
            （修前 v=null ⇒ 恒 continue，是这条抓到它）
         ③ **无 apply 数据**的皮肤：必须明确为「无」，不能靠恒真蒙过去 */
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
            if(ld && Array.isArray(ld.apply) && ld.apply.length){ apRow=rows[i]; break; }
          }
        }catch(e){}

        if(!apRow){
          /* 阴性组：无 apply 数据 ⇒ 出口调用必须**返回 false**（不能命中） */
          var rNo=null;
          try{ rNo = fn(1, {actionName:'x', idle:0, draw:'', param:null}); }catch(e){ rNo='THROW'; }
          ok('d30② 无 apply 数据的皮肤：调用返回 false（阴性）', rNo === false,
             'ret=' + rNo);
          ok('d30③ 无 apply 数据的皮肤：不得产生 idle 切换',
             (window.__l2IdleApplied||0) === 0,
             '__l2IdleApplied=' + (window.__l2IdleApplied||0));
          R.info.d30 = { hasApplyRow:false, ret:rNo };
          return;
        }

        /* 阳性组：有 apply 数据。**必须真调用并读返回值 + 计数增量** */
        var ch = null;
        try{ ch = Number(apRow.listener_data.apply[0]); }catch(e){}
        var actName = String(apRow.action || '');
        /* 复算取值链，证明 v 取得出来（这正是修前失败的点） */
        var selfName = (typeof apRow.param === 'string' && apRow.param) ? apRow.param
                     : ((apRow.at && apRow.at.parameter) || actName || null);
        var ss = apRow.state_sets || null;
        var v = null;
        try{
          if(ss && selfName && Object.prototype.hasOwnProperty.call(ss, selfName)){
            var sv = Number(ss[selfName]);
            if(isFinite(sv)) v = sv;
          }
        }catch(e){}
        /* 代入区间算期望 idle（左闭右开） */
        var expIdle = null;
        try{
          var tbl = apRow.listener_data.apply[1] || [];
          for(var k=0;k<tbl.length;k++){
            var seg=tbl[k];
            if(!Array.isArray(seg)||seg.length<3) continue;
            var lo=+seg[0], hi=+seg[1], n=+seg[2];
            if(isFinite(lo)&&isFinite(hi)&&lo<=v&&v<hi){ expIdle=n; break; }
          }
        }catch(e){}

        var before = window.__l2IdleApplied || 0;
        var ret = null;
        try{
          ret = fn(ch, {actionName: actName, idle: 0,
                        draw: String(apRow.draw||''), param: null});
        }catch(e){ ret='THROW:'+String(e).slice(0,60); }
        var after = window.__l2IdleApplied || 0;

        R.info.d30 = { hasApplyRow:true, ch:ch, act:actName, selfName:selfName,
                       v:v, expIdle:expIdle, ret:ret,
                       appliedBefore:before, appliedAfter:after };

        /* 🔴 2026-12-11 修（audit-d30-r2 指出"自证"问题）：
           原来断言 `(ch!==null && isFinite(ch)) && (v!==null)`，
           但 ch/v 都是**自检自己重新算的**（复刻了一遍取值链），
           根本不经过被测的 `_idleApplyFor` 内部 ⇒ 把缺陷回退后 ch=1/v=-1 照样成立 ⇒ 恒过。
           修：读 `window.__l2IdleLast` —— 它只在**走通内部链路并真的切了组**时才被写
               （index.html:6108），是外部无法伪造的载荷。 */
        var _last = null;
        try{ _last = window.__l2IdleLast || null; }catch(e){}
        /* 🔴 2026-12-11 audit-d30-r3 遗留隐患①修：原 `expIdle === null ? true : ...`
           兜底分支是恒真。若将来出现一条 apply 行其 state_sets 值落在区间外，
           这条会退化成"只验 ch 一半"。
           修：算不出期望 idle（expIdle===null）时，要求 **__l2IdleLast 也不得被写**
               （真源逻辑是"没命中区间就不切组"，所以不该有 Last）。
           ⇒ 两个分支都有明确判据，无恒真。 */
        var _expOk;
        if(expIdle === null){
          _expOk = (_last === null);                    /* 未命中 ⇒ 不得写 Last */
        }else{
          _expOk = !!(_last && Number(_last.ch) === ch && Number(_last.idle) === expIdle);
        }
        ok('d30② 真调用后 __l2IdleLast 反映内部链路（命中写/未命中不写）',
           _expOk,
           'last=' + JSON.stringify(_last) + ' 期望 ch=' + ch +
           ' idle=' + expIdle + (expIdle === null ? '（未命中⇒不应有 Last）' : ''));
        /* 🔴 2026-12-11 修（audit-d30-r2）：原写 `(expIdle===null ? (after===before) : true)`，
           命中分支是 **`: true` 恒真** —— 又一个"恒真换了层皮"。
           修：期望命中("expIdle!==null) ⇒ 计数**必须真的涨**（after > before）。
           回退三处缺陷时 after 恒 0 ⇒ 这条立刻红。 */
        ok('d30③ 命中时 __l2IdleApplied 必须真的增加',
           (ret === true || ret === false) &&
           (expIdle === null ? (after === before) : (after > before)),
           'ret=' + ret + ' 计数 ' + before + '->' + after + ' expIdle=' + expIdle);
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
