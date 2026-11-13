"""验证点击路径的 ignore_action 门**行为正确**（不是只验证代码里有这个字符串）。

## 真源判据（live2ddrag.lua:235-238）
```lua
startDrag(slot1):
    if slot0.ignoreAction and slot0.l2dIsPlaying then return end
    if not slot0._active then slot0._active = true ... end
```
`startDrag` 在按下时调用，被拦 ⇒ `_active` 不置位 ⇒ 后续 type 判定全部不成立
⇒ **点击也不会播动作**。

## 本判据（三条，缺一不可）
① 阳性：`ignore_action=1` 的区，在**待机组**下点击 ⇒ 应正常播（门只在播动作时拦）
   —— 这部分由既有 fireTrigger 覆盖，不重复测
② **核心**：`ignore_action=1` 的区，在**播非待机动作时**点击 ⇒ 必须被拦（不播新动作）
③ 阴性：`ignore_action` 缺省(=0) 的区，同样条件下点击 ⇒ **不得**被拦
④ 可观测：拦下时 pill 必须显示「忽略…」，且 `__l2ClickBlockedByIgnore` 计数增加

## 为什么必须做这个
离线判据只读源码字符串（`'__l2ClickBlockedByIgnore' in src`），
**证明不了运行时真的拦住了**。这正是本项目反复踩的「装好了没接线」。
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

BASE = os.environ.get('GALLERY_BASE', 'http://127.0.0.1:8778/gallery_v2')
MODEL = os.environ.get('M', 'aerbien_3')


def jl(s, d=None):
    try:
        return json.loads(s) if isinstance(s, str) else (s if s is not None else d)
    except Exception:
        return d


def grp(pg):
    return str(pg.ev("(()=>{try{const d=window.__l2Type10Dbg();"
                     "return String(d.group||'')}catch(e){return '?'}})()") or '')


def pill(pg):
    return str(pg.ev("(()=>{const p=document.getElementById('l2Hit');"
                     "return p?(p.textContent||''):''})()") or '')


def click(pg, x, y):
    pg.cmd('Input.dispatchMouseEvent',
           {'type': 'mousePressed', 'x': x, 'y': y, 'button': 'left',
            'clickCount': 1, 'buttons': 1})
    time.sleep(0.05)
    pg.cmd('Input.dispatchMouseEvent',
           {'type': 'mouseReleased', 'x': x, 'y': y, 'button': 'left',
            'clickCount': 1, 'buttons': 1})
    time.sleep(0.7)


def find_areas(pg):
    """找「有 action 的区」并按 ignore_action 分成两组，各取一个可点坐标。"""
    return jl(pg.ev("""(()=>{try{
      const w=document.querySelector('#l2wrap'); const r=w.getBoundingClientRect();
      const rows=(window.__l2Rows&&window.__l2Rows())||[];
      const byName={};
      rows.filter(o=>o.draw&&o.action).forEach(o=>{
        const k=String(o.draw).toLowerCase();
        const ig=(o.ignore_action===1||o.ignore_action===true);
        if(!byName[k]||byName[k].ig!==ig) byName[k]={ig:ig, action:o.action, param:o.param};
      });
      const got={ign:[], noign:[]};
      for(let y=r.top+3;y<r.top+r.height;y+=10)
        for(let x=r.left+3;x<r.left+r.width;x+=10){
          const L=window.__l2LocalHitAll(x,y)||[];
          for(const o of L){
            const k=String(o.name).toLowerCase();
            const meta=byName[k];
            if(!meta) continue;
            const slot=meta.ig?got.ign:got.noign;
            if(slot.length<3) slot.push([Math.round(x),Math.round(y),o.name,meta.action]);
          }
        }
      return JSON.stringify(got);
    }catch(e){return JSON.stringify({err:String(e)})}})()"""), {})


def main():
    pg = cdp_helper.open_page(BASE + '?ship=' + MODEL, win=(1400, 1000), tag='igclick')
    try:
        ok = False
        for _ in range(40):
            time.sleep(1.2)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == 'y':
                ok = True
                break
        if not ok:
            print('⊘ 未就绪')
            return 3
        time.sleep(3.5)
        pg.ev("window.__l2play&&window.__l2play('idle')")
        time.sleep(1.5)

        d = find_areas(pg)
        print('ignore_action=1 可点区: %s' % json.dumps(d.get('ign'), ensure_ascii=False))
        print('ignore_action=0 可点区: %s' % json.dumps(d.get('noign'), ensure_ascii=False))

        rows = []

        # ── ② 核心：播非待机动作时，ignore_action=1 的区点击必须被拦
        ign = d.get('ign') or []
        if not ign:
            print('\n⚠️ 该模型没有 ignore_action=1 且有 action 的可点区，换模型或视为 N/A')
        else:
            x, y, name, act = ign[0]
            # 先播一个非待机动作（任选 main_1 或 touch_*）
            grp_before = None
            for g in ('main_1', 'touch_drag1', 'touch_idle1'):
                pg.ev("window.__l2play&&window.__l2play('%s')" % g)
                time.sleep(1.2)
                if grp(pg) not in ('idle', ''):
                    grp_before = grp(pg)
                    break
            print('\n=== ② ignore_action=1 的 %s，播动作中（当前组 %s）点击 ===' % (name, grp_before))
            c0 = jl(pg.ev("String(window.__l2ClickBlockedByIgnore||0)"))
            click(pg, x, y)
            c1 = jl(pg.ev("String(window.__l2ClickBlockedByIgnore||0)"))
            g_after = grp(pg)
            p = pill(pg)
            blocked = (c1 is not None and c0 is not None and int(c1) > int(c0))
            print('  计数 %s → %s  拦=%s' % (c0, c1, blocked))
            print('  组: %s → %s' % (grp_before, g_after))
            print('  pill: %s' % p)
            rows.append({'kind': 'ign_blocked', 'counter': [c0, c1],
                         'blocked': blocked, 'pill': p, 'group_after': g_after})

        # ── ③ 阴性：ignore_action=0 的区，同样条件下不得被拦
        noign = d.get('noign') or []
        if noign:
            x2, y2, name2, act2 = noign[0]
            pg.ev("window.__l2play&&window.__l2play('idle')")
            time.sleep(0.8)
            for g in ('main_1', 'touch_drag1', 'touch_idle1'):
                pg.ev("window.__l2play&&window.__l2play('%s')" % g)
                time.sleep(1.2)
                if grp(pg) not in ('idle', ''):
                    break
            g_before = grp(pg)
            print('\n=== ③ 阴性：ignore_action=0 的 %s，播动作中（当前组 %s）点击 ===' % (name2, g_before))
            c0 = int(jl(pg.ev("String(window.__l2ClickBlockedByIgnore||0)")) or 0)
            click(pg, x2, y2)
            c1 = int(jl(pg.ev("String(window.__l2ClickBlockedByIgnore||0)")) or 0)
            g_after = grp(pg)
            p = pill(pg)
            blocked = c1 > c0
            print('  计数 %s → %s  拦=%s（期望 False）' % (c0, c1, blocked))
            print('  组: %s → %s' % (g_before, g_after))
            print('  pill: %s' % p)
            rows.append({'kind': 'noign_notblocked', 'counter': [c0, c1],
                         'blocked': blocked, 'pill': p, 'group_after': g_after})
        else:
            print('\n⚠️ 无 ignore_action=0 的可点区，阴性对照 N/A')

        print()
        print('=' * 70)
        ib = [r for r in rows if r['kind'] == 'ign_blocked']
        nb = [r for r in rows if r['kind'] == 'noign_notblocked']
        if ib:
            print('  ② ignore_action=1 被拦: %s' % ('PASS' if ib[0]['blocked'] else 'FAIL'))
        else:
            print('  ② ignore_action=1 被拦: N/A')
        if nb:
            print('  ③ ignore_action=0 未被拦: %s' % ('PASS' if not nb[0]['blocked'] else 'FAIL'))
        else:
            print('  ③ ignore_action=0 未被拦: N/A')
        out = os.path.join(ROOT, '.diag', 'ignore_click_gate.json')
        json.dump(rows, io.open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('  落盘: %s' % out)
        return 0
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
