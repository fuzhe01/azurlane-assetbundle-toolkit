/* ============================================================
 * l2d_ambient.js — 氛围层（effect 曲线 / 戒指 / 调色板 / 连续摆位）
 *
 * 拆分动机（2026-12-07，对照 SIREN `l2d/fx/ambient.js` + `l2d/fx/ring.js`
 * + `l2d/fx/palette.js` + `interaction/runtime.js` 的 carry 段）：
 *   原 `renderLive2D` 里的这一组是**完整的一条特效链**：
 *     l2AmbientGroupsOf / l2LoadAmbientCurves / l2AmbientTick / l2MountAmbient
 *     l2RingTick
 *     l2PaletteMount / l2PaletteTick / l2PaletteCycle
 *     l2CarryLoad / l2CarryApply
 *
 * 状态对象（L2AMBIENT / L2PALETTE / L2CARRY）被看门狗、诊断出口、
 * 其它函数读写 ⇒ **所有权留在页面**，模块通过引用注入（同 _smoothTw 手法）。
 *
 * 依赖契约（全部 getter，延迟求值）：
 *   getAmbient()   -> L2AMBIENT 状态对象
 *   getPalette()   -> L2PALETTE 状态对象
 *   getCarry()     -> L2CARRY 状态对象
 *   getAnimState() -> ANIM_STATE（模型 effect 组元数据）
 *   getAssetVer()  -> ASSET_VER（资源版本号）
 *   sampleCurve(c,t) -> 曲线求值（l2d_motion.js 的 _l2SampleCurve）
 *   putParam(pid,v,prio) -> paramExec.put
 *   getMM()        -> mm（读 currentGroup）
 *   getModelRef()  -> window.__l2ModelRef
 *   开关读取：window.__l2AmbientOn / __l2RingOn / __l2PaletteOn /
 *            __l2CurveSet / __l2CarryOn（模块内直读，与旧版一致）
 * ============================================================ */
(function (global) {
  'use strict';

  function createAmbient(deps) {
    const D = deps || {};
    const getAmbient = D.getAmbient || (() => ({ curves: null, failed: false }));
    const getPalette = D.getPalette || (() => ({ axes: null, panelIdx: -1, values: {}, model: null }));
    const getCarry = D.getCarry || (() => ({ data: null, model: null, applied: null }));
    const getAnimState = D.getAnimState || (() => null);
    const getAssetVer = D.getAssetVer || (() => 0);
    const sampleCurve = D.sampleCurve || ((c, t) => 0);
    const putParam = D.putParam || (() => {});
    const getMM = D.getMM || (() => null);
    const getModelRef = D.getModelRef || (() => null);

    /* 该模型有哪些 effect 组（按 anim_state 的 states 判定） */
    function l2AmbientGroupsOf(modelKey) {
      try {
        const st = (getAnimState() && getAnimState()[modelKey]) || null;
        const states = (st && st.states) || [];
        const g = states.filter(s => /^effect/i.test(String(s)));
        return g.length ? g : null;
      } catch (e) { return null; }
    }

    /* 加载 effect.motion3.json（每个组一个文件），返回 [{group, curves}] */
    async function l2LoadAmbientCurves(modelKey, groups) {
      const out = [];
      for (const g of groups) {
        try {
          /* 真实资源根：页面在 Output/gallery_v2/，模型在 Output/Live2D/<model>/
             ⇒ 相对路径是 '../Live2D/'（与页面既有 `P='../'` 约定一致，别写成 './'）。 */
          const url = '../Live2D/' + encodeURIComponent(modelKey) + '/motion/' + encodeURIComponent(g) + '.motion3.json';
          const r = await fetch(url + '?v=' + getAssetVer(), {cache:'no-store'});
          if (!r.ok) continue;
          const j = await r.json();
          if (j && j.Curves && j.Curves.length) {
            out.push({ group: g, curves: j.Curves, dur: (j.Meta && j.Meta.Duration) || 0 });
          }
        } catch (e) {}
      }
      return out.length ? out : null;
    }

    /* 每帧推进氛围层：按时间采样所有 effect 曲线，put 进 paramExec */
    function l2AmbientTick(core, nowMs) {
      try {
        if (global.__l2AmbientOn === false) return;
        const set = getAmbient().curves;
        if (!set || !set.length) return;
        for (const ent of set) {
          const dur = ent.dur > 0 ? ent.dur : 0;
          const t = dur > 0 ? (nowMs / 1000) % dur : 0;   /* Loop 组：按总时长取模 */
          for (const c of ent.curves) {
            if (c.Target !== 'Parameter') continue;
            const pid = c.Id;
            if (!pid) continue;
            let v;
            try { v = sampleCurve(c.Segments, t); } catch (e) { continue; }
            if (!isFinite(v)) continue;
            /* P_BASE=10 之下；让路判据与 paramExec 现有三分门一致（曲线驱动 ⇒ 不抢）
               这里本身就是「曲线值」，用 9 低于一切显式状态，避免压过玩家操作。 */
            try { putParam(pid, v, 9); } catch (e) {}
          }
        }
      } catch (e) {}
    }

    /* 挂载氛围层（跟随模型切换重建）；由 renderLive2D 调用 */
    async function l2MountAmbient(modelKey) {
      try {
        const AM = getAmbient();
        AM.curves = null; AM.failed = false;
        const groups = l2AmbientGroupsOf(modelKey);
        if (!groups) { return; }
        const curves = await l2LoadAmbientCurves(modelKey, groups);
        if (curves) { AM.curves = curves; }
        try { global.__l2AmbientDbg = {model:modelKey, groups, loaded:!!curves,
              curveN: curves ? curves.reduce((a,b)=>a+b.curves.length,0) : 0}; } catch (e) {}
      } catch (e) { getAmbient().failed = true; }
    }

    /* 🔴 2026-12-10 审核修（audit-b14-sign 的决定性发现）：
       ## Cubism core.getParameterIndex 对**不存在的名字返回越界索引**，不是 -1
       ```
       实测：
         wuzang_3        count=417  BANZI→5     REAL   touch_drag11→11   REAL
         aerbien_3       count=759  BANZI→759   OOB    touch_drag11→15   REAL
         feiteliekaer_4  count=478  BANZI→479   OOB    touch_drag11→480  OOB
         touch_drag99 → count+n，__NOPE__ → count+n+1（单调递增）
       越界读返回 0、越界写 no-throw 且能读回 ⇒ **静默无效、假成功**
       ```
       ## 后果（这是功能 bug，不只是判据 bug）
       ```
       l2PaletteMount 的旁路条件 `panelIdx < 0` 对 OOB 恒为 false
       ⇒ 无调色板的模型被"成功挂载"，axes 存越界 idx
       ⇒ 后续 setParameterValueByIndex(越界) 静默无效
       ```
       ## 正确判据
       ```js
       var i = core.getParameterIndex(name);
       var exists = (i >= 0 && i < core.getParameterCount());
       ``` */
    function _paramExists(core, name) {
      try {
        if (!core || typeof core.getParameterIndex !== 'function') return false;
        var i = core.getParameterIndex(String(name));
        var n = (typeof core.getParameterCount === 'function')
                ? core.getParameterCount() : Infinity;
        return (i >= 0 && i < n);
      } catch (e) { return false; }
    }
    function _paramIdx(core, name) {
      /* 返回**可信**索引，不存在时返回 -1 */
      try {
        if (!core || typeof core.getParameterIndex !== 'function') return -1;
        var i = core.getParameterIndex(String(name));
        var n = (typeof core.getParameterCount === 'function')
                ? core.getParameterCount() : Infinity;
        return (i >= 0 && i < n) ? i : -1;
      } catch (e) { return -1; }
    }
    try { global.__l2ParamExists = _paramExists; global.__l2ParamIdx = _paramIdx; } catch (e) {}

    /* 誓约戒指：afterMotionUpdate 位置逐帧写 Paramring（与游戏覆盖层同位） */
    function l2RingTick(core) {
      try {
        if (global.__l2RingOn === undefined) return;      /* 未启用不介入 */
        const idx = _paramIdx(core, 'Paramring');   /* 🔴 审核修：OOB→-1 */
        if (idx < 0) return;
        core.setParameterValueByIndex(idx, global.__l2RingOn ? 1 : 0);
      } catch (e) {}
    }

    /* 挂载调色板（按 touch_drag11~14 色轴 + BANZI 面板参数） */
    function l2PaletteMount(core, modelKey) {
      try {
        const P = getPalette();
        P.axes = null; P.panelIdx = -1;
        P.values = Object.create(null);
        P.model = modelKey;
        const ids = ['touch_drag11','touch_drag12','touch_drag13','touch_drag14'];
        const axes = [];
        for (const id of ids) {
          try {
            const i = _paramIdx(core, id);   /* 🔴 审核修：OOB→-1 */
            if (i >= 0) {
              axes.push({ id, idx:i,
                max:core.getParameterMaximumValue(i), min:core.getParameterMinimumValue(i) });
              P.values[id] = 0;
            }
          } catch (e) {}
        }
        const panelIdx = _paramIdx(core, 'BANZI');   /* 🔴 审核修：OOB→-1 */
        if (!axes.length || panelIdx < 0) {   /* 无面板/无色轴 ⇒ 旁路 */
          try { global.__l2PaletteDbg = {model:modelKey, mounted:false}; } catch (e) {}
          return false;
        }
        P.axes = axes; P.panelIdx = panelIdx;
        try { global.__l2PaletteDbg = {model:modelKey, mounted:true,
              axes:axes.map(a=>a.id), panelIdx}; } catch (e) {}
        return true;
      } catch (e) { return false; }
    }

    /* 每帧落笔：跳过在播动作曲线驱动的色轴 */
    function l2PaletteTick(core) {
      try {
        if (global.__l2PaletteOn === false) return;
        const P = getPalette();
        const axes = P.axes;
        if (!axes || !axes.length || P.panelIdx < 0) return;
        /* 面板未开则不覆盖（游戏里只有 idle8 面板态才由控制层直写） */
        let open = false;
        try { open = core.getParameterValueByIndex(P.panelIdx) > 0.5; } catch (e) {}
        if (!open) return;
        /* 在播动作曲线驱动的轴集合（有 exported 表就读，读不到 = 无豁免） */
        let exempt = null;
        try {
          const _cg = (getMM().state && getMM().state.currentGroup) || '';
          if (global.__l2CurveSet && typeof global.__l2CurveSet === 'function') {
            const cs = global.__l2CurveSet(_cg);
            if (cs && cs.has) exempt = cs;
          }
        } catch (e) {}
        for (const a of axes) {
          if (exempt && exempt.has && exempt.has(a.id)) continue;
          core.setParameterValueByIndex(a.idx, P.values[a.id] || 0);
        }
      } catch (e) {}
    }

    /* 外部调用：循环一档 0 → max → min → 0，并立即落笔 */
    function l2PaletteCycle(axisId) {
      /* 🔴 2026-12-10 全出口诊断：每条 return 都记一笔，定位到底从哪退出 */
      function _bail(why, extra) {
        try {
          global.__l2PaletteCycleErr = Object.assign({ why: why, axisId: String(axisId) }, extra || {});
        } catch (e) {}
        return null;
      }
      try {
        const P = getPalette();
        if (!P) return _bail('no-P');
        const axes = P.axes;
        if (!axes) return _bail('no-axes', { PKeys: Object.keys(P || {}) });
        const a = axes.find(x => x.id === axisId);
        if (!a) {
          return _bail('axis-not-found', {
            axesType: Object.prototype.toString.call(axes),
            axesLen: axes && axes.length,
            firstKeys: (axes && axes[0]) ? Object.keys(axes[0]) : null,
            firstId: (axes && axes[0]) ? axes[0].id : null,
            allIds: axes && axes.map ? axes.map(x => (x && (x.id || x.param)) || String(x)) : null
          });
        }
        const cur = P.values[axisId] || 0;
        const next = cur === 0 ? a.max : (cur === a.max ? a.min : 0);
        P.values[axisId] = next;
        const _mr = getModelRef();
        const core = _mr ? (_mr.internalModel && _mr.internalModel.coreModel) : null;
        if (!core) {
          try {
            global.__l2PaletteCycleErr = {
              why: 'no-core', axisId: String(axisId),
              mrType: typeof _mr,
              mrIsFn: typeof _mr === 'function',
              mrKeys: _mr ? Object.keys(_mr).slice(0, 10) : null,
              hasInternal: !!(_mr && _mr.internalModel)
            };
          } catch (e) {}
        }
        if (core) {
          try {
            const _before = core.getParameterValueByIndex(a.idx);
            core.setParameterValueByIndex(a.idx, next);
            const _after = core.getParameterValueByIndex(a.idx);
            try {
              global.__l2PaletteCycleErr = null;
              global.__l2PaletteCycleOk = {
                axisId: String(axisId), idx: a.idx, next: next,
                before: _before, after: _after, changed: Math.abs(_after - _before) > 1e-9,
                corePresentAtWrite: true
              };
            } catch (e) {}
          } catch (e) {
            try { global.__l2PaletteCycleErr = { why: 'set-throw', msg: String(e).slice(0, 150) }; } catch (e2) {}
          }
        }
        try { global.__l2PaletteCycleCount = (global.__l2PaletteCycleCount || 0) + 1; } catch (e) {}
        return next;
      } catch (e) { return null; }
    }

    /* 加载 carry 数据（跨动作连续摆位） */
    async function l2CarryLoad(modelKey) {
      try {
        const C = getCarry();
        if (C.model === modelKey && C.data) return C.data;
        const url = './interaction/' + encodeURIComponent(modelKey) + '.interaction.json';
        const r = await fetch(url + '?v=' + getAssetVer(), {cache:'no-store'});
        if (!r.ok) { C.data = null; C.model = modelKey; return null; }
        const j = await r.json();
        C.data = (j && j.clips) ? j : null;
        C.model = modelKey;
        try { global.__l2CarryDbg = {model:modelKey, clips:Object.keys((j && j.clips) || {}).length}; } catch (e) {}
        return C.data;
      } catch (e) { return null; }
    }

    /* 动作结束：把该 clip 的 carry 末值落账（跨动作保留） */
    function l2CarryApply(clipName) {
      try {
        if (global.__l2CarryOn === false) return 0;
        const C = getCarry();
        const d = C.data;
        if (!d || !d.clips) return 0;
        const c = d.clips[clipName];
        if (!c || !c.carry) return 0;
        let n = 0;
        for (const pid in c.carry) {
          const ends = c.carry[pid];
          if (!ends || ends.length < 2) continue;
          const v = +ends[1];
          if (!isFinite(v)) continue;
          try { putParam(pid, v, (global.__l2PREL || 26)); n++; } catch (e) {}
        }
        if (n) { try { global.__l2CarryApplied = (global.__l2CarryApplied || 0) + n; } catch (e) {} }
        return n;
      } catch (e) { return 0; }
    }

    /* 状态对象引用（页面侧做同名绑定，既有访问点零改动） */
    const ambientRef = () => getAmbient();
    const paletteRef = () => getPalette();
    const carryRef = () => getCarry();

    return { l2AmbientGroupsOf, l2LoadAmbientCurves, l2AmbientTick, l2MountAmbient,
             l2RingTick, l2PaletteMount, l2PaletteTick, l2PaletteCycle,
             l2CarryLoad, l2CarryApply, ambientRef, paletteRef, carryRef };
  }

  global.L2DAmbient = { createAmbient, _version: 1 };
})(typeof window !== 'undefined' ? window : globalThis);