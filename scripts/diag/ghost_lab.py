# -*- coding: utf-8 -*-
"""ghost_lab.py — 「灰色虚影矩形」取证用的实验台：开页 / 精确裁剪截图 / 按 drawable 消融。

三个能力，都是 2026-11-18 那轮缺失或做错的地方：

## 1 裁剪截图（不裁就量不出画面分割）
整页截图里有顶栏、控制条、右侧面板。实测本机视口 1370×905，
Live2D canvas 只占 `x=292.4 y=45 w=1049 h=779`（`#l2wrap` 与它一致），
其余 30% 宽度全是 UI。**不裁的话 3×3 分块会有一大半量到面板**，
「某格变亮」可能只是 UI 高亮 ⇒ 判据当场失效。
⇒ `shot_clip()` 用 canvas 的 `getBoundingClientRect()` 直接给 CDP clip。

## 2 按 drawable 索引消融（2026-11-18 做不到，现在可以）
实测本项目的 core wrapper **没有** `setDrawableOpacity`（undefined），
但底层 `core._model.drawables.opacities` 是 **Float32Array(1651)**，可写。
⚠️ 写进去之后 `core.update()` 会把它**重新算回原值**（实测 idx2: before=1 → afterSet=0 → afterUpdate=1）。
⇒ 必须在 `core.update()` **之后**写，才能影响本帧绘制。
⇒ `install_mask()` 包住 `internalModel.coreModel.update`，在 orig 返回后按集合清零。
⇒ 判据（已实测）：mask 生效时 `getDrawableOpacity(k)==0`；且 `core.update()` 不会被这层遮蔽破坏
   （下一个 tick 的 update 会重新算，我们在其后再次清零，所以持续有效）。

## 3 参数写入走产品入口
`core.setParameterValueById` 会被页面每帧 `paramExec` 覆写 ⇒ 假阴性。
写 `window.__l2DragTarget[param]`，由页面自己的每帧消费逻辑以 P_REL 写入。

## 4 冻结（本轮最关键的机制，缺它则任何「压一次测一次」都无效）
实测：压掉一个**本来 op=0、绝不该影响画面**的 drawable，画面仍变化 **4.1%~11.4%**，
恢复后再测仍变 **11.5%~12.6%** —— 不是消融失效，是画面自己在动（呼吸/物理/待机）。
```
错法 A  PIXI.Ticker.shared.stop()
        ⇒ rAF 停摆，Chrome 认为页面无新帧，
          下次 Page.captureScreenshot 挂住直至 ws 被重置（ConnectionResetError 10054）
错法 B  冻结后调 step() 再比
        ⇒ step 让动画真的走 ms 毫秒 ⇒ 「恢复后差异」读到的是动画位移
正确    mdl.update 置为空操作（rAF 照跑、像素冻结、截图正常返回）
判据    freeze_ok()：冻住后连拍两帧，逐像素差必须 ≈0 —— 实测可做到 0.0%
```
⇒ 消融对比必须**同一冻结帧内**完成：改 opacity → 连拍，中间不调 `step()`。

## 5 CDP 容量（不降采样就跑不完）
1049×779 PNG ≈370 KB/张，连续约 40 张后浏览器重置 ws（实测）。
⇒ 扫描阶段用 `scale=0.35` + JPEG(q85)（约 40 KB/张）。
   度量本身只需 320 长边（`ghost_rect_metrics.WORK_EDGE`），降采样无损于判据。

用法（被探针 import）：
```
import ghost_lab as GL
pg = GL.open_ship('feiteliekaer_4')          # 带 3 次重试
clip = GL.canvas_clip(pg, scale=0.35)
GL.shot_clip(pg, '.diag/ghost_rect/a.jpg', clip, jpeg=85)
GL.freeze(pg); GL.freeze_ok(pg, clip)        # 先冻结并验证
GL.install_mask(pg)                          # 装消融层
GL.set_mask(pg, [845, 846])                  # 只让这两个不画；传 [] 恢复
GL.thaw(pg)                                  # 收尾必须解冻
```
"""
import base64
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


# ───────────────────────── 开页 ─────────────────────────
def open_ship(ship, win=(1400, 1000), tag='glab', timeout=80, tries=3):
    """打开 `?ship=<ship>` 并等到 `__l2ShipParamOk===true`。

    ⚠️ 判据必须落 `__l2ShipParamOk`（本金皮肤参数是否 accept），
    不能落「tabs 存在」或「core 存在」—— 之前 bug 就是模型没按 skin 加载但 core 有。

    ⚠️ 重试：本机实测 CDP websocket 偶发 `ConnectionResetError 10054`
    （浏览器侧重置，尤其在前一轮刚关页面后立刻开新页时）。
    这是**客户端连接问题、不是产品行为**，必须自愈，否则一次抖动就把整轮取证作废。
    """
    last = None
    for attempt in range(tries):
        url = '%s/index.html?ship=%s' % (BASE, ship)
        pg = None
        try:
            pg = cdp_helper.open_page(url, win=win, tag='%s%d' % (tag, attempt))
            t0 = time.time()
            while time.time() - t0 < timeout:
                time.sleep(1.0)
                if pg.ev("(function(){try{return window.__l2ShipParamOk?'y':'n'}"
                         "catch(e){return 'n'}})()") == 'y':
                    time.sleep(2.0)
                    return pg
            last = 'timeout: __l2ShipParamOk 未变 true'
        except Exception as ex:
            last = '%s: %s' % (type(ex).__name__, str(ex)[:160])
            try:
                if pg is not None:
                    pg.close()
            except Exception:
                pass
            time.sleep(2.5 * (attempt + 1))
    raise RuntimeError('open_ship 失败（%d 次）：%s' % (tries, last))


# ───────────────────── 画布矩形 / 裁剪截图 ─────────────────────
def canvas_rect(pg):
    """返回 canvas 的屏幕矩形（CSS 像素）与 DPR。"""
    s = pg.ev(r"""(function(){try{
      var cv=document.querySelector('#l2wrap canvas')||document.querySelector('canvas');
      if(!cv) return 'null';
      var r=cv.getBoundingClientRect();
      return JSON.stringify({x:r.x,y:r.y,w:r.width,h:r.height,
                             dpr:window.devicePixelRatio,
                             vw:innerWidth, vh:innerHeight,
                             aw:cv.width, ah:cv.height});
    }catch(e){return 'ERR '+e}})()""")
    if not s or s == 'null' or str(s).startswith('ERR'):
        raise RuntimeError('取不到 canvas 矩形: %s' % s)
    return json.loads(s)


def canvas_clip(pg, scale=1.0):
    """给 `Page.captureScreenshot` 的 clip 参数。

    `scale` <1 会按比例缩小输出像素：本轮度量在 320 长边上做（`ghost_rect_metrics.WORK_EDGE`），
    而画布 CSS 尺寸 1049×779、设备像素 2098×1558。
    ⇒ `scale=0.35` 输出 367×273，仍高于 320 的度量需求，但传输量降一个数量级。
    实测不降时连续 20~30 张截图后 CDP 必被浏览器重置（`ConnectionResetError 10054`），
    降下来后能稳定跑完整轮扫描。
    """
    r = canvas_rect(pg)
    return {'x': r['x'], 'y': r['y'], 'width': r['w'], 'height': r['h'],
            'scale': float(scale)}


def shot_clip(pg, path, clip=None, jpeg=None):
    """只截 Live2D 画布。`clip=None` 时自动取。

    `jpeg=<quality>` 时输出 JPEG：实测本画布 1049×779 的 PNG 约 370 KB、JPEG(q=85) 约 40 KB。
    本轮需要成百上千次截图，PNG 的传输量会把 CDP websocket 拖到 `ConnectionResetError`
    （实测连续 30+ 张后必断）⇒ 扫描阶段一律用 JPEG，只有最终留档帧才用 PNG。
    """
    if clip is None:
        clip = canvas_clip(pg)
    if jpeg:
        raw = pg.cmd('Page.captureScreenshot', {'format': 'jpeg', 'quality': int(jpeg), 'clip': clip})
    else:
        raw = pg.cmd('Page.captureScreenshot', {'format': 'png', 'clip': clip})
    d = base64.b64decode(raw['data'])
    with open(path, 'wb') as f:
        f.write(d)
    return path


# ─────────────────── drawable 消融（opacity 清零）───────────────────
INSTALL = r"""(function(){try{
  var im=window.__l2ModelRef().internalModel, c=im.coreModel;
  if(c.__ghostMaskInstalled) return 'already';
  window.__ghostMaskSet = window.__ghostMaskSet || {};
  var d=c._model.drawables;
  if(!d || !d.opacities) return 'no-opacities';
  var orig=c.update.bind(c);
  window.__ghostMaskStats={updateCalls:0, zeroed:0, lastN:0};
  c.update=function(){
    var r=orig.apply(null, arguments);
    try{
      var s=window.__ghostMaskSet, n=0;
      for(var k in s){ if(s[k]){ var i=+k; if(i>=0 && i<d.opacities.length){ d.opacities[i]=0.0; n++; } } }
      window.__ghostMaskStats.updateCalls++;
      window.__ghostMaskStats.zeroed+=n;
      window.__ghostMaskStats.lastN=n;
    }catch(e){ window.__ghostMaskErr=String(e); }
    return r;
  };
  c.__ghostMaskInstalled=true;
  return 'installed';
}catch(e){return 'ERR '+e}})()"""


def install_mask(pg):
    r = pg.ev(INSTALL)
    return r


def set_mask(pg, indices):
    """设置「要压成透明」的 drawable 索引集合；`[]` 恢复全部。返回设置后的条数。"""
    body = ''.join('s[%d]=1;' % int(i) for i in indices)
    js = ("(function(){var s=window.__ghostMaskSet=window.__ghostMaskSet||{};"
          "for(var k in s){ delete s[k]; }%s"
          "var n=0; for(var k2 in s){ n++; } return n;})()" % body)
    return pg.ev(js)


def mask_stats(pg):
    s = pg.ev("JSON.stringify(window.__ghostMaskStats||null)")
    try:
        return json.loads(s or 'null')
    except Exception:
        return None


def read_opacities(pg, idxs):
    js = ("(function(){try{var c=window.__l2ModelRef().internalModel.coreModel;var o={};"
          + ''.join("o[%d]=c.getDrawableOpacity(%d);" % (int(i), int(i)) for i in idxs)
          + "return JSON.stringify(o)}catch(e){return 'ERR '+e}})()")
    s = pg.ev(js)
    try:
        return json.loads(s)
    except Exception:
        return s


# ─────────────────── 参数写读（走产品入口）───────────────────
def param_info(pg, name):
    s = pg.ev("(function(){try{var c=window.__l2ModelRef().internalModel.coreModel;"
              "var i=c.getParameterIndex(%s); if(i<0) return 'null';"
              "return JSON.stringify({i:i,min:c.getParameterMinimumValue(i),"
              "max:c.getParameterMaximumValue(i),def:c.getParameterDefaultValue(i),"
              "cur:c.getParameterValueByIndex(i)})}catch(e){return 'ERR '+e}})()" % json.dumps(name))
    if not s or s == 'null' or str(s).startswith('ERR'):
        return None
    return json.loads(s)


def set_param(pg, name, v):
    pg.ev("(function(){window.__l2DragTarget=window.__l2DragTarget||Object.create(null);"
          "window.__l2DragTarget[%s]=%r;return 1})()" % (json.dumps(name), float(v)))


def clear_param(pg, name):
    pg.ev("(function(){try{delete window.__l2DragTarget[%s]}catch(e){};return 1})()" % json.dumps(name))


def read_param(pg, name):
    s = pg.ev("(function(){try{return String(window.__l2ModelRef().internalModel.coreModel"
              ".getParameterValueById(%s))}catch(e){return 'ERR'}})()" % json.dumps(name))
    try:
        return float(s)
    except Exception:
        return None


# ─────────────────── drawable 名 / 索引清单 ───────────────────
def drawable_names(pg):
    """返回 [[idx, name], ...]。索引与名字**不是一回事**（g19 文档 F5：
    idx26=ArtMesh64、idx845=ArtMesh26），所以必须两个都带。"""
    s = pg.ev(r"""(function(){try{var c=window.__l2ModelRef().internalModel.coreModel;
      var n=c.getDrawableCount(), o=[];
      for(var i=0;i<n;i++){ o.push([i, String(c.getDrawableId(i))]); }
      return JSON.stringify(o);}catch(e){return 'ERR '+e}})()""")
    try:
        return json.loads(s)
    except Exception:
        return []


# ─────────────────── 冻结 / 步进（消融实验的硬前提）───────────────────
# ## 为什么必须冻结
# `selftest_ghost_ablation.py` 实测：压掉一个本来 op=0 的件，画面仍变化 **10.156%** ——
# 这不是消融失效，是**画面在呼吸/物理/待机动画里自己动了**。
# 同一原因让「恢复后变化 11.507%」也读成失败。
# ⇒ 任何「压一次测一次」的判据，在会动的画面上**必然假阳性/假阴性**。
# 反例链：2026-11-18 那轮 `bisect_ghost.py` 也是被这个坑吞掉信号（单次噪声极差 85%）。
#
# ## 手段
# Live2D 走 `PIXI.Ticker.shared`（不是 app.ticker，见 gallery_src 的 S794 注释）。
# `Ticker.shared.stop()` 之后渲染循环停摆 ⇒ 同一帧可以反复截图且完全相同。
# 需要推进时用 `Ticker.shared.update(t)` 手动步进一帧。
# 判据：冻结后连续两张截图的逐像素差必须 ≈0（`freeze_ok()` 用这个）。

FREEZE = r"""(function(){try{
  var T=window.PIXI&&PIXI.Ticker&&PIXI.Ticker.shared;
  var m=null; try{ m=window.__l2ModelRef(); }catch(e){}
  if(!m) return 'no-model';
  if(!window.__ghostFreeze){
    window.__ghostFreeze={ origUpdate:m.update, model:m, T:T };
    /* ⚠️ 不能 Ticker.shared.stop()：
       实测停掉后 rAF 不再跑，Chrome 认为页面无新帧，
       下一次 Page.captureScreenshot 会挂住直至 websocket 被重置（ConnectionResetError 10054）。
       ⇒ 正确做法是**让 rAF 继续跑，但把模型 update 变成空操作**：
         画面像素冻结不变，页面仍被判定为活跃，截图正常返回。 */
    m.update=function(){ return undefined; };
  }
  window.__ghostFrozen=true;
  return 'frozen(update=NULL, ticker started='+((T&&T.started)||false)+')';
}catch(e){return 'ERR '+e}})()"""

THAW = r"""(function(){try{
  var f=window.__ghostFreeze;
  if(f && f.model){ f.model.update=f.origUpdate; }
  window.__ghostFreeze=null;
  window.__ghostFrozen=false;
  return 'thawed';
}catch(e){return 'ERR '+e}})()"""

STEP = ("(function(){try{var f=window.__ghostFreeze;"
        "if(!f||!f.model) return 'not-frozen';"
        "f.origUpdate.call(f.model, %r);"
        "return 'stepped';}catch(e){return 'ERR '+e}})()")


def freeze(pg):
    return pg.ev(FREEZE)


def thaw(pg):
    return pg.ev(THAW)


def step(pg, ms=16.7):
    """手动推进一帧（仅在冻结后有效）。

    冻结是「把 `mdl.update` 置为空操作」，所以步进就是「调一次原始 update」。
    ⚠️ 这一步会让画面**真的变**（动画推进 ms 毫秒）⇒
       消融实验的「压前后对比」不能在两次 step 之间做，
       必须在**同一冻结帧内**改 opacity 再连拍（见 selftest_ghost_ablation 的注释）。
    """
    return pg.ev(STEP % (float(ms) / 1000.0))


def frozen(pg):
    return pg.ev("String(!!window.__ghostFrozen)")


def freeze_ok(pg, clip=None, tmpdir=None, tries=3):
    """冻结是否真生效：连续两张截图的逐像素差必须 ≈0。返回 (ok, pct)。"""
    import numpy as np
    from PIL import Image
    tmpdir = tmpdir or os.path.join(ROOT, '.diag', 'ghost_rect')
    os.makedirs(tmpdir, exist_ok=True)
    a = os.path.join(tmpdir, '_fz_a.png')
    b = os.path.join(tmpdir, '_fz_b.png')
    best = 999.0
    for _ in range(tries):
        try:
            shot_clip(pg, a, clip)
            shot_clip(pg, b, clip)
        except Exception:
            return False, None
        A = np.asarray(Image.open(a).convert('RGBA'), dtype=np.int16)
        B = np.asarray(Image.open(b).convert('RGBA'), dtype=np.int16)
        if A.shape != B.shape:
            return False, None
        pct = round(100.0 * float((np.abs(A - B).sum(axis=2) > 24).mean()), 3)
        best = min(best, pct)
        if best < 0.05:
            return True, best
        time.sleep(0.25)
    return False, best
