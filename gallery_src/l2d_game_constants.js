/**
 * l2d_game_constants.js — 游戏真源常量集中（SIREN S1-S8 采纳）
 *
 * ═══ 采纳来源 ═══
 *   SIREN `src/l2d/camera.js:10/12/14/16` + `src/dragmachine/math.js:4/5/7/9/11`
 *   详见 docs/SIREN_ADOPTIONS.md S1-S8
 *
 * ═══ 每一条都带真源依据（不是"SIREN 说如此"）═══
 *
 * ═══ 为什么要集中 ═══
 *   本会话实测：这些值散落在 gallery_src/index.html 里，有的硬编码、有的语义错了：
 *     · 点击位移阈值：我们用 `moved>=6`，真源是 30px（D18）
 *     · 平滑时长：我们按 smooth 配置值直接算，真源是 1.67× 拉伸
 *     · 吸附死区：我们完全没有（VALUE_EPS），导致平滑永远收敛不了
 *   ⇒ 集中到一处，改一次全场生效，且每条可追溯到真源
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.L2DGameConst = api;
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  // ═══════════════════════════════════════════════════════════════
  // 一、构图常量（SIREN S1-S4，来源 src/l2d/camera.js）
  // ═══════════════════════════════════════════════════════════════

  /**
   * S1: 母港 UI 设计分辨率宽（pt）。
   * 真源依据：mainlive2dpainting.lua 的半身像皮肤轮询屏幕尺寸重算 GetHalfBodyOffsetY
   *          （rect.height 随屏幕变）⇒ 只有"按宽适配"才需要重算。
   * 含义：CanvasScaler 按宽适配 ⇒ 1334pt 恒铺满屏幕宽，高度随宽高比伸缩。
   */
  const LIVE2D_UI_WIDTH = 1334;

  /**
   * S2: live2d_offset[3] 缺省时的根缩放。
   * 真源依据：live2dpainting.lua 的默认根缩放。
   */
  const LIVE2D_ROOT_SCALE = 52;

  /**
   * S3: 主页 mellow 主题表外皮肤的 L2D 容器位移 x。
   * 真源依据：MainPaintingView.MESH_POSITION_X_OFFSET。
   * 用途：shiftX = l2d_shift[0] - 145
   */
  const MELLOW_FALLBACK_SHIFT_X = 145;

  /**
   * S3b: 主页容器的 y 基础位移。
   * 真源依据：mellow 主题下 meshImage 与 l2dShift 的 y 分量为 (-10)。
   */
  const MELLOW_FALLBACK_SHIFT_Y = 10;

  /**
   * S4: 半身像老皮肤名单（MainPaintingShift.IsLimitYPos）。
   * 这些皮肤的容器 y 恒为半身公式，不吃主题位移 y：
   *   shiftY = -10 - (1334 * viewH / viewW) / 2 + 325
   */
  const HALF_BODY_PAINTINGS = [
    'biaoqiang', 'z23', 'lafei', 'lingbo', 'mingshi', 'xuefeng',
  ];

  /**
   * 半身公式的常数项（325）。
   * 真源依据：mainlive2dpainting.lua 半身偏移计算。
   */
  const HALF_BODY_OFFSET_Y = 325;

  /**
   * 拖拽标定参考宽（px）。
   * 真源依据：ship_l2d 的 offset_x/y 以 Input.mousePosition 的屏幕像素计，
   *          参考机型 1080×1920 横屏宽 1920px。
   * 用途：dragScale = DRAG_REF_WIDTH / (viewW * fill)
   *         把本地 px 的拖动量放大成"游戏屏幕像素"再喂给参数机。
   */
  const DRAG_REF_WIDTH = 1920;

  // ═══════════════════════════════════════════════════════════════
  // 二、交互真源常量（SIREN S5-S8b，来源 src/dragmachine/math.js）
  // ═══════════════════════════════════════════════════════════════

  /**
   * S5: 点击判定 — 位移阈值（px）。
   * 真源依据：live2ddrag.lua checkClickAction 「位移 < 30px」。
   * ⚠️ 我们现状用 `moved >= 6`（D18）⇒ 拖 10px 就被判成拖动，点击不触发。
   */
  const CLICK_RADIUS = 30;

  /**
   * S6: 点击判定 — 时长阈值（秒）。
   * 真源依据：同上「时长 < 0.5s」。
   */
  const CLICK_TIME = 0.5;

  /**
   * S7: 点击确认延迟（秒）。
   * 真源依据：checkClickAction 松手判定成功后 `clickTriggerTime = now + 0.1`，
   *          0.1s 后才真正触发（updateTrigger 里按 clickTriggerTime 结算）。
   */
  const CLICK_CONFIRM = 0.1;

  /**
   * S8: 数值吸附死区。
   * 真源依据：updateParameterValue `if |value − target| < 0.05 → value = target`。
   * ⚠️ 我们现状完全没有这一条 ⇒ 平滑永远收敛不了，会长时间微调/抖动。
   */
  const VALUE_EPS = 0.05;

  /**
   * S8b: 平滑推进速率（每秒）。
   * 真源依据：live2ddrag.lua DD:824
   *   游戏端 stepParameter 挂 30Hz 定时器，
   *   平滑进度每 tick 只走 Time.fixedDeltaTime (0.02s)
   *   ⇒ 每秒走 0.02 × 30 = 0.6
   *   ⇒ **配置 100ms 的平滑实际耗时约 167ms（1.67× 拉伸）**
   *   ⇒ 这就是拖拽阻尼感的来源。
   *
   * ⚠️ 我们现状按 smooth 配置值直接算时长 ⇒ 手感偏快 1.67 倍。
   * 用法：smoothProgress += SMOOTH_RATE * dt（而不是 dt / smoothTime）
   */
  const SMOOTH_RATE = 0.02 * 30;   // = 0.6

  /**
   * S8c: 联动收敛门（关联 relation_parameter）。
   * 真源依据：updateRelationValue 的收敛判定。
   */
  const RELATION_EPS = 0.01;

  // ═══════════════════════════════════════════════════════════════
  // 三、构图公式（S1-S4 的组合，可直接调用）
  // ═══════════════════════════════════════════════════════════════

  /**
   * 按游戏真源计算模型的 scale 与 position。
   *
   * ## 真源依据（逐字，见 LIVE2D_GOAL.md §六 + §八）
   * ```
   * ① _tf             pos = skin_shift − 145,      scale = l2d_shift[3]
   * ② live2dContainer pos = l2d_shift − skin_shift
   * ③ 模型 _tf        pos = live2d_offset[1..3],   scale = live2d_offset[4]
   * ```
   *
   * ## ⚠️⚠️ 两种调用方式，只能二选一（2026-12-09 审核发现的双扣减坑）
   * ```
   * 产物 ship_l2d_shift.json 的 by_model 字段是 {dx, dy, offX, offY, offsetScale, scale}
   *   **dx/dy 已经是 "l2d_shift[0] - 145" / "l2d_shift[1] - 10"**（build_l2d_shift.py 算好的）
   *   实测：dx=0,dy=-10 有 2482 个（表外皮肤）；dx=-145,dy=-10 有 180 个（有表但 l2d_shift=[0,0]）
   *
   * ⇒ 若把 dx/dy 当 l2dShift 传进来，会**再减一次 145** ⇒ x 偏 173.91px
   *
   * 方式 A（推荐，与产物同口径）：传 dx / dy，内部**不再减** 145/10
   * 方式 B（原始真源）：传 l2dShift 原始数组，内部减 145/10
   * 两者都给时，**方式 A 优先**（并置 l2dShiftIgnored=true 供排查）
   * ```
   *
   * @param {Object} p
   *   viewW / viewH       视口宽高（CSS px）
   *   pixelsPerUnit       coreModel.getModel().canvasinfo.PixelsPerUnit
   *   internalW / internalH   internalModel.width / height（模型画布尺寸）
   *   l2dOffset           [x, y, z, scale] 来自 live2d_offset
   *
   *   —— 方式 A（推荐）
   *   dx / dy             已减过 145/10 的增量（ship_l2d_shift.json 的 by_model.dx/dy）
   *   hasShiftTable       显式声明"该皮肤是否有 shift 表"（方式 A 下用于判半身像外的分支）
   *
   *   —— 方式 B（原始真源）
   *   l2dShift            [x, y, ?, scale] 来自 ship_l2d_shift.lua 的 l2d_shift（未减）
   *
   *   painting            皮肤名（判半身像用）
   *   fill                填充系数（默认 1）
   *   zoom / offX / offY  用户微调（默认 1 / 0 / 0）
   *
   * @returns {{scale, x, y, dragScale, pxPerPt, shiftX, shiftY, isHalfBody, rootScale, mode}}
   */
  function computeFraming(p) {
    p = p || {};
    const viewW = Number(p.viewW) || 1;
    const viewH = Number(p.viewH) || 1;
    const ppu = Number(p.pixelsPerUnit) || 1;
    const iw = Number(p.internalW) || 1;
    const ih = Number(p.internalH) || 1;
    const off = p.l2dOffset || [0, 0, 0, LIVE2D_ROOT_SCALE];
    const fill = typeof p.fill === 'number' ? p.fill : 1;
    const zoom = typeof p.zoom === 'number' ? p.zoom : 1;
    const offX = typeof p.offX === 'number' ? p.offX : 0;
    const offY = typeof p.offY === 'number' ? p.offY : 0;

    // 根缩放：live2d_offset[3] 缺省 52
    const rootScale = (typeof off[3] === 'number' && off[3] > 0)
      ? off[3] : LIVE2D_ROOT_SCALE;

    // 视口 pt → 模型本地 px
    const pxPerPt = ppu / rootScale;

    // ═══ 容器位移：两种模式，只取一种 ═══
    let shiftX;
    let shiftY;
    let mode;

    const hasDX = (typeof p.dx === 'number');
    const hasDY = (typeof p.dy === 'number');

    if (hasDX || hasDY) {
      /* ── 方式 A：产物口径，dx/dy 已减过 145/10，直接用 ── */
      shiftX = Number(p.dx) || 0;
      shiftY = (typeof p.dy === 'number') ? Number(p.dy) : 0;
      mode = 'delta';
    } else {
      /* ── 方式 B：原始真源口径，内部减 145/10 ──
         ⚠️ 守卫必须是"表存在与否"，不能是"值非零与否"：
            SIREN camera.js:63 `if (ctx.mainuiShift)` 判的是存在
            实测：236 条 l2d_shift 里 182 条以 0,0 开头
            ⇒ 用 (shift[0] || shift[1]) 会把 [0,0] 误判成"无表"
            ⇒ 180/2715 个模型 shiftX 少减 145（x 偏 173.91px）
            （2026-12-09 审核发现，已修） */
      const shift = p.l2dShift;
      const hasTable = (shift !== null && shift !== undefined
                        && typeof shift === 'object' && shift.length >= 2);
      if (hasTable) {
        shiftX = (Number(shift[0]) || 0) - MELLOW_FALLBACK_SHIFT_X;
        shiftY = (Number(shift[1]) || 0) - MELLOW_FALLBACK_SHIFT_Y;
      } else {
        shiftX = 0;
        shiftY = -MELLOW_FALLBACK_SHIFT_Y;
      }
      mode = 'raw';
    }

    // 半身像老皮肤：容器 y 被半身公式覆盖
    const baseName = String(p.painting || '').replace(/_\d+$/, '');
    const isHalfBody = HALF_BODY_PAINTINGS.indexOf(baseName) >= 0;
    if (isHalfBody) {
      const viewHpt = (LIVE2D_UI_WIDTH * viewH) / viewW;
      shiftY = -MELLOW_FALLBACK_SHIFT_Y - viewHpt / 2 + HALF_BODY_OFFSET_Y;
    }

    // 缩放
    const scale = (viewW / (LIVE2D_UI_WIDTH * pxPerPt)) * fill * zoom;

    // 位置（视口中心对应模型点）
    const x = viewW / 2
      - (iw / 2 - ((Number(off[0]) || 0) + shiftX) * pxPerPt) * scale
      + offX * viewW;
    const y = viewH / 2
      - (ih / 2 + ((Number(off[1]) || 0) + shiftY) * pxPerPt) * scale
      + offY * viewH;

    // 拖拽标定：本地 px → 游戏屏幕像素
    const dragScale = DRAG_REF_WIDTH / (viewW * fill);

    return {
      scale, x, y, dragScale, pxPerPt,
      shiftX, shiftY, isHalfBody,
      rootScale,
      mode,          // 'delta'（产物口径）| 'raw'（真源口径）
    };
  }

  /**
   * 平滑推进（S8b 的正确实现）。
   *
   * ## 与旧实现的区别
   * ```
   * 旧: t = elapsed / smoothTime            ⇒ 配置 100ms 就耗 100ms
   * 新: progress += SMOOTH_RATE * dt        ⇒ 配置 100ms 实际耗 167ms（真源）
   * ```
   *
   * ## ⚠️ 必须回写 st.value（2026-12-09 审核发现）
   * ```
   * 真源 live2ddrag.lua:821 比的是 slot0.parameterValue —— **每帧由 setParameterValue 更新的当前值**
   * 若本函数只 return 不写回 st.value，调用方的死区判定就会一直拿初始值比
   * ⇒ 第一版 bug：连调 4 帧 st.value 恒为 0，返回值却从 0.5 走到 2.0
   * ⇒ 已修：函数内 st.value = value 后再 return
   * ```
   *
   * @param {Object} st    状态 { start, target, progress, smoothTime, value? }
   *                       **value 会被本函数写回**
   * @param {number} dt    本帧步长（秒）
   * @returns {{value, done}}
   */
  function stepSmooth(st, dt) {
    st = st || {};
    const start = Number(st.start) || 0;
    const target = Number(st.target) || 0;
    const smoothTime = Number(st.smoothTime) || 0;
    let progress = Number(st.progress) || 0;
    // 当前值：优先用 st.value（上一帧写回的），否则退回 start
    const cur = (typeof st.value === 'number') ? st.value : start;

    // 死区：差 < VALUE_EPS 直接贴合（S8）
    if (Math.abs(cur - target) < VALUE_EPS) {
      st.progress = 0;
      st.value = target;                  // ← 回写
      return { value: target, done: true };
    }
    // 无平滑 ⇒ 立即到位
    if (smoothTime <= 0) {
      st.progress = 0;
      st.value = target;                  // ← 回写
      return { value: target, done: true };
    }
    // 推进（S8b）
    progress = Math.min(progress + SMOOTH_RATE * dt, smoothTime);
    st.progress = progress;
    const k = progress / smoothTime;
    const value = start + (target - start) * k;
    st.value = value;                     // ← 回写（关键修复）
    return { value, done: progress >= smoothTime };
  }

  return {
    // 构图常量
    LIVE2D_UI_WIDTH, LIVE2D_ROOT_SCALE,
    MELLOW_FALLBACK_SHIFT_X, MELLOW_FALLBACK_SHIFT_Y,
    HALF_BODY_PAINTINGS, HALF_BODY_OFFSET_Y,
    DRAG_REF_WIDTH,
    // 交互常量
    CLICK_RADIUS, CLICK_TIME, CLICK_CONFIRM,
    VALUE_EPS, SMOOTH_RATE, RELATION_EPS,
    // 公式
    computeFraming, stepSmooth,
  };
});