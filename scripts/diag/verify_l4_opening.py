#!/usr/bin/env python3
"""L4 开场动作优先级判据（真源 `mainlive2dpainting.lua:314-326`）。

## 真源逐字
```lua
PlayChangeSkinActionIn():
    if live2dChar:IsLoaded() then
        if live2dChar:checkActionExist("change_in") then
            TriggerEvent("event_change_in")       -- ★ 优先级高
        else
            TriggerEvent("event_login")
        end
    else
        _initTriggerAction = {"event_change_in", "event_login"}   -- 未加载完：排队
    end
```

⇒ **有 `change_in` 动作组就走它，否则才是 `login`。**

## 本项目数据（实测）
```
264 个 model3.json：
  含 change_in 动作组：**7 个**（antu_2 / feiteliedadi_4 / jinluhao_3 /
                          mojiaduoer_4 / siwanshi_3 / suweiaitongmeng_3 等）
  含 login 动作组   ：264 个（全部）
```
页面此前无条件 `play('login')` ⇒ 那 7 个模型的开场动作是错的。

## 判据
```
O1  含 change_in 的模型 ⇒ currentGroup === 'change_in'
O2  不含的模型         ⇒ currentGroup === 'login'        ← 阴性对照
O3  __l2OpeningPicked 与 currentGroup 一致               （出口自洽）
```
O2 是区分力所在：若实现成「一律播 change_in」，O2 会红；
若实现成「一律播 login」，O1 会红。
"""
import io
import glob
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper  # noqa: E402

BASE = os.environ.get('GALLERY_BASE', 'http://127.0.0.1:8778/gallery_v2')
LD = os.path.join(ROOT, 'Output', 'Live2D')
ROWS = []


def rec(name, ok, detail):
    ROWS.append({'name': name, 'ok': ok, 'detail': detail})
    print('%s %-34s %s' % ({True: '✅', False: '❌'}.get(ok, '·'), name, detail))


def has_group(model, gname):
    m3 = glob.glob(os.path.join(LD, model, '*.model3.json'))
    if not m3:
        return None
    try:
        j = json.load(io.open(m3[0], encoding='utf-8'))
    except Exception:
        return None
    mots = (j.get('FileReferences') or {}).get('Motions') or {}
    return gname in mots


def pick():
    """挑一个含 change_in 的、一个不含的。"""
    with_in = without_in = None
    for d in sorted(os.listdir(LD)):
        if not os.path.isdir(os.path.join(LD, d)):
            continue
        h = has_group(d, 'change_in')
        if h is None:
            continue
        if h and not with_in:
            with_in = d
        elif (not h) and not without_in:
            without_in = d
        if with_in and without_in:
            break
    return with_in, without_in


def probe(model):
    pg = cdp_helper.open_page(BASE + '?ship=' + model, win=(1200, 900), tag='open')
    try:
        # ★★ 2026-11-15 修：**不能固定 sleep 3.5s**。
        #   实测（antu_2）：change_in 从 0.02s 持续到 ~3.8s，**4.06s 落回 idle**。
        #   旧写法 sleep(3.5) 正好在边界上 ⇒ 模型加载快就采到 idle（假失败）、慢就采到 change_in。
        #   ⇒ 改为**轮询直到开场组出现**（不依赖绝对时间）。
        ok = False
        for _ in range(60):
            time.sleep(0.25)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") != 'y':
                continue
            g = pg.ev("""(()=>{try{const s=window.__l2ModelRef().internalModel.motionManager.state;
              return String((s&&s.currentGroup)||'');}catch(e){return ''}})()""")
            if g in ('change_in', 'login'):
                ok = True
                break
        if not ok:
            return None
        r = pg.ev("""(()=>{try{
          const s=window.__l2ModelRef().internalModel.motionManager.state;
          return JSON.stringify({group:String(s&&s.currentGroup||''),
                                 picked:window.__l2OpeningPicked||null});
        }catch(e){return JSON.stringify({err:String(e)})}})()""")
        return json.loads(r) if r else None
    finally:
        try:
            pg.close()
        except Exception:
            pass


def main():
    print('=== L4 开场动作优先级判据（change_in > login）===')
    a, b = pick()
    print('  含 change_in 样本: %s   不含样本: %s' % (a, b))
    if not a or not b:
        rec('O0 取样本', None, '找不到合适的模型')
        return 1

    # O1：含 change_in ⇒ 播 change_in
    o = probe(a)
    if not o:
        rec('O1 含 change_in 的模型', None, 'not ready')
    else:
        rec('O1 含 change_in 的模型', o.get('group') == 'change_in',
            '%s currentGroup=%s（期望 change_in）' % (a, o.get('group')))
        rec('O3 出口与实况一致', o.get('picked') == o.get('group'),
            'picked=%s currentGroup=%s' % (o.get('picked'), o.get('group')))

    # O2 阴性：不含 ⇒ 仍是 login
    o2 = probe(b)
    if not o2:
        rec('O2 阴性(不含的仍播 login)', None, 'not ready')
    else:
        rec('O2 阴性(不含的仍播 login)', o2.get('group') == 'login',
            '%s currentGroup=%s（期望 login）' % (b, o2.get('group')))

    print()
    print('=' * 74)
    n_ok = sum(1 for r in ROWS if r['ok'] is True)
    n_bad = sum(1 for r in ROWS if r['ok'] is False)
    n_na = sum(1 for r in ROWS if r['ok'] is None)
    print('  通过 %d / 失败 %d / N/A %d' % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, '.diag', 'l4_opening.json')
    io.open(out, 'w', encoding='utf-8').write(
        json.dumps(ROWS, ensure_ascii=False, indent=1))
    print('  落盘: %s' % out)
    return 0 if n_bad == 0 else 1


if __name__ == '__main__':
    sys.exit(main())