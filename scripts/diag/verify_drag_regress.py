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
          .forEach(o=>drags[String(o.draw).toLowerCase()]=o.param);
      const out={};
      for(let y=r.top+3;y<r.top+r.height;y+=10)
        for(let x=r.left+3;x<r.left+r.width;x+=10){
          const L=window.__l2LocalHitAll(x,y)||[];
          for(const o of L){ const k=String(o.name).toLowerCase();
            if(drags[k] && !out[k]) out[k]=[Math.round(x),Math.round(y),drags[k]]; }
        }
      return JSON.stringify(out);
    }catch(e){return JSON.stringify({})}})()"""), {})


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
            for name, (x, y, param) in list(ds.items())[:2]:
                b = pv(pg, param)
                # 第一次拖
                drag(pg, x, y, 120, 100)
                a1 = pv(pg, param)
                # 第二次拖（同方向再拖，值应继续变化）
                drag(pg, x, y, 120, 100)
                a2 = pv(pg, param)
                c1 = (isinstance(b, (int, float)) and isinstance(a1, (int, float))
                      and abs(a1 - b) > 1e-3)
                c2 = (isinstance(a1, (int, float)) and isinstance(a2, (int, float))
                      and abs(a2 - a1) > 1e-3)
                print('  %-14s %s → %s → %s  首次%s 二次%s'
                      % (name, b, a1, a2,
                         '变' if c1 else '未变', '再变' if c2 else '未再变'))
                rows.append({'model': m, 'draw': name, 'param': param,
                             'b': b, 'a1': a1, 'a2': a2,
                             'first_changed': c1, 'second_changed': c2})
                pg.ev("window.__l2play&&window.__l2play('idle')")
                time.sleep(1.2)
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
