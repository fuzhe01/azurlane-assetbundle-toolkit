/* ============================================================
 * l2d_uictrl.js — 序列播放 / 暂停控制（页面交互状态机）
 *
 * 拆分动机（2026-12-07）：`stepSeqAll` / `l2SetPaused` 是两个**交互控制函数**，
 * 依赖大量页面级状态（seqAllOn/seqAllIdx/seqAllT、l2Paused/l2PauseT0/l2HeldMs/
 * l2TinG、amb/rest/snapHold…）。这些状态被**多处外部读写**
 * （stopSeqAll、onclick、ticker、其它函数），**所有权必须留在页面**，
 * 本模块只承载逻辑，全部通过访问器注入。
 *
 * ⚠️ 本批是"高耦合短函数"的特例：10~13 行函数 + 8~14 个状态。
 *    拆的判据是「逻辑可独立 + 访问器能稳定注入」，不是「行数少」。
 *
 * 依赖契约：全部 getter/setter，延迟求值（工厂创建时不执行，避免 TDZ——
 *   例如 `rest` 在页面里定义得比 `l2SetPaused` 晚）。
 * ============================================================ */
(function (global) {
  'use strict';

  /**
   * 顺序播放（seqAll）：按下后按组列表逐个播放，组间间隔 intervalMs。
   *
   * deps:
   *   isOn()        -> seqAllOn（是否处于顺序播放）
   *   getIdx()/setIdx(v)  -> seqAllIdx（当前组下标）
   *   getTimer()/setTimer(v) -> seqAllT（setTimeout 句柄，stopSeqAll 要 clear）
   *   getGroups()   -> 组列表
   *   play(g)       -> 播放某组（返回是否成功）
   *   getSel()      -> 组选择器（sel.value）
   *   stop()        -> stopSeqAll(btn)（外部已实现，负责重置 isOn/timer）
   *   intervalMs()  -> 组间间隔毫秒
   */
  function createSeqCtrl(deps) {
    const D = deps || {};
    const isOn = D.isOn || (() => false);
    const getIdx = D.getIdx || (() => 0);
    const setIdx = D.setIdx || (() => {});
    const getTimer = D.getTimer || (() => 0);
    const setTimer = D.setTimer || (() => {});
    const getGroups = D.getGroups || (() => []);
    const play = D.play || (() => false);
    const getSel = D.getSel || (() => null);
    const stop = D.stop || (() => {});
    const intervalMs = D.intervalMs || (() => 6000);

    const stepSeqAll = () => {
      if (!isOn()) return;
      if (getIdx() >= getGroups().length) {
        stop();
        const pill = document.getElementById('l2Hit');
        if (pill) pill.textContent = '顺序播放完毕（' + getGroups().length + ' 组）';
        return;
      }
      const g = getGroups()[getIdx()];
      if (play(g)) {
        getSel().value = g;
        const pill = document.getElementById('l2Hit');
        if (pill) pill.textContent = g + '  [' + (getIdx() + 1) + '/' + getGroups().length + ' ] ▸ 顺序播放';
      }
      setIdx(getIdx() + 1);
      setTimer(setTimeout(stepSeqAll, intervalMs()));
    };

    return { stepSeqAll };
  }

  /**
   * 暂停/继续：切换模型自动更新，并维护「冻结时长」与三层外挂的起始时间。
   *
   * deps:
   *   getPaused()/setPaused(v)  -> l2Paused
   *   getPauseT0()/setPauseT0(v) -> l2PauseT0（暂停开始时刻）
   *   getHeldMs()/setHeldMs(v)    -> l2HeldMs（累计冻结时长）
   *   getGroupT0()                -> l2GroupT0（当前组起点时刻）
   *   getTinG()/setTinG(v)        -> l2TinG（当前组已播秒数）
   *   getMdl()                    -> mdl（设 autoUpdate）
   *   getMM()                     -> mm（读 currentGroup）
   *   getSel()                    -> sel（读 value）
   *   getAmb()/setAmbT0(v)       -> amb / ambT0（环境层）
   *   getRest()/setRestT0(v)     -> rest / rest.t0（残留复位）
   *   getSnapHold()/setSnapHoldT0(v) -> snapHold / snapHold.t0（开关钉住）
   *   now()                       -> l2Now（当前时刻 ms）
   */
  function createPauseCtrl(deps) {
    const D = deps || {};
    const getPaused = D.getPaused || (() => false);
    const setPaused = D.setPaused || (() => {});
    const getPauseT0 = D.getPauseT0 || (() => 0);
    const setPauseT0 = D.setPauseT0 || (() => {});
    const getHeldMs = D.getHeldMs || (() => 0);
    const setHeldMs = D.setHeldMs || (() => {});
    const getGroupT0 = D.getGroupT0 || (() => 0);
    const getTinG = D.getTinG || (() => 0);
    const setTinG = D.setTinG || (() => {});
    const getMdl = D.getMdl || (() => null);
    const getMM = D.getMM || (() => null);
    const getSel = D.getSel || (() => null);
    const getAmb = D.getAmb || (() => null);
    const getAmbT0 = D.getAmbT0 || (() => 0);
    const setAmbT0 = D.setAmbT0 || (() => {});
    const getRest = D.getRest || (() => null);
    const setRestT0 = D.setRestT0 || (() => {});
    const getSnapHold = D.getSnapHold || (() => null);
    const setSnapHoldT0 = D.setSnapHoldT0 || (() => {});
    const now = D.now || (() => performance.now());

    const l2SetPaused = async (on) => {
      if (!!on === getPaused()) return;
      const btn = document.getElementById('l2Pause'),
        info = document.getElementById('l2PauseInfo');
      setPaused(!!on);
      getMdl().autoUpdate = !getPaused();
      btn.classList.toggle('on', getPaused());
      btn.textContent = getPaused() ? '继续' : '暂停';
      if (getPaused()) {
        setPauseT0(performance.now());
        const g = (getMM().state && getMM().state.currentGroup) || getSel().value || 'na';
        setTinG((now() - getGroupT0()) / 1000);
        info.style.display = '';
        info.textContent = '已冻结 ' + g + ' 第 ' + getTinG().toFixed(2) + 's';
        return;
      }
      const held = performance.now() - getPauseT0();
      setPauseT0(0);
      setHeldMs(getHeldMs() + held);
      if (getAmb()) setAmbT0(getAmbT0() + held);
      if (getRest()) setRestT0(getRest().t0 + held);
      if (getSnapHold()) setSnapHoldT0(getSnapHold().t0 + held);
      info.style.display = 'none';
    };

    return { l2SetPaused };
  }

  global.L2DUICtrl = { createSeqCtrl, createPauseCtrl, _version: 1 };
})(typeof window !== 'undefined' ? window : globalThis);
