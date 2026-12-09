/**
 * l2d_test_clock.js — 可控单调时钟（测试用）
 *
 * ═══ 采纳来源 ═══
 *   SIREN `scripts/tests/helpers/clock.mjs`（见 docs/SIREN_ADOPTIONS.md S11）
 *   原注释：「可控单调时钟：测试中的所有时间窗口都从同一时钟读取，避免
 *            performance.now、场景 dt 和异步 flush 各自走不同时间轴。」
 *
 * ═══ 为什么我们也要这个 ═══
 *   2026-12-09 本会话多次遇到「同一操作两次读数不同」：
 *     · 判定区 8 连点四次，Param164 有时 15 个中间值、有时 14 个
 *     · 冷却窗口 0.1s 的判定在 CDP 下不可复现
 *     · 我们所有测试都在真浏览器里跑，帧率波动直接污染结论
 *   ⇒ 注入可控时钟后，测试里 dt 恒为 1/60，读数可复现
 *
 * ═══ 用法（Node 测试）═══
 *   const { createTestClock } = require('./l2d_test_clock.js');
 *   const clock = createTestClock(0).install();
 *   clock.advance(1/60);        // 推进一帧
 *   clock.nowSeconds();          // 读当前时间
 *   clock.restore();            // 还原 performance
 *
 * ═══ 用法（浏览器探针）═══
 *   ⚠️ 别在页面里 install —— 那会污染生产路径。
 *   页面侧用 __l2dClockOverride（见下）作为显式旁路。
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.L2DTestClock = api;
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  /**
   * @param {number} startSeconds 起始秒
   * @returns {{nowSeconds, nowMilliseconds, advance, install, restore}}
   */
  function createTestClock(startSeconds) {
    let seconds = Number(startSeconds) || 0;
    const previous = (typeof globalThis !== 'undefined' ? globalThis : this).performance;

    const clock = {
      nowSeconds: () => seconds,
      nowMilliseconds: () => seconds * 1000,

      advance(dt) {
        if (!Number.isFinite(dt) || dt < 0) {
          throw new Error('非法时间步长: ' + dt);
        }
        seconds += dt;
        return seconds;
      },

      /** 把 globalThis.performance 换成受控版本（Node 测试用） */
      install() {
        const g = typeof globalThis !== 'undefined' ? globalThis : this;
        g.performance = { now: () => seconds * 1000 };
        return clock;
      },

      restore() {
        const g = typeof globalThis !== 'undefined' ? globalThis : this;
        if (previous === undefined) delete g.performance;
        else g.performance = previous;
      },
    };
    return clock;
  }

  /**
   * 浏览器侧旁路：页面的 time 读取统一走 window.__l2Now()。
   *
   * ## 🔴 2026-12-09 审核发现：**当前不可用于页面（死代码）**
   * ```
   * 实测 grep __l2Now gallery_src/ Output/gallery_v2/  → 0 次
   * 页面里 60 处 performance.now() 一次都没改成 __l2Now()
   * ⇒ 现在调用本函数只会挂一个**没有任何读者**的全局
   * ```
   *
   * ## 何时可用
   * ```
   * batch 14（HUD 12 组）会把页面的时间读取统一到 __l2Now()
   * 届时本函数自动生效。在那之前，请在 Node 测试里用 createTestClock().install()。
   * ```
   *
   * ## 用法（就绪后）
   * ```
   * const ov = installBrowserOverride(0);
   * ov.advance(1/60);
   * ov.now();          // → 16.67
   * ov.restore();
   * ```
   */
  function installBrowserOverride(startSeconds) {
    const g = typeof globalThis !== 'undefined' ? globalThis : this;
    g.__l2ClockOverrideReady = false;
    if (typeof g.__l2Now !== 'function') {
      // 页面还没切到 __l2Now ⇒ 补一个默认实现（但页面代码不用它，等于空转）
      g.__l2Now = function () {
        const ov = g.__l2ClockOverride;
        return ov && typeof ov.seconds === 'number'
          ? ov.seconds * 1000
          : (typeof performance !== 'undefined' ? performance.now() : 0);
      };
    } else {
      g.__l2ClockOverrideReady = true;   // 页面已切过来
    }
    g.__l2ClockOverride = { seconds: Number(startSeconds) || 0 };
    return {
      /** 页面是否已切到 __l2Now（false = 本 override 无效） */
      get effective() { return !!g.__l2ClockOverrideReady; },
      advance(dt) {
        g.__l2ClockOverride.seconds += dt;
        return g.__l2ClockOverride.seconds;
      },
      now() {
        return g.__l2ClockOverride.seconds * 1000;
      },
      restore() {
        delete g.__l2ClockOverride;
        delete g.__l2ClockOverrideReady;
      },
    };
  }

  return { createTestClock, installBrowserOverride };
});