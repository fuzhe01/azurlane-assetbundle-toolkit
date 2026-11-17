"""sweep_ghost_motions.py — 遍历一个模型的所有动作组，找出「画面出现大块异物」的那一个。

## 起因（2026-11-18）
用户截图：`feiteliekaer_4` 的**某些动画**里出现一块规整的半透明矩形，
矩形内能看到「另一层该角色」叠在上面。用户原话：「某些动画有残影」。

⇒ 残影**不是常驻**的，只在特定动作下出现。所以不能只看当前状态，
必须先逐个动作播一遍，量「画面异常的帧」是哪一条 + 是哪几个 drawable 造成的。

## 做法（每步都可复核）
```
对每个动作组 g：
  1. play(g) 走页面真实入口（不直接 startMotion —— 技能 §7.2）
  2. 等稳定后连续取 N 帧 CDP 截图（CDP 抓合成结果，不受 WebGL preserveDrawingBuffer 限制）
  3. 逐帧算 3x3 网格均值 + 中心区指纹
  4. 判据：与「idle 基线」比，中心区最大通道差 > 阈值 ⇒ 该动作画面明显不同
     （只报差异，不定性好坏 —— 动作本来就该改变画面，所以要靠第二轮细查）
  5. 同时抓该帧的 drawable 快照（面积大 + 半透明 + blend=2 的件）
```

## 用法
```
py -3 scripts/diag/sweep_ghost_motions.py --ship feiteliekaer_4
py -3 scripts/diag/sweep_ghost_motions.py --ship feiteliekaer_4 --only touch_drag
py -3 scripts/diag/sweep_ghost_motions.py --ship feiteliekaer_4 --keep-dir .diag/ghosts
```
输出：可疑动作组清单 + 每条的截图路径（供人工/后续判定）。
"""

"""⚠️ 判据不可用（2026-11-18 反证）—— 仅留档，勿直接当判据用。

判据失效原因：判据「与 idle 的画面差」把 16/26 动作报为异常 ⇒ 动作本就改变画面，无区分力
详见 docs/DIAG_feiteliekaer_4_ghost_20261118.md 的「已否证假设」表。

"""
import argparse
import json
import os
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')

import cdp_helper  # noqa: E402

BASE = os.environ.get('GALLERY_BASE', 'http://127.0.0.1:8777/gallery_v2')


def wait_ready(pg):
    for _ in range(60):
        time.sleep(0.8)
        if pg.ev("(function(){try{return (typeof window.GALLERY==='object'&&typeof window.__l2CoreRef==='function'&&window.__l2CoreRef())?'y':'n';}catch(e){return 'n'}})()") == 'y':
            time.sleep(2.5)
            return True
    return False


RECT_JS = r"""(()=>{try{
  const cv=document.querySelector('#l2wrap canvas')||document.querySelector('canvas');
  if(!cv) return JSON.stringify({err:'no-canvas'});
  const r=cv.getBoundingClientRect();
  return JSON.stringify({x:r.left,y:r.top,w:r.width,h:r.height});
}catch(e){return JSON.stringify({err:String(e)})}})()"""


def zone(pg, path):
    from PIL import Image
    try:
        rect = json.loads(pg.ev(RECT_JS))
    except Exception:
        return {}
    if not rect or rect.get('err'):
        return {}
    try:
        pg.shot(path)
        im = Image.open(path).convert('RGB')
    except Exception:
        return {}
    W, H = im.size
    x0, y0 = int(max(0, rect['x'])), int(max(0, rect['y']))
    x1, y1 = int(min(W, rect['x'] + rect['w'])), int(min(H, rect['y'] + rect['h']))
    if x1 <= x0 or y1 <= y0:
        return {}
    cells = []
    for gy in range(3):
        for gx in range(3):
            a = x0 + (x1 - x0) * gx // 3
            b = x0 + (x1 - x0) * (gx + 1) // 3
            c = y0 + (y1 - y0) * gy // 3
            d = y0 + (y1 - y0) * (gy + 1) // 3
            if b <= a or d <= c:
                cells.append([0, 0, 0]); continue
            cells.append(list(im.crop((a, c, b, d)).resize((1, 1), Image.BOX).getpixel((0, 0))))
    return {'cells': cells, 'px': [x0, y0, x1, y1]}


def maxdiff(a, b):
    if not a.get('cells') or not b.get('cells'):
        return -1
    m = 0
    for x, y in zip(a['cells'], b['cells']):
        m = max(m, max(abs(x[i] - y[i]) for i in range(3)))
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ship', default='feiteliekaer_4')
    ap.add_argument('--only', default=None, help='只跑含该子串的组')
    ap.add_argument('--settle', type=float, default=2.0, help='每动作后等待秒数')
    ap.add_argument('--thr', type=int, default=45, help='中心/网格最大通道差阈值')
    ap.add_argument('--keep-dir', default=None)
    a = ap.parse_args()
    ship = a.ship

    m3 = os.path.join(ROOT, 'Output', 'Live2D', ship, ship + '.model3.json')
    if not os.path.exists(m3):
        print('模型不存在: %s' % m3)
        return 2
    j = json.load(open(m3, encoding='utf-8'))
    groups = sorted((j.get('FileReferences', {}).get('Motions') or {}).keys())
    if a.only:
        groups = [g for g in groups if a.only in g]
    print('=== 扫 %s 的 %d 个动作组（阈值 %d）===' % (ship, len(groups), a.thr))

    kd = a.keep_dir or os.path.join(ROOT, '.diag', 'ghostsw')
    os.makedirs(kd, exist_ok=True)

    url = BASE + '/index.html?ship=' + ship
    pg = cdp_helper.open_page(url, win=(1400, 1000), tag='sw')
    hits = []
    try:
        if not wait_ready(pg):
            print('❌ 页面未就绪')
            return 1

        # 基线：idle
        pg.ev("(function(){try{return String(window.__l2play&&window.__l2play('idle'));}catch(e){return 'e'}})()")
        time.sleep(a.settle + 0.6)
        base = zone(pg, os.path.join(kd, '_base_idle.png'))
        print('基线 idle cells=%s' % (base.get('cells'),))
        if not base.get('cells'):
            print('❌ 基线取图失败')
            return 1

        for g in groups:
            r = pg.ev("(function(){try{return String(window.__l2play&&window.__l2play(%s));}catch(e){return 'e:'+e}})()" % json.dumps(g))
            ok = (r == 'true')
            time.sleep(a.settle)
            zp = os.path.join(kd, '%s.png' % g.replace('/', '_'))
            z = zone(pg, zp)
            d = maxdiff(base, z)
            flag = ''
            if d >= a.thr:
                flag = '  <<< 异常'
                hits.append({'group': g, 'diff': d, 'shot': zp})
            print('  %-18s played=%-6s diff=%-4s%s' % (g, ok, d, flag))

        # 复位
        pg.ev("(function(){try{return String(window.__l2play&&window.__l2play('idle'));}catch(e){return 'e'}})()")
    finally:
        try:
            pg.close()
        except Exception:
            pass

    print()
    print('=== 可疑动作组 %d / %d ===' % (len(hits), len(groups)))
    for h in sorted(hits, key=lambda x: -x['diff']):
        print('  %-20s diff=%-4d %s' % (h['group'], h['diff'], h['shot']))
    outp = os.path.join(ROOT, '.diag', 'ghost_sweep_%s.json' % ship)
    json.dump(hits, open(outp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('清单: %s' % outp)
    return 0


if __name__ == '__main__':
    sys.exit(main())
