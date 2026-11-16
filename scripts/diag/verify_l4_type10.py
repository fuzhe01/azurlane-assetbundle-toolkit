"""L4 type=10 DRAG_ANIMATION_PLAY: progress-threshold trigger inside an idle group.

## True source (live2ddrag.lua:1137-1174)
```lua
elseif type == DRAG_ANIMATION_PLAY then
    name = actionTrigger.trigger_name
    if name == "idle" and trigger_index then name = name .. trigger_index end
    if stateInfo:IsName(name) and l2dIdleIndex == trigger_index then
        allow = false
        if parameter_range then
            GET_PARAMETER(range[1]) -> if range[1] <= v < range[2] then allow = true end
        else allow = true end
        if allow and trigger_rate <= normalTime and not animationPlayApply then
            ACTION_APPLY
            setTriggerActionFlag(false)
            animationPlayApply = true
        end
        return
    end
    if animationPlayApply then animationPlayApply = false end
```
`trigger_rate` = **normalized playback progress** (0..1), NOT a probability.
`normalTime` is the current motion's normalized time.

## Page implementation (gallery_src:12802-12823)
```js
if(_r.parameter_range){ if(!(lo<=pv && pv<hi)) continue; }
const _nt = el/tm.dur;                       // normalized progress
const _rate = _r.trigger_rate ?? 1;
if(_nt >= _rate && __l2AnimApplied !== key){ __l2AnimApplied=key; play(_act); }
```
Same semantics. Read-only exit `__l2Type10Dbg()`.

## ★ 2026-11-15 逐项审查：判据观测信号三版才稳定（结论先于写法）
```
v1 读 __l2Type10Dbg().applied
   ⇒ 该标记在 play() 后 currentGroup 变成动作名时被复位逻辑立刻清 null
   ⇒ 探针永远读不到（假失败）
v2 读产品持久出口 __l2AnimFireN，但用 0.12s 轮询去抓「进度越阈值」那一帧
   ⇒ 触发发生在 play 后第一帧，轮询采不到 ⇒ nt 恒 None（假失败）
v3 用「不匹配组 vs 匹配组」二选一对照，不做逐帧采样
   ⇒ A 播 idle5(不匹配): fireN=0 ; B 播 idle6(匹配): fireN=1, nt=1>=rate
   ⇒ 这才是有区分力的判据
```
教训：瞬态帧不该用轮询抓；用「改一个自变量、看结果翻转」的对照。
产品为此补了持久只读出口 `__l2AnimFireN` / `__l2AnimFireLast`
（一次触发写一次，不受 currentGroup 复位影响）。

## Criteria
```
J1   __l2Type10Dbg 出口存在且列出本模型 type=10 行（含 rate）
J1b  exit lists rows with rate
J2   阴性：播**不匹配** trigger_name 的待机组 ⇒ fireN 不增长
J3   阳性：播**匹配**的待机组并跨过 rate ⇒ fireN 增长，且 fireLast.nt >= rate
J4   进度语义：fireLast.nt >= rate（证明是进度阈值，不是概率随机）
```
J2/J3 成对：只切换「组是否匹配」这一个自变量，结果必须翻转。
"""
import io, json, os, sys, time
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import cdp_helper
BASE = os.environ.get("GALLERY_BASE", "http://127.0.0.1:8778/gallery_v2")
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-46s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def wait_ready(pg):
    for _ in range(40):
        time.sleep(0.8)
        if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == "y":
            time.sleep(2.5); return True
    return False
def dbg(pg):
    r = pg.ev("JSON.stringify(window.__l2Type10Dbg?window.__l2Type10Dbg():null)")
    return json.loads(r) if r and r != 'null' else None
def main():
    print("=== L4 type=10 DRAG_ANIMATION_PLAY (progress threshold) ===")
    cfg = json.load(io.open(os.path.join(ROOT, "Output", "gallery_v2", "ship_l2d_map.json"), encoding="utf-8"))
    pick = None
    for m, rs in cfg.items():
        if not isinstance(rs, list): continue
        if not os.path.isdir(os.path.join(ROOT, "Output", "Live2D", m)): continue
        for r in rs:
            at = r.get("at") or {}
            if at.get("type") == 10 and r.get("action") and isinstance(at.get("trigger_rate"), (int, float)):
                pick = (m, r.get("draw"), r.get("action"), at.get("trigger_rate"), at.get("trigger_index"))
                break
        if pick: break
    if not pick:
        rec("J0 find a type=10 row", None, "none"); return 1
    ship, draw, act, rate, tidx = pick
    print("  sample: %s / %s  action=%s rate=%s trigger_index=%s" % (ship, draw, act, rate, tidx))
    pg = cdp_helper.open_page(BASE + "?ship=" + ship, win=(1200, 900), tag="t10")
    try:
        if not wait_ready(pg):
            rec("J0 ready", None, "not ready"); return 1
        pg.ev("String(window.__l2SetOpt?window.__l2SetOpt('gameMode',false):'x')")
        have = pg.ev("String(typeof window.__l2Type10Dbg)")
        rec("J1 __l2Type10Dbg exit exists", have == "function", "type=%s" % have)
        if have != "function": return 1

        d0 = dbg(pg)
        rows = (d0 or {}).get("rows") or []
        matched = [x for x in rows if x.get("rate") is not None]
        rec("J1b exit lists type=10 rows with rate", len(matched) > 0,
            "%d rows, e.g. %s" % (len(matched), json.dumps(matched[:2], ensure_ascii=False)[:120]))

        # ★ 2026-11-15 第三版（稳定）：不做逐帧采样，用「不匹配组 / 匹配组」对照。
        #   触发是 play 后第一帧的瞬态事件，0.12s 轮询永远采不到那一帧；
        #   改用产品持久出口 __l2AnimFireN，只切换「组是否匹配」这一个自变量。
        groups = pg.ev("JSON.stringify(Object.keys((window.__l2ModelRef().internalModel.motionManager.definitions)||{}))")
        gl = json.loads(groups) if groups else []
        match_grp = 'idle' if tidx in (0, 1, None) else ('idle' + str(tidx))
        # 找一个与 match_grp 不同、且不在任何 type=10 行的 tn+ti 里的待机组当阴性样本
        declared = set()
        for x in rows:
            tn = str(x.get("tn") or '')
            ti = x.get("ti")
            declared.add(tn + (str(ti) if tn == 'idle' and ti else ''))
        other = None
        for g in gl:
            if g.startswith('idle') and g != match_grp and g not in declared:
                other = g; break
        if not other:
            other = 'idle' if 'idle' in gl and match_grp != 'idle' else (gl[0] if gl else None)
        print("  阴性样本组=%s  阳性样本组=%s" % (other, match_grp))

        def reset():
            pg.ev("try{window.__l2AnimFireN=0;window.__l2AnimFireLast=null;}catch(e){}")
        def fire_n():
            return int(pg.ev("String(window.__l2AnimFireN||0)"))
        def fire_last():
            return json.loads(pg.ev("JSON.stringify(window.__l2AnimFireLast||null)") or 'null')

        # J2 阴性：不匹配组
        reset()
        pg.ev("window.__l2play&&window.__l2play(%s)" % json.dumps(other))
        # 2026-11-16: fixed sleep is wrong in BOTH directions here.
        # For a NEGATIVE we must watch the whole window (a trigger firing later
        # would still be a real leak); for a POSITIVE (J3) we must wait until
        # the event actually happens instead of a guessed duration.
        n_neg = 0
        _t0 = time.time()
        while time.time() - _t0 < 2.4:
            time.sleep(0.25)
            n_neg = fire_n()
            if n_neg > 0:
                break
        rec("J2 阴性: 不匹配 trigger_name 的组不触发", n_neg == 0,
            "播 %s ⇒ fireN=%s（期望 0）" % (other, n_neg))

        # J3 阳性：匹配组，等到跨过 rate（该 idle 组时长通常 3~5s）
        reset()
        pg.ev("window.__l2play&&window.__l2play(%s)" % json.dumps(match_grp))
        n_pos = 0
        _t1 = time.time()
        while time.time() - _t1 < 8.0:
            time.sleep(0.3)
            n_pos = fire_n()
            if n_pos > 0:
                break
        fl = fire_last()
        rec("J3 阳性: 匹配组跨过 rate 触发", n_pos > 0,
            "播 %s ⇒ fireN=%s fireLast=%s" % (match_grp, n_pos, fl))
        # J4 进度语义：触发时归一化进度必须 >= rate
        nt_at_fire = (fl or {}).get("nt")
        rec("J4 触发进度 >= rate（非概率随机）",
            isinstance(nt_at_fire, (int, float)) and nt_at_fire >= float(rate),
            "fireLast.nt=%s rate=%s" % (nt_at_fire, rate))
    finally:
        try: pg.close()
        except Exception: pass
    print(); print("=" * 74)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, ".diag", "l4_type10.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(ROWS, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())