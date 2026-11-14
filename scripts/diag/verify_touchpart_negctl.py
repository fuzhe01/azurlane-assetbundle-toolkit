#!/usr/bin/env python3
"""阴性对照：`GetTouchPart()` 按坐标判定的**区分力**验证（2026-11-14 修复后新增）。

## 背景
`GetTouchPart()` 旧实现只看「TouchSpecial/Head/Body 三个 drawable 是否可见」：
```js
if(core.getDrawableDynamicFlagIsVisible(di)) return i+1;   // 不看坐标 ⇒ 恒真
```
实测 `feiteliekaer_4` 上在画布**任意位置**（左上/正中/右下）都返回 **1**
⇒ `index.html` 空白分支的 `if(_isTouchPart) return;` 恒成立
⇒ **点空白播不出 main_***（池子 pool=["main_2","main_1","main_3"] 非空却从不播）。

修复：改为按 `_lastPointer` + `localHit()` 判「点中的是不是三个部位之一」。

## 本脚本的四条判据（缺任一条 ⇒ 判据无区分力）
```
① 阳性   : 点画布四角空白 ⇒ 必须播出 main_*（且多次出现不同 main_N）
② 阴性A  : 点真实动作区     ⇒ 必须播该区动作，**不得**播 main_*
③ 阴性B  : GetTouchPart() 在空白 vs 非空白处必须给出**不同**返回值（证明按坐标判）
④ 阴性C  : 直接调产品出口 `__l2SetPointer` 设到空白，`__l2GetTouchPart()` 必须为 0
```

用法：
  py -3 scripts/diag/verify_touchpart_negctl.py
  py -3 scripts/diag/verify_touchpart_negctl.py --model ougen_8
"""
import argparse
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')

BASE = os.environ.get('GALLERY_BASE', 'http://127.0.0.1:8778/gallery_v2')


def jl(s, d=None):
    try:
        return json.loads(s) if isinstance(s, str) else (s if s is not None else d)
    except Exception:
        return d


def gname(pg):
    return str(pg.ev("(()=>{try{const d=window.__l2Type10Dbg?window.__l2Type10Dbg():null;"
                     "return d?String(d.group||''):'?'}catch(e){return 'ERR'}})()") or '')


def pill(pg):
    return str(pg.ev("(()=>{const p=document.getElementById('l2Hit');"
                     "return p?(p.textContent||''):''})()") or '')


def click(pg, x, y, hold=0.05):
    pg.cmd('Input.dispatchMouseEvent',
           {'type': 'mousePressed', 'x': x, 'y': y, 'button': 'left',
            'clickCount': 1, 'buttons': 1})
    time.sleep(hold)
    pg.cmd('Input.dispatchMouseEvent',
           {'type': 'mouseReleased', 'x': x, 'y': y, 'button': 'left',
            'clickCount': 1, 'buttons': 1})
    time.sleep(0.9)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='feiteliekaer_4')
    ap.add_argument('--out', default='')
    a = ap.parse_args()

    import cdp_helper
    import cdp_wait  # noqa: F401

    pg = cdp_helper.open_page(BASE + '?ship=' + a.model, win=(1400, 1000), tag='tpnc')
    rows = []
    try:
        ok = False
        for _ in range(40):
            time.sleep(1.2)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == 'y':
                ok = True
                break
        if not ok:
            print('⊘ 页面未就绪')
            return 3
        time.sleep(2.5)
        pg.ev("window.__l2play&&window.__l2play('idle')")
        time.sleep(1.5)

        box = jl(pg.ev("""(()=>{try{
          const w=document.querySelector('#l2wrap')||document.querySelector('canvas');
          const r=w.getBoundingClientRect();
          return JSON.stringify({l:Math.round(r.left),t:Math.round(r.top),
            w:Math.round(r.width),h:Math.round(r.height)});
        }catch(e){return JSON.stringify({err:String(e)})}})()"""), {})
        print('模型 %s  画布 %s' % (a.model, json.dumps(box, ensure_ascii=False)))
        if not box.get('w'):
            print('⊘ 画布不可用')
            return 3

        # ── ① 阳性：四角空白必须播 main_*
        print()
        print('=== ① 阳性：点四角空白 ⇒ 必须播 main_* ===')
        got = []
        # ⚠️ 采样点**避开画布底部**（y>0.92）：那里压着画廊自己的工具栏
        #    （实测 y=808 时事件目标是 `l2AreasBtn`，onUp 根本收不到事件）
        #    ⇒ 那是画廊 UI 遮挡，不是真源行为差异，不该混进判据
        for fx, fy in ((0.02, 0.02), (0.98, 0.02), (0.02, 0.88), (0.98, 0.88),
                       (0.02, 0.5), (0.98, 0.5)):
            x = int(box['l'] + box['w'] * fx)
            y = int(box['t'] + box['h'] * fy)
            pg.ev("window.__l2play&&window.__l2play('idle')")
            time.sleep(0.7)
            click(pg, x, y)
            g = gname(pg)
            got.append(g)
            print('  (%.2f,%.2f) → 组=%-8s pill=%s' % (fx, fy, g, pill(pg)))
        v1 = all(g.startswith('main') for g in got)
        v1b = len(set(got)) >= 2
        print('  ⇒ ①a 全播main: %s ｜ ①b 有随机(≥2种): %s'
              % ('PASS' if v1 else 'FAIL', 'PASS' if v1b else 'FAIL'))
        rows.append({'kind': 'positive_blank', 'verdict': v1 and v1b,
                     'groups': got})

        # ── ② 阴性A：真实动作区不得播 main_*
        print()
        print('=== ② 阴性A：点真实动作区 ⇒ 不得播 main_* ===')
        neg_ok = True
        tried = 0
        acts = jl(pg.ev("""(()=>{try{
          const rows=(window.__l2Rows&&window.__l2Rows())||[];
          return JSON.stringify(rows.filter(r=>r.draw && r.action && r.at
            && r.at.type===2).slice(0,5).map(r=>r.draw));
        }catch(e){return JSON.stringify({err:String(e)})}})()"""), [])
        for d in (acts if isinstance(acts, list) else []):
            c = jl(pg.ev("""(()=>{try{
              const arr=(window.__l2Areas&&window.__l2Areas())||[];
              const w=%r.toLowerCase();
              const x=arr.find(o=>String(o.draw||o.name||'').toLowerCase()===w);
              return JSON.stringify(x?{cx:x.cx,cy:x.cy}:{err:'no area'});
            }catch(e){return JSON.stringify({err:String(e)})}})()""" % d), {})
            if c.get('cx') is None:
                continue
            tried += 1
            pg.ev("window.__l2play&&window.__l2play('idle')")
            time.sleep(0.7)
            click(pg, c['cx'], c['cy'])
            g = gname(pg)
            bad = g.startswith('main')
            if bad:
                neg_ok = False
            print('  %-14s → 组=%-10s %s' % (d, g, 'FAIL(误判空白)' if bad else 'PASS'))
        if tried == 0:
            print('  ⚠️ 无可测动作区 ⇒ 本条 N/A（不计入）')
            rows.append({'kind': 'neg_action_area', 'verdict': None})
        else:
            rows.append({'kind': 'neg_action_area', 'verdict': neg_ok})

        # ── ③ 阴性B：GetTouchPart 在空白 vs 非空白必须不同
        print()
        print('=== ③ 阴性B：GetTouchPart 按坐标区分（不得恒同值）===')
        vals = {}
        # ⚠️ 2026-11-14：**必须用 16:9 子矩形取点**，不能用整个视口比例。
        #    同构模式（letterbox）下视口 1049×779 里内容只占 1049×590（上下各 94.5 黑边），
        #    `h*0.85` 会落在**下黑边** ⇒ localHit=None ⇒ 恒同值 ⇒ 误报 FAIL。
        #    （这同时反证了 letterbox 真的生效。）
        _sr = jl(pg.ev("JSON.stringify(window.__l2SubRect?window.__l2SubRect():null)"), None)
        if _sr and _sr.get('h'):
            _ox, _oy = _sr.get('ox', 0), _sr.get('oy', 0)
            _w, _h = _sr['w'], _sr['h']
        else:
            _ox, _oy, _w, _h = 0, 0, box['w'], box['h']
        # 「非空白」样本必须是**真的命中了三个触摸部位**的点，否则这条判据退化成
        # 「三个空白点都返回 0」——那是恒同值，测不出区分力。
        _hits = jl(pg.ev("""(()=>{const w=document.querySelector('#l2wrap');
          const r=w.getBoundingClientRect();const out=[];
          for(let y=r.top+3;y<r.top+r.height&&out.length<2;y+=8)
            for(let x=r.left+3;x<r.left+r.width&&out.length<2;x+=8){
              const L=window.__l2LocalHitAll(x,y)||[];
              if(L.some(o=>['touchhead','touchbody','touchspecial']
                            .includes(String(o.name).toLowerCase())))
                out.push([Math.round(x),Math.round(y)]);}
          return JSON.stringify(out)})()"""), [])
        probes = [('左上空白', int(box['l'] + _ox + 10), int(box['t'] + _oy + 10))]
        for i, hp in enumerate(_hits[:2]):
            probes.append(('命中部位%d' % (i+1), hp[0], hp[1]))
        for nm, x, y in probes:
            click(pg, x, y, hold=0.02)
            v = pg.ev("(()=>{try{return String(window.__l2GetTouchPart"
                      "?window.__l2GetTouchPart():'no-fn')}catch(e){return 'ERR'}})()")
            # ⚠️ 不能用裸 `localHit` —— 它是 renderLive2D 内的闭包，页面作用域不可见
            #    （`typeof localHit` ⇒ 'undefined' ⇒ 恒 null，本轮踩到）。
            #    用能工作的出口 `__l2LocalHitAll`，取第一个名字作为命中结果。
            lh = jl(pg.ev("(()=>{try{const L=window.__l2LocalHitAll(%d,%d)||[];"
                          "return JSON.stringify({hit:(L[0]&&L[0].name)||null,n:L.length})}"
                          "catch(e){return JSON.stringify({err:String(e)})}})()"
                         % (x, y)), {})
            vals[nm] = str(v)
            print('  %-8s → GetTouchPart=%-4s localHit=%s' % (nm, str(v), lh.get('hit')))
        distinct = len(set(vals.values())) > 1
        print('  ⇒ %s（返回值集合 %s）'
              % ('PASS（有区分）' if distinct else 'FAIL（恒同值 ⇒ 无区分力）',
                 sorted(set(vals.values()))))
        rows.append({'kind': 'neg_distinct', 'verdict': distinct, 'vals': vals})

        # ── ④ 阴性C：__l2SetPointer 直接设空白 ⇒ GetTouchPart 必须 0
        print()
        print('=== ④ 阴性C：__l2SetPointer 设到空白 ⇒ GetTouchPart 必须为 0 ===')
        r4 = pg.ev("""(()=>{try{
          if(typeof window.__l2SetPointer!=='function') return 'NO_EXIT';
          window.__l2SetPointer(%d, %d);
          const a=String(window.__l2GetTouchPart?window.__l2GetTouchPart():'no-fn');
          window.__l2SetPointer(%d, %d);
          const b=String(window.__l2GetTouchPart?window.__l2GetTouchPart():'no-fn');
          return JSON.stringify({blank:a, center:b});
        }catch(e){return 'ERR '+e}})()"""
                  % (int(box['l'] + 10), int(box['t'] + 10),
                     int(box['l'] + box['w'] * 0.5), int(box['t'] + box['h'] * 0.5)))
        d4 = jl(r4, {})
        if isinstance(d4, dict) and d4.get('blank') is not None:
            v4 = (str(d4.get('blank')) == '0')
            print('  空白=%s 中心=%s ⇒ %s'
                  % (d4.get('blank'), d4.get('center'), 'PASS' if v4 else 'FAIL'))
        else:
            v4 = None
            print('  ⊘ 出口不可用：%s' % str(r4)[:80])
        rows.append({'kind': 'neg_setpointer', 'verdict': v4})

        print()
        print('=' * 78)
        bad = [r for r in rows if r.get('verdict') is False]
        na = [r for r in rows if r.get('verdict') is None]
        for r in rows:
            print('  %-18s %s' % (r['kind'],
                                   'PASS' if r['verdict'] else
                                   ('N/A' if r['verdict'] is None else 'FAIL')))
        print('  ---- FAIL %d ｜ N/A %d ----' % (len(bad), len(na)))
        if a.out:
            json.dump({'model': a.model, 'at': time.strftime('%Y-%m-%dT%H:%M:%S'),
                       'rows': rows, 'box': box},
                      open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            print('  落盘: %s' % a.out)
        return 0 if not bad else 1
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
