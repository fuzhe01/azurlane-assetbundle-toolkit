/* ============================================================
 * l2d_param_flag.js — 参数写回判定内核（纯函数，无副作用）
 *
 * 拆分动机（2026-12-16，三条方案完整重构 · 方案①）：
 *   把散落在 index.html stateApply（1549 行大函数）里的
 *   `_parameterUpdateFlag` 判定抽成**纯函数 + 查表**，让
 *     · 判定逻辑可被 node 单测逐分支覆盖（8 分支，不依赖浏览器）
 *     · 方案②的 stateStore 与方案③的每帧写回层共用同一份判定
 *   ⇒ 这是"建模层"的地基：先让"什么参数该每帧写"变成可枚举判据。
 *
 * 真源依据：docs/LIVE2D_MECHANISM_SPEC.md §1.16（L631-665）与 §1.20（枚举表 L44-97）
 *   updateParameterUpdateFlag:
 *     if type == DRAG_CLICK_ACTION(2)            → true
 *     elseif type == DRAG_RELATION_IDLE(5):
 *         不在播放                                → true
 *         在播且 actionName ∉ remove_com_list     → true
 *         在播且 actionName ∈ remove_com_list     → false (+ changeParameComAble(false))
 *     elseif type ∈ {8,7,10,13,14,15}             → true
 *     else                                        → false
 *   合并 updateDrag(L711 无条件置 true，但 L689-691 无 offset 早退):
 *     拖动态 + 有 offset → true；拖动态 + 无 offset → false（早退，交给 motion）
 *
 *   ★ _parameterUpdateFlag=true 的 type 只有: 2,8,7,10,13,14,15（+ type5 动态）
 *   ⇒ 1/3/4/6/9/11/12/16/nil 都不写参数（纯触发/记账）。
 *
 * 依赖：无。浏览器挂 window.L2DParamFlag，node 走 module.exports。
 * ============================================================ */
(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  root.L2DParamFlag = api;
})(typeof window !== 'undefined' ? window : globalThis, function () {
  'use strict';

  /* actionTrigger.type 常量（真源 live2dpainting.lua L44-97） */
  const TYPE = Object.freeze({
    DRAG_TIME_ACTION: 1,
    DRAG_CLICK_ACTION: 2,
    DRAG_DOWN_ACTION: 3,
    DRAG_RELATION_XY: 4,
    DRAG_RELATION_IDLE: 5,
    DRAG_CLICK_MANY: 6,
    DRAG_LISTENER_EVENT: 7,
    DRAG_DOWN_TOUCH: 8,
    DRAG_CLICK_PARAMETER: 9,
    DRAG_ANIMATION_PLAY: 10,
    DRAG_CLICK_RANGE: 11,
    DRAG_EXTEND_ACTION_RULE: 12,
    DRAG_WITH_PARAMETER_MOVE: 13,
    DRAG_MOVE_DOWN_UP: 14,
    DRAG_GAME_XIAQI: 15,
    DRAG_GAME_XIAQI_RESULT: 16,
  });

  /* 无条件 true 的 type（§1.16 第 1、3 分支） */
  const FLAG_TRUE_TYPES = Object.freeze([2, 7, 8, 10, 13, 14, 15]);
  /* 明确不写参数的 type（纯触发/记账/结果）—— §1.20 注 */
  const FLAG_FALSE_TYPES = Object.freeze([1, 3, 4, 6, 9, 11, 12, 16]);
  /* 唯一动态分支 */
  const TYPE_RELATION_IDLE = 5;

  function normalizeType(t) {
    if (t === null || t === undefined || t === '') return null;
    const n = Number(t);
    return isFinite(n) ? n : null;
  }

  /**
   * 真源 updateParameterUpdateFlag 的纯函数等价。
   * @param {object} input
   *   - type            actionTrigger.type
   *   - dragging        是否处于拖动态（updateDrag 被调用）
   *   - hasOffset       拖动是否有 offsetX/offsetY（无则 L689-691 早退）
   *   - playing         是否有正在播的动作
   *   - playingAction   正在播的动作名
   *   - removeComList   type=5 的 remove_com_list（动作名数组）
   * @returns {{flag:boolean, reason:string, detachCom?:boolean}}
   */
  function computeParameterUpdateFlag(input) {
    const o = input || {};
    const type = normalizeType(o.type);

    /* 分支 A：拖动态优先（updateDrag L711），无 offset 早退（L689-691） */
    if (o.dragging === true) {
      return o.hasOffset === true
        ? { flag: true, reason: 'drag_with_offset' }
        : { flag: false, reason: 'drag_no_offset_early_return' };
    }

    /* 分支 B：type=2 DRAG_CLICK_ACTION —— 符纸行，恒 true */
    if (type === TYPE.DRAG_CLICK_ACTION) {
      return { flag: true, reason: 'type2_drag_click' };
    }

    /* 分支 C：type=5 DRAG_RELATION_IDLE —— 三态 */
    if (type === TYPE_RELATION_IDLE) {
      if (!o.playing) return { flag: true, reason: 'type5_not_playing' };
      const list = Array.isArray(o.removeComList)
        ? o.removeComList.map(String) : [];
      if (o.playingAction != null && list.indexOf(String(o.playingAction)) >= 0) {
        return { flag: false, reason: 'type5_in_remove_list', detachCom: true };
      }
      return { flag: true, reason: 'type5_playing_not_in_list' };
    }

    /* 分支 D：无条件 true 白名单（8/7/10/13/14/15） */
    if (type !== null && FLAG_TRUE_TYPES.indexOf(type) >= 0) {
      return { flag: true, reason: 'type_whitelist_' + type };
    }

    /* 分支 E/F：其余（含明确 false 表、nil）→ false */
    return {
      flag: false,
      reason: type === null ? 'type_nil' : 'type_false_' + type,
    };
  }

  /**
   * 方案③的 type 白名单：决定哪一类状态参数有资格进"每帧写回层"。
   * 核心作用 = 挡住纯记账参数（type 3/4/6/9/11/12 等）漏进叠加层。
   *
   * 行为数据 l2d_behavior.stateParams[*] 没有 type 字段，只有
   * {origin, writtenBy, endValues}；故无 type 时按"有真实写值证据"回退。
   *
   * @param {object} row 状态参数行（可带 type / actionTriggerType / origin / endValues / writtenBy）
   * @returns {boolean}
   */
  function writesParam(row) {
    const r = row || {};
    const rawType = (r.type !== undefined && r.type !== null)
      ? r.type : r.actionTriggerType;
    const type = normalizeType(rawType);
    if (type !== null) {
      if (FLAG_FALSE_TYPES.indexOf(type) >= 0) return false;
      if (type === TYPE_RELATION_IDLE || FLAG_TRUE_TYPES.indexOf(type) >= 0) return true;
      return false;
    }
    /* 数据驱动回退：真实写值证据（动作曲线末值 / writer 列表） */
    if (r.origin === 'motion_curve') return true;
    if (r.endValues && typeof r.endValues === 'object' &&
        Object.keys(r.endValues).length > 0) return true;
    if (Array.isArray(r.writtenBy) && r.writtenBy.length > 0) return true;
    return false;
  }

  /**
   * 最小闭环阶段：owner 授予 = "这个动作是否是该参数的 writer"。
   * 真源 type=2 点击符纸即写末值；行为数据用 endValues 的键表达 writer 集合。
   * 抽成纯函数是为了让判定集中、可测，页面统一调用它（不再各写各的 hasOwnProperty）。
   */
  function isWriterAction(endValues, action) {
    if (!endValues || typeof endValues !== 'object' || action == null) return false;
    return Object.prototype.hasOwnProperty.call(endValues, String(action));
  }

  return {
    TYPE, FLAG_TRUE_TYPES, FLAG_FALSE_TYPES, TYPE_RELATION_IDLE,
    normalizeType, computeParameterUpdateFlag, writesParam, isWriterAction,
    _version: 1,
  };
});
