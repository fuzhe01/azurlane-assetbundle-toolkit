# -*- coding: utf-8 -*-
"""probe_ghost_mask_source.py — 把 mask 源（idx845 / ArtMesh26）本身画出来，看它到底是什么。

## 决定性假设（本轮最强的一条）
```
实测 mask 结构：1651 件里 122 件带 mask，**全部**指向 idx 845（ArtMesh26）
而 g19 已证：845 恒 op=0 / vis=0 ⇒ 它自己不画，只当遮罩源（fan-in）
⇒ 如果 845 的几何是「一块覆盖整人的四边形」，它作为 mask 是正常的；
   如果 845 的几何是「一块矩形，其 UV 采样到被缩小的整张模型」，
   那么只要有任何一个件错误地采样了 mask 纹理，画面上就会出现
   **「一块矩形，里面是整体缩小的一份角色」** —— 与用户描述的现象逐字吻合。
```

## 本探针做什么
```
S1 几何   打印 845 的顶点、包围盒、顶点数、UV 范围
S2 材质   blend / culling / 双面 / renderOrder
S3 逆推   把 845 的 opacity 从 0 提到 1（它本来是遮罩源、不该被画）
          ⇒ 若画面出现「矩形里的缩小人」= 该件的贴图/UV 就是这个内容
          ⇒ 若画面出现「一块纯色/大面积遮罩」= 它是普通遮罩几何
S4 阴性   恢复 opacity=0 ⇒ 画面必须回到原状
```
判据用**逐像素差 + 规整矩形检测**，不用坐标（坐标已被证伪）。

用法：py -3 scripts/diag/probe_ghost_mask_source.py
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
import ghost_rect_metrics as GM  # noqa: E402

OUT = os.path.join(ROOT, '.diag', 'ghost_rect', 'masksrc')
MASK_IDX = 845

INFO = r"""(function(){try{
  var c=window.__l2ModelRef().internalModel.coreModel;
  var i=%d;
  var v=c.getDrawableVertexPositions(i), uv=c.getDrawableVertexUvs(i);
  var x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
  for(var k=0;k<v.length;k+=2){var x=v[k],y=v[k+1];
    if(x<x0)x0=x; if(x>x1)x1=x; if(y<y0)y0=y; if(y>y1)y1=y;}
  var u0=1e9,v0_=1e9,u1=-1e9,v1=-1e9;
  for(var k2=0;k2<uv.length;k2+=2){var u=uv[k2],w=uv[k2+1];
    if(u<u0)u0=u; if(u>u1)u1=u; if(w<v0_)v0_=w; if(w>v1)v1=w;}
  var mc=0; try{var _m=c.getDrawableMaskCounts(i); mc=(typeof _m==='number')?_m:Number(_m[i]);}catch(e){}
  return JSON.stringify({
    idx:i, name:String(c.getDrawableId(i)),
    vertexCount:c.getDrawableVertexCount(i),
    indexCount:c.getDrawableVertexIndexCount(i),
    textureIndex:c.getDrawableTextureIndices(i),
    op:+(c.getDrawableOpacity(i)).toFixed(4),
    vis:c.getDrawableDynamicFlagIsVisible(i),
    blend:c.getDrawableBlendMode(i), culling:c.getDrawableCulling(i),
    maskCounts:mc, masks:Array.from(c.getDrawableMasks(i)),
    renderOrder:c.getDrawableRenderOrders(i),
    bbox:[+x0.toFixed(2),+y0.toFixed(2),+x1.toFixed(2),+y1.toFixed(2)],
    uvBbox:[+u0.toFixed(4),+v0_.toFixed(4),+u1.toFixed(4),+v1.toFixed(4)],
    verts:(function(){var o=[];for(var k=0;k<Math.min(v.length,24);k+=2)o.push([+v[k].toFixed(2),+v[k+1].toFixed(2)]);return o;})()
  });
}catch(e){return 'ERR '+e}})()""" % MASK_IDX

SET_OP = ("(function(){try{var c=window.__l2ModelRef().internalModel.coreModel;"
          "var d=c._model.drawables;"
          "if(!window.__m845){window.__m845=d.opacities[%d];}"
          "d.opacities[%d]=%r;"
          "return 'op='+c.getDrawableOpacity(%d);}catch(e){return 'ERR '+e}})()")


def diff_pct(a, b):
    import numpy as np
    from PIL import Image
    A = np.asarray(Image.open(a).convert('RGB'), dtype=np.int16)
    B = np.asarray(Image.open(b).convert('RGB'), dtype=np.int16)
    if A.shape != B.shape:
        return None
    d = np.abs(A - B).sum(axis=2)
    return round(100.0 * float((d > 24).mean()), 3)


def main():
    os.makedirs(OUT, exist_ok=True)
    pg = GL.open_ship('feiteliekaer_4', tag='g845')
    try:
        clip = GL.canvas_clip(pg, scale=0.5)
        print('freeze:', GL.freeze(pg))
        ok, pct = GL.freeze_ok(pg, clip, OUT)
        print('冻结判据: ok=%s 连拍=%s%%' % (ok, pct))
        if not ok:
            return

        info = json.loads(pg.ev(INFO) or '{}')
        print('\n=== S1/S2 mask 源（idx %d）===' % MASK_IDX)
        print(json.dumps(info, ensure_ascii=False, indent=1))

        base = os.path.join(OUT, 'base.png')
        GL.shot_clip(pg, base, clip)

        print('\n=== S3 把它画出来（op 0 -> 1）===')
        # 需要在 update 之后写：装一个「只对 845 生效」的 mask 层
        pg.ev("""(function(){try{
          var c=window.__l2ModelRef().internalModel.coreModel;
          var d=c._model.drawables;
          if(c.__m845hook) return 'already';
          var orig=c.update.bind(c);
          c.update=function(){ var r=orig.apply(null,arguments);
            if(window.__m845on){ d.opacities[%d]=1.0; } return r; };
          c.__m845hook=true; return 'hooked';
        }catch(e){return 'ERR '+e}})()""" % MASK_IDX)
        pg.ev("window.__m845on=true")
        GL.step(pg, 20.0)
        time.sleep(0.3)
        print('  读回 op =', pg.ev("String(window.__l2ModelRef().internalModel.coreModel.getDrawableOpacity(%d))" % MASK_IDX))
        p1 = os.path.join(OUT, 'mask_on.png')
        GL.shot_clip(pg, p1, clip)
        d1 = diff_pct(base, p1)
        r1 = GM.rect_candidates(p1)
        print('  画面变化: %s%%' % d1)
        print('  规整矩形: %d 个 %s' % (len(r1), json.dumps(r1[:1], ensure_ascii=False)))

        print('\n=== S4 阴性：恢复 op=0 ===')
        pg.ev("window.__m845on=false")
        GL.step(pg, 20.0)
        time.sleep(0.3)
        p2 = os.path.join(OUT, 'restore.png')
        GL.shot_clip(pg, p2, clip)
        d2 = diff_pct(base, p2)
        print('  恢复后差异: %s%%（应≈0）' % d2)

        print('\n结论文本输入：')
        print('  845 顶点数=%s 包围盒=%s UV=%s 纹理=%s'
              % (info.get('vertexCount'), info.get('bbox'),
                 info.get('uvBbox'), info.get('textureIndex')))
        print('  画出来后变化=%s%%  出现规整矩形=%d 个' % (d1, len(r1)))
    finally:
        try:
            GL.thaw(pg)
        except Exception:
            pass
        pg.close()


if __name__ == '__main__':
    main()
