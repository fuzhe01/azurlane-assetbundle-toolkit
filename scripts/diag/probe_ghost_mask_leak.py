# -*- coding: utf-8 -*-
"""probe_ghost_mask_leak.py — 检验「灰色虚影矩形 = mask 缓冲被当成普通纹理采样」这个假设。

## 为什么这条假设最强（不是猜的，是从形态反推）
```
用户描述：一块规整矩形，里面是**整体缩小的一份角色**（定格缩影）
mask 缓冲里装的正是：**整张模型被缩小画进一张正方形 RT**
⇒ 只要某个 drawable 的 mask 矩阵/通道号绑定错（或该件本该 maskCounts=0 却绑了 mask 纹理），
   它就会采样到「缩小的整人」⇒ 视觉上就是「矩形里一个缩小的人」
```
旁证：`gallery_src/index.html` 把 mask RT 上限提到 2048「仍不够」——
如果是**分辨率不足**，放大缓冲会改善；但如果是**矩阵/通道绑错**，
放大缓冲只会让错误内容更清楚 ⇒ 与用户观察一致。

## 历史为什么没验成（必须记下来，否则会重犯）
`test_mask_hypothesis.py` 关掉 `renderer._clippingManager` 后「变化 0」，
但同一文档写明「app.ticker 冻结从未生效」⇒ **那次测量本身无效**，
不是假设被否证。本轮已有可验证的冻结（连拍两帧差 0.0%）。

## 判据（三条）
```
M1 结构   列出所有 maskCounts>0 的 drawable 及其 mask 索引，以及 clippingContext 数量
          若 mask 索引出现「指向不存在/越界的 context」⇒ 直接抓包
M2 消融   冻结同一帧，把 maskCounts 全置 0（= 全部不裁切）⇒ 画面必须显著变化
          阴性：把 maskCounts 写回原值 ⇒ 画面必须回到 M2 之前（0.0%）
M3 定位   若某件本应无 mask 却被绑定（或反之），逐个关掉它的 mask 看画面
```

用法：py -3 scripts/diag/probe_ghost_mask_leak.py
"""
import json
import os
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')

import ghost_lab as GL  # noqa: E402

OUT = os.path.join(ROOT, '.diag', 'ghost_rect', 'maskleak')

MASK_INFO = r"""(function(){try{
  var im=window.__l2ModelRef().internalModel, c=im.coreModel, r=im.renderer;
  var n=c.getDrawableCount(), withMask=[], counts={};
  for(var i=0;i<n;i++){
    /* ⚠️ getDrawableMaskCounts 在本项目 wrapper 上是**按索引取单值**；
       不传索引会返回整张 Uint8Array ⇒ 之前打成 mc=[整表] ⇒ 判定全 0（仪器 bug）。 */
    var mc=0; try{ var _m=c.getDrawableMaskCounts(i); mc=(typeof _m==='number')?_m:Number(_m[i]); }catch(e){ mc=-1; }
    counts[mc]=(counts[mc]||0)+1;
    if(mc>0){
      var ms=[]; try{ ms=Array.from(c.getDrawableMasks(i)).slice(0,8); }catch(e){ ms=['ERR']; }
      withMask.push([i, String(c.getDrawableId(i)), mc, ms,
                     +(c.getDrawableOpacity(i)).toFixed(3),
                     c.getDrawableDynamicFlagIsVisible(i)?1:0]);
    }
  }
  var cm=r._clippingManager||null;
  var ctxMask=(cm&&cm._clippingContextListForMask)?cm._clippingContextListForMask.length:null;
  var ctxDraw=(cm&&cm._clippingContextListForDraw)?cm._clippingContextListForDraw.length:null;
  var bufSet=null; try{ bufSet=cm._clippingMaskBufferSize; }catch(e){}
  return JSON.stringify({
    drawableCount:n, maskCountHist:counts, withMaskCount:withMask.length,
    withMask: withMask.slice(0,80),
    ctxMask:ctxMask, ctxDraw:ctxDraw, bufSize:bufSet,
    isUsingMasking: c.isUsingMasking()
  });
}catch(e){return 'ERR '+e}})()"""

KILL_MASKS = r"""(function(){try{
  var c=window.__l2ModelRef().internalModel.coreModel;
  var d=c._model.drawables;
  if(!window.__maskOrig){ window.__maskOrig=Array.from(d.maskCounts); }
  for(var i=0;i<d.maskCounts.length;i++){ d.maskCounts[i]=0; }
  return 'masks-zeroed('+d.maskCounts.length+')';
}catch(e){return 'ERR '+e}})()"""

RESTORE_MASKS = r"""(function(){try{
  var c=window.__l2ModelRef().internalModel.coreModel;
  var d=c._model.drawables, o=window.__maskOrig;
  if(!o) return 'no-orig';
  for(var i=0;i<o.length;i++){ d.maskCounts[i]=o[i]; }
  return 'masks-restored';
}catch(e){return 'ERR '+e}})()"""


def diff_pct(a, b):
    import numpy as np
    from PIL import Image
    A = np.asarray(Image.open(a).convert('RGB'), dtype=np.int16)
    B = np.asarray(Image.open(b).convert('RGB'), dtype=np.int16)
    if A.shape != B.shape:
        return None, None
    d = np.abs(A - B).sum(axis=2)
    m = d > 24
    pct = round(100.0 * float(m.mean()), 3)
    box = None
    if m.any():
        ys, xs = np.nonzero(m)
        h, w = m.shape
        box = [round(xs.min() / w, 3), round(ys.min() / h, 3),
               round(xs.max() / w, 3), round(ys.max() / h, 3)]
    return pct, box


def main():
    os.makedirs(OUT, exist_ok=True)
    pg = GL.open_ship('feiteliekaer_4', tag='gmask')
    try:
        clip = GL.canvas_clip(pg, scale=0.5)
        print('freeze:', GL.freeze(pg))
        ok, pct = GL.freeze_ok(pg, clip, OUT)
        print('冻结判据: ok=%s 连拍=%s%%' % (ok, pct))
        if not ok:
            return

        info = json.loads(pg.ev(MASK_INFO) or '{}')
        with open(os.path.join(OUT, 'maskinfo.json'), 'w', encoding='utf-8') as f:
            json.dump(info, f, ensure_ascii=False, indent=1)
        print('\n=== M1 结构 ===')
        print('drawableCount=%s  isUsingMasking=%s' % (info.get('drawableCount'),
                                                       info.get('isUsingMasking')))
        print('maskCounts 直方图:', info.get('maskCountHist'))
        print('有 mask 的件数:', info.get('withMaskCount'))
        print('clippingContext: mask=%s draw=%s bufSize=%s'
              % (info.get('ctxMask'), info.get('ctxDraw'), info.get('bufSize')))
        for row in info.get('withMask', [])[:30]:
            print('   idx=%-5d %-12s masks=%s op=%-6s vis=%s'
                  % (row[0], row[1], row[3], row[4], row[5]))

        base = os.path.join(OUT, 'base.png')
        GL.shot_clip(pg, base, clip)

        print('\n=== M2 消融：全部 maskCounts 置 0 ===')
        print(' ', pg.ev(KILL_MASKS))
        time.sleep(0.4)
        p1 = os.path.join(OUT, 'nomask.png')
        GL.shot_clip(pg, p1, clip)
        d1, box1 = diff_pct(base, p1)
        print('  画面变化: %s%%  包围盒 %s' % (d1, box1))

        print('\n=== M2 阴性：恢复 maskCounts ===')
        print(' ', pg.ev(RESTORE_MASKS))
        time.sleep(0.4)
        p2 = os.path.join(OUT, 'restore.png')
        GL.shot_clip(pg, p2, clip)
        d2, _ = diff_pct(base, p2)
        print('  恢复后差异: %s%%（应为 0）' % d2)

        print('\n判据: M1=%s  M2阳性(变化>1%%)=%s  M2阴性(恢复≈0)=%s'
              % ('ok' if info.get('withMaskCount') else '无 mask 件',
                 (d1 is not None and d1 > 1.0),
                 (d2 is not None and d2 < 0.1)))
    finally:
        try:
            GL.thaw(pg)
        except Exception:
            pass
        pg.close()


if __name__ == '__main__':
    main()
