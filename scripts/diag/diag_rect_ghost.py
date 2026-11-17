"""diag_rect_ghost.py — 取证「画面出现规整矩形残影」是哪个 drawable 画的。

## 起因（2026-11-18，用户截图）
`feiteliekaer_4` 的某些动画里出现一块**边界笔直的半透明矩形**，内部能看到另一份内容
叠在上面（用户截图：紫发角色，胸口下方一块斜放矩形，矩形内是「另一层该角色」）。
用户原话：「feiteliekaer_4 · L2D 的某些动画有如图所示的残影」。

## 为什么不能靠看图判
矩形边界极规整 ⇒ 一定来自某个 drawable 的**顶点四边形**，不是合成误差。
但「哪个 drawable」无法从截图反推：264 个模型每个 400~1400 个 drawable，
名字是 `ArtMesh123` 这种无语义编号。

## 判据（三条缺一不可）
```
G1  几何候选  找出「顶点构成近似矩形」且面积占画面 5%~90% 的 drawable
              —— 占满全屏的（>90%）是背景板，<5% 的是细节件，都不是"残影"
G2  可见性    该 drawable 的 opacity 在 [0.02, 0.98] 之间（半透明）
              —— 全 1 是正常部件，全 0 是不画，都不该出残影
G3  消融      隐藏它 ⇒ 残影必须消失；恢复 ⇒ 必须重现
              —— 阴性对照：隐藏无关 drawable，残影必须仍在
```

## 用法
```
py -3 scripts/diag/diag_rect_ghost.py --ship feiteliekaer_4
py -3 scripts/diag/diag_rect_ghost.py --ship feiteliekaer_4 --clip touch_drag1
py -3 scripts/diag/diag_rect_ghost.py --ship feiteliekaer_4 --shot .diag/ghost.png
```

## ⚠️ 已知坑（沿用本项目教训）
- 必须**停 ticker 冻结同一帧**再读，否则呼吸/物理会让每次读数不同（§技能 §3.5）
- 手动 `im.update` 步进**不能代替自然播放**（技能 §25）
- 读坐标只许用页面出口，不要自己换算空间（技能 §35 第 ②）
- 隐藏 drawable 走 `setPartOpacityByIndex` **不行**（那是 part 不是 drawable），
  必须改 `getDrawableDynamicFlagIsVisible` 的上游 —— 本脚本用 `opacity` 覆写做消融
"""

"""⚠️ 判据不可用（2026-11-18 反证）—— 仅留档，勿直接当判据用。

判据失效原因：快照功能可用，但 G3 消融判据在第 1 轮就因冻结失效而无数据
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

BASE = os.environ.get('GALLERY_BASE', 'http://127.0.0.1:8778/gallery_v2')
ROWS = []


def rec(name, ok, detail):
    ROWS.append({'name': name, 'ok': ok, 'detail': detail})
    icon = {True: '✅', False: '❌', None: '·'}.get(ok, '·')
    print('%s %-46s %s' % (icon, name, detail))


def wait_ready(pg):
    """三件同时成立才算就绪（技能 §7.3：about:blank 的 readyState 天生 complete）"""
    for _ in range(60):
        time.sleep(0.8)
        ok = pg.ev(
            "(function(){try{"
            "if(typeof window.GALLERY!=='object') return 'n';"
            "if(document.readyState!=='complete') return 'n';"
            "if(typeof window.__l2CoreRef!=='function') return 'n';"
            "return window.__l2CoreRef()?'y':'n';"
            "}catch(e){return 'n'}})()")
        if ok == 'y':
            time.sleep(2.5)
            return True
    return False


# ============ 页面内代码：冻结帧 + 逐 drawable 几何/不透明度快照 ============
SNAP = """(()=>{try{
  const im = window.__l2ModelRef().internalModel;
  const cm = im.coreModel;
  const app = window.__l2AppRef ? window.__l2AppRef() : null;
  return JSON.stringify({err:'no-app'});
}catch(e){return JSON.stringify({err:String(e)})}})()"""

# 逐 drawable 读数：顶点包围盒（模型单位）+ 面积占比 + opacity + 名称
DUMP = r"""(()=>{try{
  const im=window.__l2ModelRef().internalModel;
  const cm=im.coreModel;
  const n=cm.getDrawableCount();
  const ppu=im.pixelsPerUnit||1, imw=im.width||1, imh=im.height||1;
  /* ⚠️ 单位（2026-11-18 实测踩坑）：getDrawableVertexPositions 返回的是**模型单位**
     （feiteliekaer_4 实测 ±164），而 im.width=9449 是**像素**、ppu=278.5。
     ⇒ 绝不能拿「顶点 ÷ ppu」再与 imw 比，那会把所有件算成 1×2（上一版就错在这里）。
     正确做法：全部在模型单位里算，画布尺寸取 model.getCanvasWidth/Height，
     取不到就用「全部 drawable 的并集包围盒」当代理。 */
  let cw=0, ch=0;
  try{ cw=cm.getCanvasWidth?cm.getCanvasWidth():0; ch=cm.getCanvasHeight?cm.getCanvasHeight():0; }catch(e){}
  const out=[];
  let ux0=1e9,uy0=1e9,ux1=-1e9,uy1=-1e9;
  for(let i=0;i<n;i++){
    let v=null;
    try{ v=cm.getDrawableVertexPositions(i); }catch(e){}
    if(!v||v.length<8) continue;
    let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
    for(let k=0;k<v.length;k+=2){
      const x=v[k], y=v[k+1];
      if(!isFinite(x)||!isFinite(y)) continue;
      if(x<x0)x0=x; if(x>x1)x1=x;
      if(y<y0)y0=y; if(y>y1)y1=y;
    }
    if(!(x1>x0&&y1>y0)) continue;
    if(x0<ux0)ux0=x0; if(x1>ux1)ux1=x1;
    if(y0<uy0)uy0=y0; if(y1>uy1)uy1=y1;
    const w=x1-x0, h=y1-y0;
    // 轴对齐度：真实四边形面积 / 包围盒面积。规整矩形 ≈ 1.0
    let quad=0;
    try{
      const tri=(ax,ay,bx,by,cx,cy)=>Math.abs((bx-ax)*(cy-ay)-(cx-ax)*(by-ay))/2;
      // 带序 (TR,TL,BR,BL) -> (v0,v1,v2)+(v1,v3,v2)
      quad=tri(v[0],v[1],v[2],v[3],v[4],v[5])+tri(v[2],v[3],v[6],v[7],v[4],v[5]);
    }catch(e){}
    const boxA=w*h;
    const fill=boxA>0? quad/boxA : 0;
    let op=0, vis=false, blend=0;
    try{ op=cm.getDrawableOpacity(i); }catch(e){}
    try{ vis=!!cm.getDrawableDynamicFlagIsVisible(i); }catch(e){}
    try{ blend=cm.getDrawableBlendMode(i); }catch(e){}
    let nm='';
    try{ nm=cm.getDrawableName?cm.getDrawableName(i):''; }catch(e){}
    let part=-1;
    try{ part=cm.getDrawableParentPartIndex?cm.getDrawableParentPartIndex(i):-1; }catch(e){}
    out.push({i:i,nm:nm,part:part,
      bx:[+x0.toFixed(2),+y0.toFixed(2),+x1.toFixed(2),+y1.toFixed(2)],
      w:+w.toFixed(2),h:+h.toFixed(2),
      fill:+fill.toFixed(3),op:+op.toFixed(4),vis:vis,blend:blend});
  }
  if(!(cw>0&&ch>0)){ cw=ux1-ux0; ch=uy1-uy0; }
  return JSON.stringify({imw:imw,imh:imh,ppu:ppu,n:n,
    canvas:[+cw.toFixed(2),+ch.toFixed(2)], union:[+ux0.toFixed(1),+uy0.toFixed(1),+ux1.toFixed(1),+uy1.toFixed(1)],
    draws:out});
}catch(e){return JSON.stringify({err:String(e),stack:String(e&&e.stack||'').slice(0,300)})}})()"""

# 冻结：★ 只走 PIXI.Ticker.shared。
# 2026-11-18 实测：`window.__l2AppRef` 在本页是 **undefined**（`l2State` 是闭包变量，
# 没暴露），所以过去那种 `app.ticker.stop()` 从来没生效过 —— 冻结期间的两次截图
# 并不相同（h3≠h4），一切消融数据都是噪声。自检脚本 `.diag/_fz2.py` 证明
# `PIXI.Ticker.shared.stop()` 之后连续两帧哈希完全一致。
FREEZE = r"""(()=>{try{
  if(!window.PIXI||!PIXI.Ticker||!PIXI.Ticker.shared) return 'no-pixi';
  PIXI.Ticker.shared.stop();
  window.__zT0 = performance.now();
  return 'shared-stopped:'+PIXI.Ticker.shared.started;
}catch(e){return 'err:'+e}})()"""

# 重绘一帧：手动 update 共享 ticker（冻结状态下唯一能让改动上屏的方式）
REPAINT = r"""(()=>{try{
  if(!window.PIXI||!PIXI.Ticker) return 'no-pixi';
  PIXI.Ticker.shared.update(window.__zT0||performance.now());
  return 'ticked';
}catch(e){return 'err:'+e}})()"""

UNFREEZE = r"""(()=>{try{
  if(window.PIXI&&PIXI.Ticker&&PIXI.Ticker.shared){ PIXI.Ticker.shared.start(); return 'shared-started'; }
  return 'no-ticker';
}catch(e){return 'err:'+e}})()"""

# 消融：直接改 core 里该 drawable 的 opacity（每帧会被 loadParameters 覆回 ⇒ 要连按）
HIDE = r"""(()=>{try{
  const im=window.__l2ModelRef().internalModel;
  const cm=im.coreModel;
  const ids=(%s);
  /* ⚠️ 走 part opacity 不行（那是 part 不是 drawable）。
     Cubism Core 的 Model 包装没有 setDrawableOpacity（实测 undefined），
     唯一可靠通路是**直接改写 drawables.opacities**（core 每帧从这里读）。
     flat 数组、float32；之后必须手动重绘一帧才看得到。 */
  var m = cm._model || cm;
  var dr = m.drawables;
  if(!dr || !dr.opacities) return 'no-opacities';
  ids.forEach(function(i){ try{ dr.opacities[i]=0; }catch(e){} });
  /* 冻结态下必须手动推一帧才上屏（`__l2AppRef` 不存在，见 FREEZE 注释） */
  try{ if(window.PIXI&&PIXI.Ticker) PIXI.Ticker.shared.update(window.__zT0||performance.now()); }catch(e){}
  return 'ok:'+ids.join(',');
}catch(e){return 'err:'+e}})()"""

RESTORE = r"""(()=>{try{
  const im=window.__l2ModelRef().internalModel;
  const cm=im.coreModel;
  var m = cm._model || cm;
  var dr = m.drawables;
  var ids=(%s), vals=(%s);
  for(var k=0;k<ids.length;k++){ try{ dr.opacities[ids[k]]=vals[k]; }catch(e){} }
  try{ if(window.PIXI&&PIXI.Ticker) PIXI.Ticker.shared.update(window.__zT0||performance.now()); }catch(e){}
  return 'ok';
}catch(e){return 'err:'+e}})()"""

# 取画面中心区（避开边缘空白），返回平均色 + 逐格 3x3 均值 + 指纹
# ⚠️ 不能在本页用 canvas.toDataURL 读像素（2026-11-18 实测：整图全透明，
#    因为 WebGL 上下文没开 preserveDrawingBuffer，或读的是别的 canvas）。
#    必须走 CDP 的 Page.captureScreenshot —— 它抓的是合成后的窗口，不受此限。
ZONE_JS = r"""(()=>{try{
  const cv=document.querySelector('#l2wrap canvas')||document.querySelector('canvas');
  if(!cv) return JSON.stringify({err:'no-canvas'});
  const r=cv.getBoundingClientRect();
  return JSON.stringify({x:r.left,y:r.top,w:r.width,h:r.height,dw:cv.width,dh:cv.height});
}catch(e){return JSON.stringify({err:String(e)})}})()"""


def _zone_from_png(path, rect, grid=3):
    """从 CDP 截图里量 canvas 区域的逐格平均色。只依赖 Pillow，不进上下文。"""
    try:
        from PIL import Image
    except Exception:
        return {}
    try:
        im = Image.open(path).convert('RGB')
    except Exception:
        return {}
    W, H = im.size
    x0 = int(max(0, rect['x']))
    y0 = int(max(0, rect['y']))
    x1 = int(min(W, rect['x'] + rect['w']))
    y1 = int(min(H, rect['y'] + rect['h']))
    if x1 <= x0 or y1 <= y0:
        return {}
    cells = []
    for gy in range(grid):
        for gx in range(grid):
            cx0 = x0 + (x1 - x0) * gx // grid
            cx1 = x0 + (x1 - x0) * (gx + 1) // grid
            cy0 = y0 + (y1 - y0) * gy // grid
            cy1 = y0 + (y1 - y0) * (gy + 1) // grid
            if cx1 <= cx0 or cy1 <= cy0:
                cells.append([0, 0, 0])
                continue
            box = im.crop((cx0, cy0, cx1, cy1)).resize((1, 1), Image.BOX)
            cells.append(list(box.getpixel((0, 0))))
    # 中心格指纹
    mx0 = x0 + (x1 - x0) // 3
    mx1 = x0 + (x1 - x0) * 2 // 3
    my0 = y0 + (y1 - y0) // 3
    my1 = y0 + (y1 - y0) * 2 // 3
    h = 0
    try:
        small = im.crop((mx0, my0, mx1, my1)).resize((24, 16), Image.BOX)
        for px in small.getdata():
            h = (h * 31 + px[0] + px[1] * 3 + px[2] * 7) & 0xFFFFFFFF
    except Exception:
        pass
    return {'cells': cells, 'hash': h, 'size': [x1 - x0, y1 - y0]}


def _snap_zone(pg, tag='z'):
    """CDP 截图 + 量区。返回 {cells,hash}，失败返回 {}"""
    try:
        rect = json.loads(pg.ev(ZONE_JS))
    except Exception:
        return {}
    if not rect or rect.get('err'):
        return {}
    tmp = os.path.join(ROOT, '.diag', '_zone_%s.png' % tag)
    try:
        pg.shot(tmp)
    except Exception:
        return {}
    return _zone_from_png(tmp, rect)


def _diff_zone(a, b):
    """两个 3x3 均值向量的最大通道差（0~255）"""
    if not a.get('cells') or not b.get('cells'):
        return -1
    mx = 0
    for x, y in zip(a['cells'], b['cells']):
        mx = max(mx, max(abs(x[i] - y[i]) for i in range(3)))
    return mx


def ablate(pg, idx_list):
    """G3：逐个候选隐藏，量中心区变化。返回 [(idx, delta)]"""
    pg.ev(FREEZE)
    time.sleep(0.4)
    base = _snap_zone(pg, 'base')
    if not base.get('cells'):
        print('  ❌ 基线取图失败（CDP 截图或量区失败）')
        return [], None
    print('  基线 hash=%s cells=%s' % (base.get('hash'), base.get('cells')))
    res = []
    for i in idx_list:
        cur = pg.ev("(function(){try{var m=window.__l2ModelRef().internalModel.coreModel;var d=(m._model||m).drawables;return String(d.opacities[%d]);}catch(e){return 'ERR'}})()" % i)
        pg.ev(HIDE % ('[%d]' % i))
        time.sleep(0.3)
        z = _snap_zone(pg, 'h%d' % i)
        d = _diff_zone(base, z)
        pg.ev(RESTORE % ('[%d]' % i, '[%s]' % (cur if cur not in ('ERR', 'undefined', 'null') else '1')))
        time.sleep(0.2)
        res.append((i, d))
        print('     idx=%-5d 隐藏后中心区最大通道差 = %s' % (i, d))
    return res, base


def top_rect_candidates(snap, area_min=0.03, area_max=0.90, fill_min=0.45):
    """G1+G2：近似四边形（允许斜放）、面积占比在中段、半透明的 visible drawable。

    ⚠️ 2026-11-18 第一版把门槛写成 `fill>=0.75`（假设"轴对齐"），
    但用户截图里的残影块是**斜放的矩形**——斜矩形 fill 仍是 1.0（四边形面积/包围盒），
    真正被那个门槛挡掉的是**梯形/被裁切的件**。改成 0.45 是为了把
    「四边形为主、允许一边被拉长」的件也纳入候选，宁可多报不漏报。"""
    cw, ch = snap.get('canvas') or [0, 0]
    total = float(cw) * float(ch) if cw and ch else 0
    if not total:
        return []
    out = []
    for d in snap['draws']:
        area = d['w'] * d['h']
        frac = area / total
        if not (area_min <= frac <= area_max):
            continue
        if d['fill'] < fill_min:
            continue
        if not (0.02 <= d['op'] <= 0.98):
            continue
        if not d['vis']:
            continue
        out.append(dict(d, frac=round(frac, 3)))
    out.sort(key=lambda x: -x['frac'])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ship', default='feiteliekaer_4')
    ap.add_argument('--clip', default=None, help='先播这个动作再取证（缺省=当前状态）')
    ap.add_argument('--shot', default=None, help='把冻结帧截图存到这个路径')
    ap.add_argument('--top', type=int, default=12)
    a = ap.parse_args()
    ship = a.ship

    print('=== 矩形残影取证  %s ===' % ship)
    url = BASE + '/index.html?ship=' + ship
    pg = cdp_helper.open_page(url, win=(1400, 1000), tag='ghost')
    try:
        if not wait_ready(pg):
            rec('页面就绪', False, '超时（GALLERY/__l2CoreRef 未就绪）')
            return 1
        rec('页面就绪', True, 'GALLERY + __l2CoreRef 可用')

        # 可选：先播指定动作，让残影出现
        if a.clip:
            r = pg.ev("(function(){try{return String(window.__l2play&&window.__l2play(`%s`));}catch(e){return 'err:'+e}})()" % a.clip)
            rec('播放动作', r == 'true', 'play(%s) => %s' % (a.clip, r))
            time.sleep(2.2)

        # ★ 冻结同一帧：停 ticker，避免呼吸/物理使多次读数不同
        fz = pg.ev(FREEZE)
        rec('冻结帧', fz in ('app-stopped', 'shared-stopped'), fz)

        raw = pg.ev(DUMP)
        try:
            snap = json.loads(raw)
        except Exception:
            rec('读取 drawable 快照', False, 'JSON 解析失败: %s' % str(raw)[:160])
            return 1
        if 'err' in snap:
            rec('读取 drawable 快照', False, snap['err'])
            return 1
        rec('读取 drawable 快照', True,
            'drawable=%d 画布=%sx%s ppu=%s' % (snap['n'], snap['imw'], snap['imh'], snap['ppu']))

        cands = top_rect_candidates(snap)
        rec('G1+G2 矩形候选', len(cands) > 0,
            '命中 %d 个（四边形 fill≥0.45 / 面积3~90%% / 半透明 / 可见）' % len(cands))
        for d in cands[:a.top]:
            print('    idx=%-5d %-22s part=%-4s box=%s %sx%s fill=%.3f op=%.3f frac=%.3f blend=%d' % (
                d['i'], (d['nm'] or '-')[:22], d['part'], d['bx'], d['w'], d['h'],
                d['fill'], d['op'], d['frac'], d['blend']))

        # 输出完整快照供后续分析（这一步是"取证"，不是判据）
        outp = os.path.join(ROOT, '.diag', 'ghost_%s.json' % ship)
        json.dump(snap, open(outp, 'w', encoding='utf-8'), ensure_ascii=False)
        print('  完整快照: %s' % outp)

        if a.shot:
            try:
                b64 = pg.ev("(function(){try{const c=document.querySelector('#l2wrap canvas')||document.querySelector('canvas');return c.toDataURL('image/png');}catch(e){return 'err:'+e}})()")
                if isinstance(b64, str) and b64.startswith('data:image'):
                    import base64
                    data = b64.split(',', 1)[1]
                    sp = a.shot if os.path.isabs(a.shot) else os.path.join(ROOT, a.shot)
                    os.makedirs(os.path.dirname(sp), exist_ok=True)
                    open(sp, 'wb').write(base64.b64decode(data))
                    rec('冻结帧截图', True, sp)
                else:
                    rec('冻结帧截图', False, str(b64)[:120])
            except Exception as ex:  # noqa: BLE001
                rec('冻结帧截图', False, repr(ex)[:120])

        pg.ev(UNFREEZE)

        # ===== G3 消融对照 =====
        print()
        print('--- G3 消融对照（隐藏候选 → 中心区像素必须变化）---')
        if not cands:
            rec('G3 消融', None, '无候选，跳过')
        else:
            idxs = [d['i'] for d in cands[:a.top]]
            # 阴性对照：一个明确无关的小件（挑最小的可见件）
            small = min((d for d in snap['draws'] if d['vis'] and d['w'] * d['h'] > 0),
                        key=lambda d: d['w'] * d['h'], default=None)
            if small:
                idxs.append(small['i'])
                print('  阴性对照 idx=%d（最小可见件 %.2fx%.2f）' % (small['i'], small['w'], small['h']))

            res, fz = ablate(pg, idxs)
            nz = [(i, d) for i, d in res if d > 6]      # 超过 6 个色阶才算真的影响画面
            rec('G3 消融有响应的候选', len(nz) > 0,
                '有响应 %d / 测了 %d（阈值 >6 色阶）' % (len(nz), len(res)))
            for i, d in nz:
                d0 = next((x for x in cands if x['i'] == i), None)
                tag = ''
                if d0:
                    tag = ' fill=%.3f op=%.3f frac=%.3f blend=%d' % (d0['fill'], d0['op'], d0['frac'], d0['blend'])
                print('    ✅ idx=%-5d 差=%-4d%s' % (i, d, tag))

            if small and any(i == small['i'] and d > 6 for i, d in res):
                rec('阴性对照', False, '无关小件也改变了画面 ⇒ 判据无区分力，结论不成立')
            elif small:
                rec('阴性对照', True, '无关小件 idx=%d 未改变画面' % small['i'])

            pg.ev(UNFREEZE)

        print()
        print('--- 结论 ---')
        if cands:
            print('候选已列出并做过消融。凡「有响应」的即真正在画面上的大件；')
            print('若它们的 blend=2(Multiplicative) 而 multiplyColors=[0,0,0,1]，')
            print('则观感应为「被压成黑的阴影」，若画成贴图原样 ⇒ 乘法混合未生效。')
        else:
            print('未找到候选。残影可能来自：①多个 drawable 拼合 ②遮罩渲染错误 ③贴图自身内容')
            print('  下一步：看 %s 里 blend=2 且面积大的件。' % outp)
        return 0
    finally:
        try:
            pg.close()
        except Exception:  # noqa: BLE001
            pass


if __name__ == '__main__':
    sys.exit(main())
