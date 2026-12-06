/* ============================================================
 * l2d_fx.js — Live2D 触点特效（点击涟漪）
 *
 * 拆分动机（2026-12-06，对照 SIREN `src/l2d/fx/clickEffect.js`）：
 *   原 `renderLive2D` 里的点击涟漪是**纯触摸反馈**，与交互判定链无关，
 *   只依赖 DOM + 一个开关（`window.__l2ClickFxOn`）⇒ 最内聚、最适合独立。
 *
 * 真源与素材（SIREN clickEffect.js 三层：
 *   菱环扩张 / 辉光弹出 / 菱形飞散；按下出现、抬起消散）：
 *   素材是游戏原版 UI 贴图（`Output/gallery_v2/fx/`）：
 *     vfx_ui_ring01_1 / vfx_ui_ring02（256×256 圆环）
 *     vfx_ui_fangkuai01_1（64×64 方块）
 *
 * 实现取舍：用 DOM overlay 而不是 PIXI Container ——
 *   不碰渲染链、不影响取景/遮罩，粒子数小（每次 3–6 个 div）。
 *
 * 开关：`window.__l2ClickFxOn = false` 关闭（默认开）。
 * ============================================================ */
(function (global) {
  'use strict';

  function createClickFx(deps) {
    const L2CLICKFX = { host: null, on: true, pool: [] };

    function l2ClickFxInit(wrapEl) {
      try {
        if (L2CLICKFX.host) return;
        if (!wrapEl) return;
        const h = document.createElement('div');
        h.id = 'l2clickfx';
        h.style.cssText = 'position:absolute;left:0;top:0;width:100%;height:100%;'
                        + 'pointer-events:none;z-index:6;overflow:hidden';
        wrapEl.appendChild(h);
        L2CLICKFX.host = h;
      } catch (e) {}
    }

    /** 在 (x,y) 处炸一组粒子。x/y 是相对 host 的像素。 */
    function l2ClickFxBurst(x, y) {
      try {
        if (global.__l2ClickFxOn === false) return;
        const host = L2CLICKFX.host;
        if (!host) return;
        const RING = './fx/vfx_ui_ring01_1.png';
        const RING2 = './fx/vfx_ui_ring02.png';
        const GEM = './fx/vfx_ui_fangkuai01_1.png';
        /* 三层：菱环扩张 / 辉光 / 菱形飞散 —— 与 SIREN 的 BURSTS 同层次 */
        const parts = [
          { src: RING, from: 12, to: 86, dur: 480, op: [0.85, 0] },
          { src: RING2, from: 6, to: 54, dur: 620, op: [0.6, 0] },
        ];
        for (let k = 0; k < 3; k++) {
          parts.push({ src: GEM, from: 10, to: 30, dur: 520 + k * 60, op: [0.9, 0],
                       dx: (Math.random() - 0.5) * 70, dy: (Math.random() - 0.5) * 70 });
        }
        for (const p of parts) {
          const el = document.createElement('img');
          el.src = p.src;
          el.style.cssText = 'position:absolute;left:0;top:0;pointer-events:none;'
                           + 'will-change:transform,opacity';
          host.appendChild(el);
          const t0 = performance.now();
          const step = (now) => {
            const k = Math.min(1, (now - t0) / p.dur);
            const size = p.from + (p.to - p.from) * k;
            const ox = (p.dx || 0) * k, oy = (p.dy || 0) * k;
            const op = p.op[0] + (p.op[1] - p.op[0]) * k;
            el.style.transform = 'translate(' + (x + ox - size / 2) + 'px,' + (y + oy - size / 2)
                               + 'px) scale(1)';
            el.style.width = size + 'px'; el.style.height = size + 'px';
            el.style.opacity = op;
            if (k < 1) requestAnimationFrame(step);
            else { try { el.remove(); } catch (e) {} }
          };
          requestAnimationFrame(step);
        }
      } catch (e) {}
    }

    /* 在画布上挂一次 pointerdown（原生事件，与判定链无关 —— 涟漪是纯触摸反馈）。
       用 canvas 的 rect 把 clientX/Y 换成相对 #l2clickfx 的像素。 */
    function _bindClickFx() {
      const cv = document.querySelector('#l2wrap canvas') || document.querySelector('canvas');
      if (!cv || cv.__l2fxBound) return !!cv;
      const wrapEl = cv.parentElement;
      if (!wrapEl) return false;
      l2ClickFxInit(wrapEl);
      cv.addEventListener('pointerdown', (ev) => {
        try {
          if (global.__l2ClickFxOn === false) return;
          const host = document.getElementById('l2clickfx');
          if (!host) return;
          const hr = host.getBoundingClientRect();
          const x = ev.clientX - hr.left, y = ev.clientY - hr.top;
          if (x < 0 || y < 0 || x > hr.width || y > hr.height) return;
          l2ClickFxBurst(x, y);
        } catch (e) {}
      });
      cv.__l2fxBound = true;
      return true;
    }

    /** 画布可能还没建：轮询到绑上为止（同图标层/氛围层的教训）。 */
    function bindWhenReady() {
      if (_bindClickFx()) return;
      let _tries = 40;
      const _iv = setInterval(() => {
        if (_bindClickFx() || --_tries <= 0) clearInterval(_iv);
      }, 250);
    }

    return { l2ClickFxInit, l2ClickFxBurst, _bindClickFx, bindWhenReady, state: L2CLICKFX };
  }

  global.L2DFx = { createClickFx, _version: 1 };
})(typeof window !== 'undefined' ? window : globalThis);
