"""test_mask_hypothesis.py — 验证「残影 = Cubism 遮罩缓冲被画到主画面」这个假设。

## 假设（2026-11-18）
用户截图：一块**边界笔直（含斜边）的矩形**，内部能看到「另一份该角色的内容」。
这个特征不像普通部件（纯色或贴图原样），更像**离屏缓冲被当普通纹理采样**。
Cubism 的遮罩流程正是这样：把 mask 件画进一张 2048x2048 的离屏纹理，
再在 frag shader 里用 `u_clipMatrix` 采样它。若 `u_clipMatrix` / `u_channelFlag`
绑定错误，采样到的是「整张 mask 缓冲」而不是「该 drawable 对应的区域」
⇒ 画面出现一块边界笔直的矩形，内容是模型另一部分的渲染结果。

## 判据（关键是「关掉后必须变」+「阴性对照」）
```
M1 基线      正常渲染时，量一块特定区域（用 --zone 指定，缺省中心 40%）
M2 关遮罩    renderer._clippingManager = null（让所有 drawable 走无遮罩分支）
             ⇒ 若残影来自遮罩缓冲 ⇒ **该区域必须显著变化**
             ⇒ 若几乎不变 ⇒ 假设否证
M3 恢复      还原 _clippingManager ⇒ 画面须回到 M1（证明 M2 的变量是唯一自变量）
M4 阴性对照  改一个无关量（如把某普通件 opacity 调 0.99）⇒ 变化必须远小于 M2
```

## 用法
```
py -3 scripts/diag/test_mask_hypothesis.py --ship feiteliekaer_4 --clip touch_drag50
py -3 scripts/diag/test_mask_hypothesis.py --ship feiteliekaer_4 --clip touch_drag50 --zone 0.25,0.3,0.75,0.8
```
`--zone` 是**相对比例**（x0,y0,x1,y1，0~1），不是像素——跨分辨率可复用。
"""

"""⚠️ 判据不可用（2026-11-18 反证）—— 仅留档，勿直接当判据用。

判据失效原因：遮罩假设已否证（关 _clippingManager 后变化 0）；且 app.ticker 冻结从未生效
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

RECT_JS = r"""(()=>{try{
  const cv=document.querySelector('#l2wrap canvas')||document.querySelector('canvas');
  if(!cv) return JSON.stringify({err:'no-canvas'});
  const r=cv.getBoundingClientRect();
  return JSON.stringify({x:r.left,y:r.top,w:r.width,h:r.height});
}catch(e){return JSON.stringify({err:String(e)})}})()"""

# 开关遮罩：CubismRenderer.initialize() 里靠 isUsingMasking() 决定建不建 clippingManager。
# 直接把它置 null 最省事：doDrawModel 里 `this._clippingManager != null ? ... : null`
# ⇒ 所有 drawable 的 clippingContextBufferForDraw 变 null ⇒ 走无遮罩分支。
REPAINT = r"""(()=>{try{
  if(!window.PIXI||!PIXI.Ticker) return 'no-pixi';
  PIXI.Ticker.shared.update(window.__zT0||performance.now());
  return 'ticked';
}catch(e){return 'err:'+e}})()"""

MASK_OFF = r"""(()=>{try{
  const im=window.__l2ModelRef().internalModel;
  const r=im.renderer;
  if(!window.__maskBak){ window.__maskBak = r._clippingManager || null; }
  r._clippingManager = null;
  try{ if(window.PIXI&&PIXI.Ticker) PIXI.Ticker.shared.update(window.__zT0||performance.now()); }catch(e){}
  return 'mask-null';
}catch(e){return 'err:'+e}})()"""

MASK_ON = r"""(()=>{try{
  const im=window.__l2ModelRef().internalModel;
  const r=im.renderer;
  if(window.__maskBak){ r._clippingManager = window.__maskBak; }
  try{ if(window.PIXI&&PIXI.Ticker) PIXI.Ticker.shared.update(window.__zT0||performance.now()); }catch(e){}
  return 'mask-restored';
}catch(e){return 'err:'+e}})()"""

# 阴性对照：改一个无关量（把最小可见件 opacity 动一点点）
NOOP_CHANGE = r"""(()=>{try{
  const cm=window.__l2ModelRef().internalModel.coreModel;
  var m=cm._model||cm, dr=m.drawables;
  const i=(%s);
  if(!window.__noopBak) window.__noopBak={};
  if(window.__noopBak[i]===undefined) window.__noopBak[i]=dr.opacities[i];
  dr.opacities[i]=window.__noopBak[i]*0.99;
  try{ if(window.PIXI&&PIXI.Ticker) PIXI.Ticker.shared.update(window.__zT0||performance.now()); }catch(e){}
  return 'ok';
}catch(e){return 'err:'+e}})()"""

DUMP_MINI = r"""(()=>{try{
  const cm=window.__l2ModelRef().internalModel.coreModel; const n=cm.getDrawableCount();
  let best=-1, bestA=0, cw=0,ch=0;
  try{ cw=cm.getCanvasWidth(); ch=cm.getCanvasHeight(); }catch(e){}
  for(let i=0;i<n;i++){
    let v=null; try{ v=cm.getDrawableVertexPositions(i); }catch(e){}
    if(!v||v.length<8) continue;
    let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
    for(let k=0;k<v.length;k+=2){const x=v[k],y=v[k+1];
      if(!isFinite(x)||!isFinite(y))continue;
      if(x<x0)x0=x;if(x>x1)x1=x;if(y<y0)y0=y;if(y>y1)y1=y;}
    const a=(x1-x0)*(y1-y0);
    let vis=false,op=0;
    try{ vis=!!cm.getDrawableDynamicFlagIsVisible(i); }catch(e){}
    try{ op=cm.getDrawableOpacity(i); }catch(e){}
    if(vis&&op>0.02&&a>0&&a<bestA*0.9+1e-9){} // noop
    if(vis&&op>0.02&&(best<0||a<bestA)){ best=i; bestA=a; }
  }
  return JSON.stringify({small:best, cw:cw, ch:ch});
}catch(e){return JSON.stringify({err:String(e)})}})()"""


def wait_ready(pg):
    for _ in range(60):
        time.sleep(0.8)
        if pg.ev("(function(){try{return (typeof window.GALLERY==='object'&&typeof window.__l2CoreRef==='function'&&window.__l2CoreRef())?'y':'n';}catch(e){return 'n'}})()") == 'y':
            time.sleep(2.5)
            return True
    return False


def zone(pg, path, rel):
    """rel=(x0,y0,x1,y1) 相对比例；返回该区的 5x5 网格均值 + 全图指纹"""
    from PIL import Image
    rect = json.loads(pg.ev(RECT_JS))
    if not rect or rect.get('err'):
        return {}
    pg.shot(path)
    im = Image.open(path).convert('RGB')
    W, H = im.size
    cx0 = max(0, rect['x']); cy0 = max(0, rect['y'])
    cw = min(W - cx0, rect['w']); ch = min(H - cy0, rect['h'])
    if cw <= 0 or ch <= 0:
        return {}
    gx0 = cx0 + cw * rel[0]; gy0 = cy0 + ch * rel[1]
    gx1 = cx0 + cw * rel[2]; gy1 = cy0 + ch * rel[3]
    G = 5
    cells = []
    for gy in range(G):
        for gx in range(G):
            a = int(gx0 + (gx1 - gx0) * gx / G); b = int(gx0 + (gx1 - gx0) * (gx + 1) / G)
            c = int(gy0 + (gy1 - gy0) * gy / G); d = int(gy0 + (gy1 - gy0) * (gy + 1) / G)
            if b <= a or d <= c:
                cells.append([0, 0, 0]); continue
            cells.append(list(im.crop((a, c, b, d)).resize((1, 1), Image.BOX).getpixel((0, 0))))
    # 该区逐像素指纹（用于发现"均值相同但内容不同"）
    hsh = 0
    try:
        sm = im.crop((int(gx0), int(gy0), int(gx1), int(gy1))).resize((32, 32), Image.BOX)
        for px in sm.getdata():
            hsh = (hsh * 131 + px[0] * 7 + px[1] * 13 + px[2] * 29) & 0xFFFFFFFF
    except Exception:
        pass
    return {'cells': cells, 'hash': hsh, 'path': path}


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
    ap.add_argument('--clip', default=None)
    ap.add_argument('--zone', default='0.20,0.20,0.80,0.80')
    ap.add_argument('--settle', type=float, default=2.2)
    a = ap.parse_args()
    rel = tuple(float(x) for x in a.zone.split(','))

    print('=== 遮罩假设验证  %s  clip=%s  zone=%s ===' % (a.ship, a.clip, rel))
    pg = cdp_helper.open_page(BASE + '/index.html?ship=' + a.ship, win=(1400, 1000), tag='mh')
    try:
        if not wait_ready(pg):
            print('❌ 页面未就绪')
            return 1

        if a.clip:
            r = pg.ev("(function(){try{return String(window.__l2play&&window.__l2play(%s));}catch(e){return 'e'}})()" % json.dumps(a.clip))
            print('播放 %s => %s' % (a.clip, r))
            time.sleep(a.settle)

        mk = os.path.join(ROOT, '.diag', 'mask')
        os.makedirs(mk, exist_ok=True)

        # 冻结：★ 必须走 PIXI.Ticker.shared（2026-11-18 实测：__l2AppRef 是 undefined，
        #        过去用 app.ticker.stop() 从来没生效过 ⇒ 所有消融数据都是噪声）
        fz = pg.ev("(function(){try{if(!window.PIXI||!PIXI.Ticker) return 'no-pixi';PIXI.Ticker.shared.stop();return 'stopped:'+PIXI.Ticker.shared.started;}catch(e){return 'e:'+e}})()")
        time.sleep(0.6)
        print('冻结 %s' % fz)

        m1 = zone(pg, os.path.join(mk, 'm1_base.png'), rel)
        print('M1 基线  hash=%s cells[0]=%s' % (m1.get('hash'), (m1.get('cells') or [None])[0]))

        r2 = pg.ev(MASK_OFF)
        pg.ev(REPAINT)
        time.sleep(0.5)
        m2 = zone(pg, os.path.join(mk, 'm2_maskoff.png'), rel)
        d2 = maxdiff(m1, m2)
        print('M2 关遮罩 %s  hash=%s  ⇒ 差=%d' % (r2, m2.get('hash'), d2))

        r3 = pg.ev(MASK_ON)
        pg.ev(REPAINT)
        time.sleep(0.5)
        m3 = zone(pg, os.path.join(mk, 'm3_restored.png'), rel)
        d3 = maxdiff(m1, m3)
        print('M3 恢复   %s  hash=%s  ⇒ 与M1差=%d  %s' % (
            r3, m3.get('hash'), d3, '(回到基线 ✅)' if d3 <= 3 else '(未回到基线 ⚠️)'))

        # 阴性对照
        mini = json.loads(pg.ev(DUMP_MINI))
        nmax = -1
        if mini.get('small', -1) >= 0:
            pg.ev(NOOP_CHANGE % mini['small'])
            pg.ev(REPAINT)
            time.sleep(0.4)
            m4 = zone(pg, os.path.join(mk, 'm4_noop.png'), rel)
            nmax = maxdiff(m1, m4)
            print('M4 阴性   改最小件 idx=%d opacity×0.99 ⇒ 差=%d' % (mini['small'], nmax))
        else:
            print('M4 阴性   找不到最小件，跳过')

        print()
        print('--- 结论 ---')
        if d2 > 25 and d2 > nmax * 2:
            print('✅ 遮罩假设成立：关掉遮罩后该区变化 %d（阴性 %d）' % (d2, nmax))
            print('   ⇒ 残影来自遮罩渲染通路，下一步查 u_clipMatrix / u_channelFlag 绑定')
        elif d2 <= 8:
            print('❌ 遮罩假设否证：关掉遮罩几乎不变（差 %d）' % d2)
            print('   ⇒ 残影不是遮罩缓冲泄漏，要另找来源')
        else:
            print('⚠️ 无区分力：关遮罩差 %d / 阴性 %d，不足以判定' % (d2, nmax))
            print('   改进方向：缩小 --zone 到残影实际所在位置，或提高网格分辨率')
        return 0
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
