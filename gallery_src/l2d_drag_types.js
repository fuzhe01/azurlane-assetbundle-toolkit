/**
 * l2d_drag_types.js — 拖拽类型常量（真源逐条对译）
 *
 * ═══ 真源 ═══
 * ```
 * D:\AzurLaneLuaScripts\CN\view\ship\live2d.lua
 *   L31-46  DRAG_*        拖拽/点击动作类型（1-16）
 *   L47-53  ON_ACTION_*   动作回调类型（1-7）
 *   L81-84  relation_type_*  relation 轴类型（101-104）
 * ```
 *
 * ═══ 为什么必须单独成文件（批17 教训）═══
 * ```
 * 批 17 的 14 项（D19/D20/D24/D25/D26/D30…）全部靠**魔法数字**分布在
 * l2d_clickresp / l2d_typejudge / l2d_relation 里：
 *   if (type === 3) ...      ← 谁知道 3 是 DRAG_DOWN_ACTION？
 *   if (type === 13) ...     ← 谁知道 13 是 DRAG_WITH_PARAMETER_MOVE？
 * ⇒ 读代码的人必须去翻 lua 才能确认，而且一旦写错一个数字无人发现
 * ⇒ 现在集中一处，真源行号逐条标注
 * ```
 *
 * ═══ 与游戏的对齐状态 ═══
 * ```
 * ✅ 常量值：逐条对 live2d.lua L31-53 / L81-84
 * ⚠️ 使用处：各模块仍在用魔法数字，本文件提供对照表（不强制替换）
 *            —— 强制替换会在一次大改里引入大量回归风险，
 *               改为「新增代码用常量名，旧代码逐步替换」
 * ```
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.L2DDragTypes = api;
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  /* ═══ 拖拽/点击动作类型（live2d.lua L31-46）═══ */
  const DRAG = {
    TIME_ACTION: 1,          // L31 DRAG_TIME_ACTION       时间轴动作（按住持续）
    CLICK_ACTION: 2,         // L32 DRAG_CLICK_ACTION      点击动作
    DOWN_ACTION: 3,          // L33 DRAG_DOWN_ACTION       按下动作（D19）
    RELATION_XY: 4,          // L34 DRAG_RELATION_XY       双轴联动
    RELATION_IDLE: 5,        // L35 DRAG_RELATION_IDLE     待机联动
    CLICK_MANY: 6,           // L36 DRAG_CLICK_MANY        多点点击
    LISTENER_EVENT: 7,       // L37 DRAG_LISTENER_EVENT    监听事件（D30）
    DOWN_TOUCH: 8,           // L38 DRAG_DOWN_TOUCH        down+target（D20）
    CLICK_PARAMETER: 9,      // L39 DRAG_CLICK_PARAMETER   点击写参数
    ANIMATION_PLAY: 10,      // L40 DRAG_ANIMATION_PLAY    播放动画
    CLICK_RANGE: 11,         // L41 DRAG_CLICK_RANGE       点击范围（D18 半径）
    EXTEND_ACTION_RULE: 12,  // L42 DRAG_EXTEND_ACTION_RULE 扩展规则
    WITH_PARAMETER_MOVE: 13, // L43 DRAG_WITH_PARAMETER_MOVE 带参数移动（D24）
    MOVE_DOWN_UP: 14,        // L44 DRAG_MOVE_DOWN_UP      上下移动（D25）
    GAME_XIAQI: 15,          // L45 DRAG_GAME_XIAQI        下棋（D26）
    GAME_XIAQI_RESULT: 16,   // L46 DRAG_GAME_XIAQI_RESULT 下棋结算
  };

  /* ═══ 动作回调类型（live2d.lua L47-53）═══ */
  const ON_ACTION = {
    PLAY: 1,           // L47 ON_ACTION_PLAY          播放动作时
    DRAG_CLICK: 2,     // L48 ON_ACTION_DRAG_CLICK    拖拽点击时
    CHANGE_IDLE: 3,    // L49 ON_ACTION_CHANGE_IDLE   切待机组时
    PARAMETER: 4,      // L50 ON_ACTION_PARAMETER     参数变化时
    DOWN: 5,           // L51 ON_ACTION_DOWN          按下时
    XY_TRIGGER: 6,     // L52 ON_ACTION_XY_TRIGGER    双轴触发
    DRAG_TRIGGER: 7,   // L53 ON_ACTION_DRAG_TRIGGER  拖拽触发
  };

  /* ═══ relation 轴类型（live2d.lua L81-84）═══ */
  const RELATION = {
    DRAG_X: 101,         // L81 relation_type_drag_x
    DRAG_Y: 102,         // L82 relation_type_drag_y
    ACTION_INDEX: 103,   // L83 relation_type_action_index
    IDLE: 104,           // L84 relation_type_idle
  };

  /* ═══ 反查表（数字 → 名字，诊断用）═══ */
  const DRAG_NAME = {};
  for (const k in DRAG) DRAG_NAME[DRAG[k]] = k;
  const ON_ACTION_NAME = {};
  for (const k in ON_ACTION) ON_ACTION_NAME[ON_ACTION[k]] = k;
  const RELATION_NAME = {};
  for (const k in RELATION) RELATION_NAME[RELATION[k]] = k;

  /** @param {number} t @returns {string} 如 'DOWN_ACTION(3)' */
  function dragName(t) {
    const n = DRAG_NAME[t];
    return n ? (n + '(' + t + ')') : ('UNKNOWN(' + t + ')');
  }

  /** 全部 type 的分布统计（HUD/诊断用） */
  function histogram(types) {
    const h = {};
    for (let i = 0; i < (types || []).length; i++) {
      const t = types[i];
      if (t === null || t === undefined) continue;
      h[t] = (h[t] || 0) + 1;
    }
    return h;
  }

  return {
    DRAG, ON_ACTION, RELATION,
    DRAG_NAME, ON_ACTION_NAME, RELATION_NAME,
    dragName, histogram,
    _source: 'live2d.lua L31-53, L81-84',
    _version: 1,
  };
});