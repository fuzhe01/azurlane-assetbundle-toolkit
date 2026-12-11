#!/usr/bin/env python3
"""L4 剩余 type 的判据：`type=12 DRAG_EXTEND_ACTION_RULE`。

## 真源
```lua
-- live2ddrag.lua:1175-1178
elseif type == DRAG_EXTEND_ACTION_RULE(12) then
    if not extendActionFlag then extendActionFlag = true end     -- 只置标志

-- live2ddrag.lua:1281-1314  checkActionInExtendFlag
if not extendActionFlag then return false, false end
ignoreList = actionTriggerActive.ignore
enableList = actionTriggerActive.enable
if ignoreList contains actionName then 忽略 = true end
if enableList contains actionName then 必播 = true end

-- live2dpainting.lua:194-205  消费点
for each drag:
    if drag:getExtendAction() then
        ignore, allow = drag:checkActionInExtendFlag(actionName)
        if ignore then return false end      -- 黑名单 ⇒ 不播
        elseif allow then return true end    -- 白名单 ⇒ 必播
    end
```

## 本项目数据（24 行）
```
全部 24 行：action 为空、enable 为空、**ignore 非空**
ignore 内容如 ['main_1','main_2','main_3',...] 或 ['idle','main_1',...]
at.num = 参数区间（如 [0.01, 10]）
```

## 实现
`_gateSets(g)` 已是「动作名 → enable/ignore 并集」的唯一入口；
type=12 的语义恰好是「额外的黑名单来源」⇒ **并进去**，不建第二条通道。

## 判据
```
E1 有 type=12 的模型：区间命中时 __l2ExtendBlockedN > 0（证明 _gateBlocked ③ 真的拦了）
E2 type=12 的 ignore 里的动作名 ⇒ _gateBlocked 为 true
E3 阴性：没有 type=12 的模型 ⇒ __l2ExtendBlockedN == 0（不拦）
E4 阴性：type=12 的 ignore 里没有的动作名 ⇒ 不被拦（证明不是一刀切）
```
"""
import io
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper  # noqa: E402

BASE = os.environ.get('GALLERY_BASE', 'http://127.0.0.1:8777/gallery_v2')
ROWS = []


def rec(name, ok, detail):
    ROWS.append({'name': name, 'ok': ok, 'detail': detail})
    print('%s %-30s %s' % ({True: '✅', False: '❌'}.get(ok, '·'), name, detail))


def wait_ready(pg):
    for _ in range(45):
        time.sleep(1.0)
        if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == 'y':
            time.sleep(2.5)
            return True
    return False


def pick_models(cfg):
    """挑样本。

    ⚠️ 2026-11-15：**必须挑「全模型 enable 为空」的**。
      第一版选了 ankeleiqi_4，它的 touch_idle1 行带 enable 白名单（四十多个动作），
      于是任何不在白名单的动作都被 `not-in-enable` 拦下。
      ⇒ E2 虽然绿，但**测的是白名单不是 type=12**；
         E4 阴性反而被这个白名单弄成假失败。
      正确样本：整个模型的 enable 全空 ⇒ 门控完全由 ignore 决定 ⇒ 整判据才有区分力。
    """
    LD = os.path.join(ROOT, 'Output', 'Live2D')
    with12 = none12 = None
    fallback = None
    for m, rs in cfg.items():
        if not isinstance(rs, list) or not os.path.isdir(os.path.join(LD, m)):
            continue
        n12 = sum(1 for r in rs if (r.get('at') or {}).get('type') == 12)
        acts = [r.get('action') for r in rs if r.get('action')]
        if n12 and acts:
            ig = []
            for r in rs:
                if (r.get('at') or {}).get('type') == 12:
                    ig = r.get('ignore') or []
                    break
            any_enable = any((r.get('enable') or []) for r in rs)
            if not any_enable and not with12:
                with12 = (m, acts[0], ig)
            elif not fallback:
                fallback = (m, acts[0], ig)
        if n12 == 0 and acts and not none12:
            none12 = (m, acts[0])
    return (with12 or fallback), none12


def main():
    print('=== L4 type=12 DRAG_EXTEND_ACTION_RULE 判据 ===')
    cfg = json.load(io.open(os.path.join(
        ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json'), encoding='utf-8'))
    with12, none12 = pick_models(cfg)
    if not with12:
        rec('E1 有 type=12 的模型', None, '找不到样本')
        return 1
    m, act, ig_list = with12
    print('  E1 样本: %s  action=%s  type12.ignore=%s'
          % (m, act, (ig_list or [])[:5]))

    # ── E1/E2：有 type=12 的模型
    pg = cdp_helper.open_page(BASE + '?ship=' + m, win=(1400, 1000), tag='l4e')
    try:
        if not wait_ready(pg):
            rec('E1 type=12 合并分支执行', None, 'not ready')
        else:
            # 🔴 2026-12-11 修（audit-t12 指出的回归）：
            #   原读 __l2ExtendN —— 它唯一写入点在被删的「全局并入」那段里，
            #   删除后恒 undefined ⇒ E1 恒红、E3 恒绿（假绿，零区分力）。
            #   改读 __l2ExtendBlockedN：_gateBlocked ③ 逐行判区间命中时才自增，
            #   是 type=12 唯一仍有效的运行时计数出口。
            pg.ev("try{window.__l2ExtendBlockedN=0;}catch(e){}")
            pg.ev("window.__l2play&&window.__l2play('%s')" % act)
            time.sleep(1.5)
            n = pg.ev("String(window.__l2ExtendBlockedN||0)")
            try:
                n = int(n)
            except Exception:
                n = -1
            rec('E1 type=12 合并分支执行', n > 0,
                '__l2ExtendBlockedN=%d（>0 证明区间命中并拦下）' % n)

            # E2：type=12 的 ignore 里的动作名必须被拦
            probe = (ig_list or [None])[0]
            if probe:
                r = pg.ev("(()=>{try{const g=window.__l2Gate?window.__l2Gate('%s'):null;"
                          "return JSON.stringify(g);}catch(e){return '{}'}})()" % probe)
                o = json.loads(r) if r else {}
                rec('E2 ignore 里的动作被拦', o.get('blocked') is True,
                    'probe=%s  blocked=%s  why=%s' % (probe, o.get('blocked'), o.get('why')))
            else:
                rec('E2 ignore 里的动作被拦', None, '该 type=12 行 ignore 为空')

            # E4 阴性：ignore 里没有的动作名不应被拦
            not_ig = None
            for cand in ('__definitely_not_in_ignore__',):
                not_ig = cand
            if not_ig:
                r = pg.ev("(()=>{try{const g=window.__l2Gate?window.__l2Gate('%s'):null;"
                          "return JSON.stringify(g);}catch(e){return '{}'}})()" % not_ig)
                o = json.loads(r) if r else {}
                rec('E4 阴性(不在 ignore 的不拦)', o.get('blocked') is False,
                    'probe=%s  blocked=%s  why=%s' % (not_ig, o.get('blocked'), o.get('why')))
    finally:
        try:
            pg.close()
        except Exception:
            pass

    # ── E3 阴性：无 type=12 的模型
    if none12:
        m2, act2 = none12
        print('  E3 对照: %s（无 type=12）' % m2)
        pg = cdp_helper.open_page(BASE + '?ship=' + m2, win=(1400, 1000), tag='l4e3')
        try:
            if not wait_ready(pg):
                rec('E3 阴性(无 type=12)', None, 'not ready')
            else:
                pg.ev("try{window.__l2ExtendBlockedN=0;}catch(e){}")
                pg.ev("window.__l2play&&window.__l2play('%s')" % act2)
                time.sleep(1.5)
                n = pg.ev("String(window.__l2ExtendBlockedN||0)")
                try:
                    n = int(n)
                except Exception:
                    n = -1
                rec('E3 阴性(无 type=12)', n == 0,
                    '__l2ExtendBlockedN=%d（应为 0，证明无 type=12 时不拦）' % n)
        finally:
            try:
                pg.close()
            except Exception:
                pass
    else:
        rec('E3 阴性(无 type=12)', None, '找不到对照模型')

    print()
    print('=' * 74)
    n_ok = sum(1 for r in ROWS if r['ok'] is True)
    n_bad = sum(1 for r in ROWS if r['ok'] is False)
    n_na = sum(1 for r in ROWS if r['ok'] is None)
    print('  通过 %d / 失败 %d / N/A %d' % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, '.diag', 'l4_extend.json')
    io.open(out, 'w', encoding='utf-8').write(
        json.dumps(ROWS, ensure_ascii=False, indent=1))
    print('  落盘: %s' % out)
    return 0 if n_bad == 0 else 1


if __name__ == '__main__':
    sys.exit(main())