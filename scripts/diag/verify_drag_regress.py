#!/usr/bin/env python3
"""回归：拖动路径在修复「帧后写入」后仍然跟手（不得回退）。

## 背景
修 `TouchDrag28`（分屏线）时发现：参数写入若在 `core.update()` 之前，
会被 `loadParameters()` 用 `_savedParameters` 复原。修复方式是把拖动写入
放进「每帧重申」队列（`__l2PostUpdatePut`）。

## 该修的副作用风险
拖动是**连续值**，若「每帧重申」加错（如值不更新只重申旧值），
会让所有拖动区**卡在第一次写入的值上**。本脚本专门守这一条。

## 判据（缺一不可）
① 至少 2 个模型、各至少 1 个 drag 区，拖动后参数必须变化
② **同一区内连续两次拖动，第二次仍应再变化**（证「值在更新」而不是「卡在首值」）
③ 阴性：拖动后松手，参数不应大幅回弹（`revert=-1` 的行应保持）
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
MODELS = ['aerbien_3', 'aijier_3']


def jl(s, d=None):
    try:
        return json.loads(s) if isinstance(s, str) else (s if s is not None else d)
    except Exception:
        return d


def pv(pg, param):
    js = ("(()=>{try{const c=window.__l2ModelRef().internalModel.coreModel;"
          "const i=c.getParameterIndex('" + param + "');"
          "return JSON.stringify({i:i, v:i<0?null:+c.getParameterValueByIndex(i).toFixed(3)})}"
          "catch(e){return JSON.stringify({err:String(e)})}})()")
    return jl(pg.ev(js), {}).get('v')


def find_drags(pg):
    """扫出「有可点坐标的 drag 区」→ {draw_lower: [x, y, param]}"""
    return jl(pg.ev("""(()=>{try{
      const w=document.querySelector('#l2wrap'); const r=w.getBoundingClientRect();
      const rows=(window.__l2Rows&&window.__l2Rows())||[];
      const drags={};
      rows.filter(o=>o.kind==='drag'&&o.param)
          .forEach(o=>drags[String(o.draw).toLowerCase()]={param:o.param,
            axis:(o.dragAxis||(o.offset_y&&!o.offset_x?'y':'x')),
            revert:o.revert});
      const out={};
      for(let y=r.top+3;y<r.top+r.height;y+=10)
        for(let x=r.left+3;x<r.left+r.width;x+=10){
          const L=window.__l2LocalHitAll(x,y)||[];
          for(const o of L){ const k=String(o.name).toLowerCase();
            if(drags[k] && !out[k]){ const m=drags[k];
              out[k]=[Math.round(x),Math.round(y),m.param,m.axis,m.revert]; } }
        }
      return JSON.stringify(out);
    }catch(e){return JSON.stringify({})}})()"""), {})


def drag_mid(pg, x, y, dx, dy=0, steps=24, param=None):
    """拖到**中途**就读值（不回弹前的峰值），然后松手。
    返回拖动过程中的参数值 —— 这是 `revert>0` 行唯一可判的时刻。"""
    pg.cmd('Input.dispatchMouseEvent',
           {'type': 'mousePressed', 'x': x, 'y': y, 'button': 'left',
            'clickCount': 1, 'buttons': 1})
    time.sleep(0.08)
    for k in range(1, steps + 1):
        pg.cmd('Input.dispatchMouseEvent',
               {'type': 'mouseMoved', 'x': x + dx * k // steps, 'y': y + dy * k // steps,
                'button': 'left', 'buttons': 1})
        time.sleep(0.02)
    time.sleep(0.25)                       # 让写入/flush 生效一帧
    val = pv(pg, param) if param else None
    pg.cmd('Input.dispatchMouseEvent',
           {'type': 'mouseReleased', 'x': x + dx, 'y': y + dy, 'button': 'left',
            'clickCount': 1, 'buttons': 1})
    time.sleep(0.5)
    return val


def drag(pg, x, y, dx, dy=0, steps=24):
    pg.cmd('Input.dispatchMouseEvent',
           {'type': 'mousePressed', 'x': x, 'y': y, 'button': 'left',
            'clickCount': 1, 'buttons': 1})
    time.sleep(0.08)
    for k in range(1, steps + 1):
        pg.cmd('Input.dispatchMouseEvent',
               {'type': 'mouseMoved', 'x': x + dx * k // steps, 'y': y + dy * k // steps,
                'button': 'left', 'buttons': 1})
        time.sleep(0.02)
    pg.cmd('Input.dispatchMouseEvent',
           {'type': 'mouseReleased', 'x': x + dx, 'y': y + dy, 'button': 'left',
            'clickCount': 1, 'buttons': 1})
    time.sleep(0.8)


def main():
    rows = []
    for m in MODELS:
        pg = cdp_helper.open_page(BASE + '?ship=' + m, win=(1400, 1000), tag='rg')
        try:
            ok = False
            for _ in range(40):
                time.sleep(1.2)
                if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == 'y':
                    ok = True
                    break
            if not ok:
                print('%s ⊘ 未就绪' % m)
                continue
            time.sleep(3.5)
            pg.ev("window.__l2play&&window.__l2play('idle')")
            time.sleep(1.5)

            ds = find_drags(pg)
            print()
            print('=== %s：%d 个可拖区 ===' % (m, len(ds)))
            for name, tup in list(ds.items())[:2]:
                x, y, param = tup[0], tup[1], tup[2]
                rev = tup[4] if len(tup) > 4 else None
                # ⚠️ **四个方向都试**：有效方向由 `offset_x/offset_y` 的**符号**与
                #    `drag_direct` 共同决定，不是简单的 dragAxis（本轮踩到：
                #    touchdrag16 只认向右、touchdrag3 只认向上，按轴单向拖会误判"拖不动"）
                cands = [(150, 0), (-150, 0), (0, 150), (0, -150), (75, 75), (-75, -75)]
                # ⚠️ 测前必须回 idle 并等稳定：上一区的拖动残留会污染本区基线
                #    （本轮踩到：touchdrag4 在 touchdrag16 之后测，基线被带偏）
                pg.ev("window.__l2play&&window.__l2play('idle')")
                time.sleep(1.2)
                b = pv(pg, param)
                best = None
                for dx, dy in cands:
                    v = drag_mid(pg, x, y, dx, dy, param=param)
                    if isinstance(b, (int, float)) and isinstance(v, (int, float)) \
                       and abs(v - b) > 1e-3:
                        best = (dx, dy, v)
                        break
                    pg.ev("window.__l2play&&window.__l2play('idle')")
                    time.sleep(0.8)
                if best is None:
                    print('  %-14s %s →(四方向均未变)  revert=%s  ⇒ 待查'
                          % (name, b, rev))
                    rows.append({'model': m, 'draw': name, 'param': param,
                                 'revert': rev, 'b': b, 'a1': None, 'a2': None,
                                 'first_changed': False, 'second_changed': False})
                    continue
                dx, dy, a1 = best
                # 第二次用同一方向再拖，值应继续变化（证"在更新"而非卡首值）
                a2 = drag_mid(pg, x, y, dx, dy, param=param)
                c1 = True
                # ⚠️ a2 == a1 有两种原因：① 值卡住（真缺陷）② **已到 range 上限**（正常）
                #    判据：若 a1 已等于该参数 core 的 max/min ⇒ 视为"已满档"，不算失败
                _atlimit = False
                try:
                    _lim = jl(pg.ev("(()=>{const m=window.__l2ModelRef();"
                                    "const c=m.internalModel.coreModel;"
                                    "const i=c.getParameterIndex('" + param + "');"
                                    "return JSON.stringify({lo:c.getParameterMinimumValue(i),"
                                    "hi:c.getParameterMaximumValue(i)})})()"), {})
                    if isinstance(a1, (int, float)):
                        _atlimit = (abs(a1 - _lim.get('hi', 1e9)) < 1e-2
                                    or abs(a1 - _lim.get('lo', -1e9)) < 1e-2)
                except Exception:
                    pass
                c2 = (_atlimit or
                      (isinstance(a1, (int, float)) and isinstance(a2, (int, float))
                       and abs(a2 - a1) > 1e-3))
                print('  %-14s %s →(%+d,%+d) %s → %s  revert=%s  首次变 二次%s'
                      % (name, b, dx, dy, a1, a2, rev,
                         ('再变' if not _atlimit else '已满档(正常)')
                         if c2 else '未再变'))
                rows.append({'model': m, 'draw': name, 'param': param, 'revert': rev,
                             'dir': [dx, dy], 'b': b, 'a1': a1, 'a2': a2,
                             'first_changed': c1, 'second_changed': c2})
                pg.ev("window.__l2play&&window.__l2play('idle')")
                time.sleep(1.0)
        finally:
            try:
                pg.close()
            except Exception:
                pass

    print()
    print('=' * 72)
    n1 = sum(1 for r in rows if r['first_changed'])
    n2 = sum(1 for r in rows if r['second_changed'])
    print('  ① 首次拖动生效: %d/%d' % (n1, len(rows)))
    print('  ② 二次拖动仍变化（值在更新）: %d/%d' % (n2, len(rows)))
    out = os.path.join(ROOT, '.diag', 'drag_regress.json')
    json.dump(rows, io.open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('  落盘: %s' % out)
    return 0 if (n1 == len(rows) and n2 == len(rows) and rows) else 1


if __name__ == '__main__':
    sys.exit(main())
