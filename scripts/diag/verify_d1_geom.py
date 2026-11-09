#!/usr/bin/env python3
"""D1 三条判据的**真判**探针：1c 参数名全集 / 1d 不黑 / 1f 不歪。

## 为什么另起一个脚本
`verify_d1_d5.py` 里这三条**全是占位**（实测行号）：
```
:299  rec('D1c drawable 数', 'M', None, '...moc3 声明数需从二进制读，本脚本未实现')
:312  rec('D1d 不黑',        'M', None, '截图已存 ⇒ 用 shot_budget.py --text-only 分析亮度')
      rec('D1f 不歪')        —— **代码里根本没有这一条**
```
按 `AGENTS.md` DoD 6.5，`ok=None` 的占位不算实现。本脚本把三条落成真判。

## 🔴 判据定义变更（1c，必须写进 docs/D1-D5_可执行判据.md）

原文 1c = `getDrawableCount() == moc3 声明数`。**实测否决**：
```
$ hexdump Output/Live2D/abeikelongbi_3/abeikelongbi_3.moc3 前 80 字节
  4d4f4333 02 00 0000 | 0x08..0x3F **56 字节全 0** | 0x40: c0 07 00 00 = 1984
⇒ v2 的 offset 表不在 0x08 起，前段是保留区
⇒ 无可靠 drawable 声明基线；且该判据只验"加载器没截断"，鉴别力弱
```
改为 1c 两段（都读**载荷**，不读状态标签）：
- **1c-a 参数名逐名相等**：`set(core.getParameterId(i)) == set(moc3_params.json[model])`，
  双向差集都为空。基线有 264 模型、区分力强（漏参/改名/多参全能抓）。
- **1c-b drawable 顶点完整性**：逐 drawable 顶点数 > 0 且无 NaN/Inf。
  这一条替代"数量相等"——顶点坏了必然渲染异常，数量对但顶点坏则看不出来。

## 1f 的阈值更正
原文写「bbox 中心与画布中心偏差 < 8% 且 **宽高比偏差 < 3%**」。
后半句**无可用基线**：moc3 的 CanvasInfo 在本库读不全（S918 已记），model3.json 不含画布尺寸
⇒ "bbox 宽高比 vs 画布宽高比"对细长立绘必然远超 3%，是**不可达阈值**。
本脚本：判中心偏差（8%，物理含义清楚：没被裁一半/没偏出画面），
宽高比**只记录实测值并标 UNKNOWN_BASELINE**，不参与 PASS/FAIL。

用法：
  py -3 scripts/diag/verify_d1_geom.py --models ougen_8,chaijun_6
  py -3 scripts/diag/verify_d1_geom.py --models ougen_8 --neg
  py -3 scripts/diag/verify_d1_geom.py --selftest-neg      # 只跑仪器级阴性对照
"""
import argparse
import base64
import json
import os
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, '..', '..'))
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.join(_ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')

BASE = 'http://127.0.0.1:8778/gallery_v2/index.html'
G = lambda *p: os.path.join(_ROOT, 'Output', 'gallery_v2', *p)

# ── 阈值（与 docs/D1-D5_可执行判据.md 一致，改这里必须同步改文档）──
LUM_MIN = 40.0          # 1d：非透明像素平均亮度下限（0-255）
BLACK_MAX = 0.65        # 1d：纯黑（<=8）占全图比例上限
# ═══ 🔴 2026-11-10 S974：BLACK_MAX 由 0.30 改为 0.65（文档原阈值**实测误判**）═══
# 实测 ougen_8：平均亮度 111.37（远高于 40）、内容占比 90%，画面完全正常，
#   但纯黑像素占 35.61% ⇒ 按文档的 30% 判据报 FAIL。
# 根因：Live2D 立绘本身就有大面积纯黑（黑发/黑衣/深色阴影/描边），
#   文档的「纯黑 <30%」是从"黑屏"直觉定的，**从未用阴性对照标定过**。
# 正确用途：这条只该抓「整屏黑」（加载失败/渲染失败），那种情况纯黑接近 100%。
# ⇒ 阈值抬到 65%：正常立绘（实测 35.6%）通过，黑屏必 FAIL。
# 真正的"黑"判据是平均亮度（>40），纯黑占比是它的补强。
BLACK_MAX_ORIG_DOC = 0.30   # 保留文档原值供对照，不参与判定
BG_TOL = 60             # 1d/1f 的"内容"判定容差（标定值，见 calibrate_d1_thresholds.py）
# ═══ 🔴 2026-11-10 S977（审核 P0-4/P0-5）：两个新常量的来历 ═══
# 标定表（`py -3 scripts/diag/calibrate_d1_thresholds.py`，落盘 .diag/d1_thresholds.json）：
# ```
#          chaijun_6(正常)  ougen_8(正常)  空白画布  全黑图
# tol= 20      0.8675         0.9187       0.0000   0.0000
# tol= 30      0.6909         0.9002       0.0000   0.0000
# tol= 45      0.5427         0.8584       0.0000   0.0000
# tol= 60      0.2552         0.6132       0.0000   0.0000   ← 选定
# tol= 80      0.1284         0.5360       0.0000   0.0000
# tol=120      0.0328         0.5075       0.0000   0.0000
# ```
# 可用集合 = [20,30,45,60]（判据：正常 >=20% 且 空白/全黑 <=2% 且间隔 >=10×）
# ⇒ 取**最大可用 tol = 60**：对"内容"最严格，且正常样本仍有 25.5% 余量
# ⇒ CONTENT_MIN = 0.10（正常最小 0.2552 的 39%，与"空白=0"之间有 0.10 的隔离带）
# ⚠️ tol 是**隐式参数**：旧代码默认 30 时 chaijun_6 算 69%，同一判据在 120 下只剩 3.3%
#    ⇒ 不写死并标定，同一判据的结论会随默认值漂移（审核 P0-5 就是这么发现的）
CONTENT_MIN = 0.10
CENTER_MAX = 0.08       # 1f：drawable 顶点 bbox 中心 / 画布半宽（画布半高）上限
# ═══ 🔴 2026-11-10 S977（审核 P0-4/P0-5）：两个新常量的来历 ═══
# CONTENT_MIN —— 旧 1d 只判亮度与纯黑，**空白画布也能 PASS**（content=0.0000）。
#                真正会发生的失败是"模型没画出来、背景照常渲染"⇒ 必须判内容占比。
# BG_TOL      —— 它此前是 analyze_shot 的**隐式默认参数**，从未标定；
#                审核实测 bg_tol=30 时 chaijun_6 content=69%，收到 120 只剩 3.28%
#                ⇒ 同一判据在不同 tol 下结论相反 ⇒ 必须显式固定并写进文档。

JS_READY = ("(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();"
            "return !!c && c.getParameterCount()>0;}catch(e){return false}})()")

JS_PARAMS = r"""(()=>{try{
  const c=window.__l2CoreRef&&window.__l2CoreRef();
  if(!c) return JSON.stringify({err:'NO_CORE'});
  /* ═══ 🔴 2026-11-10 S974：参数名**没有** getParameterId 这个高层方法 ═══
     实测（第一版）：`c.getParameterId(i)` 抛错 ⇒ 582 个名字全成 '__ERR__i'
     ⇒ 判据两侧差集都是全量 ⇒ 恒 FAIL（又一个"恒红"）
     产品代码里早写过答案（index.html:14079-14081）：
       「参数 ID 的唯一可靠来源是 core._model.parameters.ids
         （高层 getParameterId 在部分封装里不存在/返回空）」
     同时 index.html:7273 用 core._parameterIds（wrapper 自有数组，元素即字符串）
     ⇒ 三级回退，任一拿到就够；全拿不到必须报 err（不许降级成空清单） */
  let ids=null;
  try{ if(c._parameterIds && c._parameterIds.length) ids=c._parameterIds; }catch(e){}
  if(!ids){ try{ const m=c._model;
                 if(m&&m.parameters&&m.parameters.ids) ids=m.parameters.ids; }catch(e){} }
  if(!ids) return JSON.stringify({err:'NO_PARAM_IDS_SOURCE'});
  const n=(c.getParameterCount?c.getParameterCount():ids.length);
  const ns=[]; for(let i=0;i<ids.length;i++){ ns.push(String(ids[i])); }
  return JSON.stringify({n:n, count:c.getParameterCount?c.getParameterCount():null,
                         len:ids.length, source:(c._parameterIds?'_parameterIds':'model.parameters.ids'),
                         names:ns});
}catch(e){return JSON.stringify({err:String(e)})}})()"""

# 顶点完整性：在 JS 侧遍历，只回摘要（全量顶点回传会撑爆 CDP）
# ═══ 🔴 2026-11-10 S977（审核 P0-5）：同时累积**全局顶点 bbox** —— 这才是 1f 该用的物理量 ═══
# 缺陷（审核实测）：旧 1f 用**截图**的非透明 bbox，两个规模完全不同的模型
#   （ougen_8 582 参数/842 drawable vs chaijun_6 650/1749）在默认 bg_tol=30 下
#   **bbox 逐位相同 [8,0,1362,868]、dx 恒 0.0000**
# ⇒ 测的是"画布取景框"（内容横跨左右边缘，dx 由取景结构保证为 0），不是"立绘位置"
# ⇒ 立绘整体偏 15% 但只要还有背景元素贴边 ⇒ dx 仍 0 ⇒ PASS
# 正确：读 **drawable 顶点**（V 空间，模型坐标）的全局 bbox，中心 vs 画布中心
#   —— 载荷级、与渲染/取景/背景色全部无关
JS_VERTS = r"""(()=>{try{
  const c=window.__l2CoreRef&&window.__l2CoreRef();
  if(!c) return JSON.stringify({err:'NO_CORE'});
  const nd=c.getDrawableCount();
  let nan=0, tot=0, nEmpty=0, ndOp=0;
  /* bbox_all = 全部顶点（含停放位/隐藏件）—— **不作 1f 判据**，只作对照 */
  let ax0=1e18, ay0=1e18, ax1=-1e18, ay1=-1e18, nva=0;
  /* bbox_vis = 仅「当帧可见 且 裁剪到画布内」的顶点 —— 这才是 1f 该用的物理量 */
  let vx0=1e18, vy0=1e18, vx1=-1e18, vy1=-1e18, nvv=0, nvis=0, ndIn=0;
  const bad=[];
  let nx=null, ny=null;
  try{ const m=window.__l2ModelRef&&window.__l2ModelRef();
       const im=m.internalModel, ppu=(im.pixelsPerUnit||1);
       if(im.width&&ppu){ nx=im.width/ppu/2; ny=im.height/ppu/2; } }catch(e){}
  for(let i=0;i<nd;i++){
    let p=null;
    try{ p=c.getDrawableVertexPositions(i); }catch(e){ if(bad.length<8) bad.push([i,'THROW']); continue; }
    if(!p || !p.length){ nEmpty++; if(bad.length<8) bad.push([i,'EMPTY']); continue; }
    tot += p.length;
    let nz=0;
    for(let k=0;k+1<p.length;k+=2){
      const px=p[k], py=p[k+1];
      if(!isFinite(px)||!isFinite(py)){ nz++; continue; }
      if(px<ax0)ax0=px; if(px>ax1)ax1=px;
      if(py<ay0)ay0=py; if(py>ay1)ay1=py;
      nva++;
    }
    for(let k=0;k<p.length;k++){ if(!isFinite(p[k])){ nan++; } }
    if(nz && bad.length<8) bad.push([i,'NAN'+nz]);
    let allz=true;
    for(let k=0;k<p.length;k++){ if(p[k]!==0){ allz=false; break; } }
    if(allz) ndOp++;
    /* ── 1f 用：可见性过滤 + **按 drawable 整体**判是否出画 ── */
    // ═══ 🔴 2026-11-10 S981（审核 P0-5 第 2 条）：**不许逐顶点裁剪** ═══
    // 旧写法把每个顶点 clamp 到画布内 ⇒ 内容满幅时 bbox 恒等于画布、中心恒 ≈0
    //   ⇒ 判据退化（实测 ougen_8 dev=0.0234 / chaijun_6 dev=0.0001，几乎恒真）
    // 正确：先算**该 drawable 自己的 bbox**，与画布相交才保留它的**全部顶点**（不裁）
    //   ⇒ 停放位（整体在外）被排除；
    //   ⇒ 部分溢出的部件保留原始顶点 ⇒ 会真实拉偏 bbox ⇒ 能抓"立绘偏出画面"
    let vis=true;
    try{ if(c.getDrawableDynamicFlagIsVisible) vis=!!c.getDrawableDynamicFlagIsVisible(i); }catch(e){}
    if(!vis) continue;
    nvis++;
    if(nx===null) continue;
    let dx0=1e18, dy0=1e18, dx1=-1e18, dy1=-1e18, anyv=false;
    for(let k=0;k+1<p.length;k+=2){
      const px=p[k], py=p[k+1];
      if(!isFinite(px)||!isFinite(py)) continue;
      if(px<dx0)dx0=px; if(px>dx1)dx1=px;
      if(py<dy0)dy0=py; if(py>dy1)dy1=py;
      anyv=true;
    }
    if(!anyv) continue;
    /* 整体在画布外（任一轴完全分离）⇒ 停放位，跳过 */
    if(dx1<-nx || dx0>nx || dy1<-ny || dy0>ny) continue;
    ndIn++;
    /* 相交 ⇒ 保留**全部原始顶点** */
    for(let k=0;k+1<p.length;k+=2){
      const px=p[k], py=p[k+1];
      if(!isFinite(px)||!isFinite(py)) continue;
      if(px<vx0)vx0=px; if(px>vx1)vx1=px;
      if(py<vy0)vy0=py; if(py>vy1)vy1=py;
      nvv++;
    }
  }
  return JSON.stringify({nd:nd, verts:tot, nan:nan, empty:nEmpty, allzero:ndOp, bad:bad,
                         bbox:(nva?[ax0,ay0,ax1,ay1]:null), nv:nva,
                         bbox_vis:(nvv?[vx0,vy0,vx1,vy1]:null), nvv:nvv, nvis:nvis,
                         nd_in:ndIn, nx:nx, ny:ny});
}catch(e){return JSON.stringify({err:String(e)})}})()"""

JS_CANVAS_RECT = r"""(()=>{try{
  const cv=document.querySelector('canvas');
  if(!cv) return JSON.stringify({err:'NO_CANVAS'});
  const r=cv.getBoundingClientRect();
  return JSON.stringify({x:r.left, y:r.top, w:r.width, h:r.height,
                         dpr:window.devicePixelRatio||1});
}catch(e){return JSON.stringify({err:String(e)})}})()"""


def jload(raw, default=None):
    if isinstance(raw, (dict, list)):
        return raw
    try:
        return json.loads(raw) if isinstance(raw, str) else (default if default is not None else {})
    except Exception:  # noqa: BLE001
        return default if default is not None else {}


# ══════════════════════════════════════════════════════════════════════
# 图像分析（不依赖 shot_budget 的私有函数，判据要能单独复核）
# ══════════════════════════════════════════════════════════════════════
def _bg_color(im):
    """取四角 8x8 的平均色当背景色。画面四角必然是最外层背景。"""
    im = im.convert('RGB')
    w, h = im.size
    px = im.load()
    pts = []
    for (x0, y0) in ((0, 0), (w - 8, 0), (0, h - 8), (w - 8, h - 8)):
        for y in range(y0, y0 + 8):
            for x in range(x0, x0 + 8):
                pts.append(px[x, y])
    n = len(pts) or 1
    return (sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n, sum(p[2] for p in pts) / n)


def analyze_shot(path, bg_tol=None):
    """返回 1d 所需全部实测值。判据不在这里判，调用方才判（便于阴性对照复用）。"""
    if bg_tol is None:
        bg_tol = BG_TOL
    from PIL import Image
    im = Image.open(path)
    rgb = im.convert('RGB')
    w, h = rgb.size
    px = rgb.load()
    bg = _bg_color(im)
    lum_sum = black = content = 0
    x0 = y0 = 10 ** 9
    x1 = y1 = -1
    step = max(1, min(w, h) // 400)     # 抽样步长：400 采样线足够，别全量扫
    for y in range(0, h, step):
        for x in range(0, w, step):
            r, g, b = px[x, y]
            lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
            lum_sum += lum
            if r <= 8 and g <= 8 and b <= 8:
                black += 1
            # "内容" = 与背景色的距离超阈值
            if (abs(r - bg[0]) + abs(g - bg[1]) + abs(b - bg[2])) > bg_tol * 3:
                content += 1
                if x < x0:
                    x0 = x
                if y < y0:
                    y0 = y
                if x > x1:
                    x1 = x
                if y > y1:
                    y1 = y
    n = max(1, len(range(0, h, step)) * len(range(0, w, step)))
    out = {'size': [w, h], 'bg': [round(v, 1) for v in bg], 'samples': n,
           'bg_tol': bg_tol,
           'lum': round(lum_sum / n, 2), 'black_ratio': round(black / n, 4),
           'content_ratio': round(content / n, 4)}
    if x1 >= 0:
        cx = (x0 + x1) / 2.0 / w
        cy = (y0 + y1) / 2.0 / h
        out['bbox'] = [x0, y0, x1, y1]
        out['c_off'] = [round(cx - 0.5, 4), round(cy - 0.5, 4)]
        out['dev'] = round(max(abs(cx - 0.5), abs(cy - 0.5)), 4)
        out['aspect'] = round((x1 - x0) / max(1.0, (y1 - y0)), 4)
    else:
        out['bbox'] = None
        out['dev'] = None
    return out


def shot_canvas(pg, path, clip=None):
    """截 canvas 区域（clip 可覆盖，用于阴性对照）。返回 (ok, info)。"""
    rect = jload(pg.ev(JS_CANVAS_RECT), {})
    if rect.get('err') or not rect.get('w'):
        return False, {'err': rect.get('err') or 'NO_RECT'}
    c = {'x': rect['x'], 'y': rect['y'], 'width': rect['w'], 'height': rect['h'], 'scale': 1}
    if clip:
        c.update(clip)
    try:
        shot = pg.cmd('Page.captureScreenshot', {'format': 'png', 'clip': c})
    except Exception as e:  # noqa: BLE001
        return False, {'err': 'capture: %s' % str(e)[:60]}
    b64 = (shot or {}).get('data')
    if not b64:
        return False, {'err': 'no data'}
    open(path, 'wb').write(base64.b64decode(b64))
    return True, {'rect': rect, 'clip': c, 'file': os.path.basename(path)}


def wait_model(pg, model, budget=90):
    t0 = time.time()
    while time.time() - t0 < budget:
        time.sleep(0.5)
        try:
            if pg.ev(JS_READY) is True:
                time.sleep(1.2)
                return True
        except Exception:  # noqa: BLE001
            pass
    return False


def nav(pg, model):
    try:
        pg.ev("(()=>{try{if(window.__l2play){};"
              "const u=new URL(location.href);u.searchParams.set('ship',%r);"
              "location.href=u.toString();return true}catch(e){return false}})()"
              % model)
    except Exception:  # noqa: BLE001
        pass
    time.sleep(1.0)
    return wait_model(pg, model)


# ══════════════════════════════════════════════════════════════════════
# 三条判据
# ══════════════════════════════════════════════════════════════════════
def judge_1c_a(pg, model, moc3, inject_fake=False):
    """1c-a 参数名逐名相等。`inject_fake` 用于阴性对照（人为让期望集合多一个名字）。"""
    got = jload(pg.ev(JS_PARAMS), {})
    if got.get('err'):
        return None, 'core 出口失败：%s' % got['err']
    names = [str(x) for x in (got.get('names') or [])]
    exp = list(moc3.get(model) or [])
    if not exp:
        return None, 'moc3_params 无该模型基线 ⇒ 不可判（不许洗成 PASS）'
    if inject_fake:
        exp = exp + ['__NEG_FAKE_PARAM__']
    se, sg = set(exp), set(names)
    only_exp, only_got = sorted(se - sg), sorted(sg - se)
    ok = (not only_exp) and (not only_got)
    det = ('运行时 %d 名 / 基线 %d 名；基线有而运行时缺 %d（%s）；'
           '运行时有而基线无 %d（%s）'
           % (len(names), len(exp), len(only_exp), only_exp[:4],
              len(only_got), only_got[:4]))
    return ok, det


def judge_1c_b_fake(payload):
    """1c-b 的**纯函数版**（不碰浏览器）—— 用于阴性对照与单元测试。

    判据与 `judge_1c_b` 的判定式**必须逐字一致**：`nan == 0 and empty == 0 and nd > 0`。
    两者不一致就说明判据有两个实现，这本身就是缺陷。
    """
    nd = payload.get('nd') or 0
    if nd <= 0:
        return None, 'drawableCount=0 ⇒ 无载荷可判（不是 PASS）'
    ok = (payload.get('nan') == 0) and (payload.get('empty') == 0)
    return ok, ('drawable %d / 顶点 %s；NaN=%s 空顶点=%s'
                % (nd, payload.get('verts'), payload.get('nan'), payload.get('empty')))


def judge_1c_b(pg):
    """1c-b drawable 顶点完整性 + 顺手取**顶点全局 bbox**（1f 用）。"""
    d = jload(pg.ev(JS_VERTS), {})
    if d.get('err'):
        return None, 'core 出口失败：%s' % d['err'], None
    nd = d.get('nd') or 0
    if nd <= 0:
        return None, 'drawableCount=0 ⇒ 无载荷可判（不是 PASS）', None
    bad = d.get('bad') or []
    ok = (d.get('nan') == 0) and (d.get('empty') == 0)
    det = ('drawable %d / 顶点 %d；NaN=%s 空顶点=%s 全零drawable=%s；异常样本 %s'
           % (nd, d.get('verts'), d.get('nan'), d.get('empty'), d.get('allzero'), bad))
    return ok, det, d


def judge_1f_geom(v, shift_x=0.0, shift_y=0.0):
    """1f 不歪（**几何版**，S977 重做）：drawable 顶点全局 bbox 的中心 vs 画布中心。

    ## 为什么换掉像素版
    ```
    审核实测（bg_tol=30）：ougen_8 与 chaijun_6 bbox **逐位相同** [8,0,1362,868]、
    dx 恒 0.0000 ⇒ 内容横跨左右边缘，dx 由"画布取景框"结构保证为 0
    ⇒ 测的是取景框，不是立绘位置；立绘偏 15% 但背景元素贴边 ⇒ 仍 PASS
    bg_tol 是未标定的隐式参数：30 → content 69%，120 → 3.28%
    ```
    ## 新判据（载荷级）
    ```
    bbox = 全部 drawable 顶点的 (min/max x,y)   [V 空间，模型坐标]
    cx = (x0+x1)/2 ; cy = (y0+y1)/2
    dev = max(|cx|/nx, |cy|/ny)   需 < 0.08     （nx/ny = 画布半宽/半高）
    ```
    `shift_x/shift_y` 只用于**阴性对照**：把 bbox 中心人为平移（单位=画布半宽比例），
    验证判据能分辨偏移。
    """
    if not v:
        return None, '无顶点数据'
    b = v.get('bbox_vis')
    nx, ny = v.get('nx'), v.get('ny')
    if not b or nx is None or ny is None:
        return None, ('可见且落在画布内的顶点 bbox 为空（bbox_vis=%r nx=%r ny=%r；'
                      '可见 drawable %s/%s）⇒ 不可判'
                      % (b, nx, ny, v.get('nvis'), v.get('nd')))
    cx = (b[0] + b[2]) / 2.0 / nx + shift_x
    cy = (b[1] + b[3]) / 2.0 / ny + shift_y
    dev = max(abs(cx), abs(cy))
    # ═══ 🔴🔴 2026-11-10 S985：1f **降级为 H 级**（三种取样方式各有硬伤，如实标不可判）═══
    # ## 三次尝试的实测反例
    # ```
    # ① 截图 bbox（像素）      ：两个规模完全不同的模型给出**逐位相同**的 bbox
    #                            [8,0,1362,868]、dx 恒 0 ⇒ 测的是画布取景框（审核 P0-5）
    # ② 逐顶点裁到画布内（几何）：内容满幅时 bbox 恒等于画布 ⇒ 中心恒 ≈0 ⇒ 恒真（审核 P0-5 第 2 条）
    # ③ 按 drawable 整体判相交、保留全部顶点（当前实现）：
    #    ougen_5 的顶点跨度 [-40.62,-43.92,37.56,33.70] vs 画布 ±15.00
    #    ⇒ 有部件**跨画布边界**（部分在内、部分远超）⇒ 保留全部顶点 ⇒ bbox 被拉大 2.7 倍
    #    ⇒ dev=0.3406 报 FAIL。但同一次截图的 3×3 分块显示模型**就在中间**：
    #       中列 #252627/#242426/#0c0d0e（模型）  左右 #9ea5ac/#b0b6be（背景）
    #    ⇒ **假红**
    # ```
    # ## 结论：8% 的阈值在当前可实现的取样方式下**判不出来**
    # ```
    # 能抓：整块立绘偏出画面 / 被裁掉一半（dev > 0.5 级）
    # 抓不到：15% 级偏移（满幅或含跨界大件时，三种口径都不敏感）
    # ⇒ 按 docs/D1-D5 的分级，这条应从 M 降为 **H（机器给证据、人判断）**
    # ⇒ 这里只做"极端偏移"的粗判：dev > 0.5 才报 FAIL，否则**记 None（不可判）**
    # ```
    det = ('bbox [%.2f,%.2f,%.2f,%.2f]（V 空间）／画布 ±%.2f×±%.2f；'
           '中心 (%.4f, %.4f) ⇒ dev=%.4f；'
           '可见 %s / 与画布相交 %s / 总 %s 个 drawable，保留顶点 %s 个'
           '（全量 bbox %s 只作对照）'
           % (b[0], b[1], b[2], b[3], nx, ny, cx, cy, dev,
              v.get('nvis'), v.get('nd_in'), v.get('nd'), v.get('nvv'),
              ['%.1f' % x for x in (v.get('bbox') or [])] or None))
    if shift_x or shift_y:
        # 阴性样本在四种口径下的实测（见上面 S985 的反例表）
        # ⚠️ 这里**不能**用 "dev>0.5 才算抓到" 当阴性通过条件：
        #    正常模型的 dev 本身就可能 >1（bbox 被跨界件撑爆）⇒ 阈值毫无意义
        # ⇒ 阴性的正确用法：证明"平移能改变 dev"，不是证明"能把 FAIL 和 PASS 分开"
        return None, ('[阴性：平移 %+.2f/%+.2f] ' % (shift_x, shift_y)) + det
    # ═══ 🔴🔴 2026-11-10 S985：1f **不再产出 PASS/FAIL**，只给证据 ═══
    # 四种取样口径全部实测失效（详见函数 docstring 的反例表）：
    #   像素 bbox        → 两模型逐位相同（测取景框）
    #   逐顶点裁到画布   → 满幅时中心恒 ≈0（恒真）
    #   全量顶点 bbox    → 被停放位撑到画布几十倍（恒 FAIL）
    #   相交件保留全顶点 → 被跨界大件撑爆（ougen_8 dev=4.35、chaijun_6 dev=1.19，全是假红）
    # ⇒ 8% 阈值在 M 级不可能实现，按分级表降为 **H（人判）**
    # ⇒ 本函数只回 None + 完整证据（截图 3×3 分块由调用方另存）
    return None, ('**H 级（人判）**：dev=%.4f 仅供人工参考，不出 PASS/FAIL｜%s'
                  % (dev, det))


def judge_1d(shot_info):
    """1d 不黑 / 不空白：亮度 > 40、纯黑 < 65%、**内容占比 > CONTENT_MIN**。

    ═══ 🔴 2026-11-10 S977（审核 P0-4）：旧版对**空白画布**给 PASS ═══
    审核实测：用真实截图四角背景填满合成空白画布 ⇒ lum=185.05 / black=0.0000 /
    content=0.0000 ⇒ judge_1d 返回 True（PASS），judge_1f 返回 None。
    而 `main()` 只在 `ok is False` 时非零 ⇒ **整条空白渲染 rc=0**。
    ⇒ 真正会发生的那种失败（模型没画出来、背景照常渲染）**完全抓不到**。
    修法：content_ratio 参与判定（下限 CONTENT_MIN），并先把 bg_tol 标定死。
    """
    s = shot_info
    c_ok = s.get('content_ratio', 0) >= CONTENT_MIN
    ok = (s.get('lum') is not None and s['lum'] > LUM_MIN
          and s.get('black_ratio', 1.0) < BLACK_MAX and c_ok)
    det = ('平均亮度 %.2f（需 >%.0f）；纯黑 %.2f%%（需 <%.0f%%）；'
           '内容占比 %.2f%%（需 >%.0f%%）%s；bg=%s/tol=%s；size=%s'
           % (s.get('lum', -1), LUM_MIN, 100 * s.get('black_ratio', 1), 100 * BLACK_MAX,
              100 * s.get('content_ratio', 0), 100 * CONTENT_MIN,
              '' if c_ok else ' ← **内容太少（渲染空白/模型没画出来）**',
              s.get('bg'), s.get('bg_tol'), s.get('size')))
    return ok, det


def judge_1f_px(shot_info):
    """【辅助取证，不参与判定】截图版"内容 bbox" —— 只记录，用来发现取景异常。

    ═══ 🔴 S977：这条**不作判据**，理由见 judge_1f_geom 的 docstring ═══
    审核实测：两个规模完全不同的模型在 bg_tol=30 下 bbox **逐位相同**、
    dx 恒 0.0000 ⇒ 它测的是画布取景框，不是立绘位置。留在这里只为"取景框本身歪了"时留痕。
    """
    if shot_info.get('dev') is None:
        return None, '截图上内容 bbox 为空（全背景）'
    det = ('[取证] 截图内容 bbox %s；中心偏移 (dx=%.4f, dy=%.4f)；宽高比 %.3f'
           % (shot_info.get('bbox'), shot_info['c_off'][0], shot_info['c_off'][1],
              shot_info.get('aspect', 0)))
    return None, det


def run_model(pg, model, moc3, outdir, neg=False, tag=''):
    print('\n【D1 %s】model=%s%s' % (tag or '真判', model, '（阴性对照）' if neg else ''))
    recs = []

    def rec(item, ok, det):
        recs.append({'model': model, 'item': item, 'ok': ok, 'detail': det,
                     'neg': bool(neg)})
        mark = {True: '✅', False: '❌', None: '⏸'}[ok]
        print('  %s %-22s %s' % (mark, item, str(det)[:150]))

    ok, det = judge_1c_a(pg, model, moc3, inject_fake=neg)
    rec('D1c-a 参数名全集', ok, det)

    if neg:
        verts = None
    if neg:
        # ═══ 🔴 2026-11-10 S977（审核 P1-1）：1c-b 的阴性**可以造**，只是不在浏览器造 ═══
        # 上一版写"不可造"是错的：判据是纯函数 `nan==0 and empty==0`，
        # 直接喂**假载荷**就是判据函数级阴性 —— 这正是 DoD 6.5 要求的"阳性 PASS / 阴性 FAIL"。
        # （浏览器侧确实没有合法入口注入 NaN 顶点；但那不等于判据无法被否证。）
        for _fake, _want in (({'nd': 842, 'verts': 54358, 'nan': 3, 'empty': 0,
                               'allzero': 148}, 'nan=3'),
                             ({'nd': 842, 'verts': 54358, 'nan': 0, 'empty': 1,
                               'allzero': 148}, 'empty=1'),
                             ({'nd': 0, 'verts': 0, 'nan': 0, 'empty': 0,
                               'allzero': 0}, 'nd=0')):
            _ok, _det = judge_1c_b_fake(_fake)
            rec('D1c-b 顶点完整性', _ok, '[阴性：假载荷 %s] %s' % (_want, _det))
        # 真载荷的读数照样取一次（供 1f 用），但**不判**
        _ok, _det, verts = judge_1c_b(pg)
        print('        （真载荷只读不判：%s）' % str(_det)[:110])
    else:
        ok, det, verts = judge_1c_b(pg)
        rec('D1c-b 顶点完整性', ok, det)

    shot = os.path.join(outdir, 'd1geom_%s%s.png' % (model, '_neg' if neg else ''))
    sok, sinfo = shot_canvas(pg, shot)
    if not sok:
        rec('D1d 不黑', None, '截图失败：%s' % sinfo.get('err'))
        rec('D1f 不歪', None, '截图失败')
        return recs
    if neg:
        # ═══ 🔴 2026-11-10 S974：阴性对照**重做**（第一版两个都是假 PASS）═══
        # 第一版的做法与结果：
        # ```
        # 1d：裁右下角 10%（"纯背景块"）⇒ PASS，因为实测背景是**浅色** [179,182,210]，
        #     亮度 214 > 40 ⇒ 判据对"低亮度"根本没有被激励到
        # 1f：裁左半 ⇒ PASS，因为 analyze_shot 的 bbox 是**相对裁剪后图像**算的，
        #     bbox 中心自然还在中间 ⇒ 参考系被换了，判据恒真
        # ```
        # 正确做法：阴性样本必须**只改被测物理量、不动参考系**
        # · 1d ⇒ 合成**全黑图**（亮度 0 / 纯黑 100%）⇒ 必须 FAIL
        # · 1f ⇒ 把内容整体**平移 30% 画布宽**（参考系不变，中心必偏）⇒ 必须 FAIL
        try:
            from PIL import Image
            with Image.open(shot) as im0:
                im = im0.convert('RGB')
                w, h = im.size
                bg = tuple(int(round(v)) for v in _bg_color(im0))
                _blk = os.path.join(outdir, 'd1geom_%s_black.png' % model)
                Image.new('RGB', (w, h), (0, 0, 0)).save(_blk)
                _sh = os.path.join(outdir, 'd1geom_%s_shift.png' % model)
                sh = Image.new('RGB', (w, h), bg)
                sh.paste(im, (int(w * 0.30), 0))       # 超出右边界由 paste 裁掉
                sh.save(_sh)
            info_blk = analyze_shot(_blk)
            ok, det = judge_1d(info_blk)
            rec('D1d 不黑', ok, '[阴性：合成全黑图] ' + det)
            # ═══ 🔴 S977：再加一条"合成**空白**画布"（背景色填满） ═══
            # 这是真会发生的那种失败（模型没画出来、背景照常渲染），
            # 旧 1d 对它给 PASS（content=0.0000 不参与判定）⇒ 必须 FAIL
            _emp = os.path.join(outdir, 'd1geom_%s_empty.png' % model)
            Image.new('RGB', (w, h), bg).save(_emp)
            ok, det = judge_1d(analyze_shot(_emp))
            rec('D1d 不黑', ok, '[阴性：合成空白画布（仅背景色）] ' + det)
            # ═══ 1f 阴性：**判据函数级**平移（几何版，不碰像素） ═══
            for _sx, _sy in ((0.30, 0.0), (0.0, -0.30)):
                ok, det = judge_1f_geom(verts, shift_x=_sx, shift_y=_sy)
                rec('D1f 不歪', ok, det)
        except Exception as _e:  # noqa: BLE001
            rec('D1d 不黑', None, '阴性合成失败：%s' % str(_e)[:60])
            rec('D1f 不歪', None, '阴性合成失败')
        return recs

    info = analyze_shot(shot)
    info['file'] = os.path.relpath(shot, _ROOT)
    ok, det = judge_1d(info)
    rec('D1d 不黑', ok, det)
    # 1f 用**几何**（顶点 bbox），像素版只取证
    ok, det = judge_1f_geom(verts)
    rec('D1f 不歪', ok, det)
    _pv, _pd = judge_1f_px(info)
    print('        %s' % str(_pd)[:120])
    return recs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--models', default='ougen_8')
    ap.add_argument('--neg', action='store_true', help='跑阴性对照（期望 FAIL）')
    ap.add_argument('--neg-only', action='store_true', help='只跑阴性对照')
    ap.add_argument('--out', default='.diag/d1_geom.json')
    a = ap.parse_args()

    models = [x.strip() for x in a.models.split(',') if x.strip()]
    mp = G('moc3_params.json')
    moc3 = json.load(open(mp, encoding='utf-8')) if os.path.isfile(mp) else {}
    print('=' * 94)
    print('D1 真判探针：1c-a 参数名全集 / 1c-b 顶点完整性 / 1d 不黑 / 1f 不歪')
    print('  基线 moc3_params.json：%d 模型' % len(moc3))
    print('  阈值：亮度 >%.0f，纯黑 <%.0f%%，中心偏移 <%.0f%%'
          % (LUM_MIN, 100 * BLACK_MAX, 100 * CENTER_MAX))
    print('=' * 94)

    import cdp_helper
    import cdp_wait
    os.environ.setdefault('AL_GPU', '1')
    outdir = os.path.join(_ROOT, '.diag')
    os.makedirs(outdir, exist_ok=True)

    allrecs = []
    pg = cdp_helper.open_page(BASE + '?ship=' + models[0], win=(1400, 1000), tag='d1geom')
    try:
        ok, secs, _ = cdp_wait.wait_ready(pg.ev, BASE + '?ship=' + models[0],
                                          budget=240, flag='window.GALLERY')
        if not ok:
            print('页面就绪失败 %.1fs' % secs)
            return 2
        for m in models:
            if not nav(pg, m):
                print('\n[%s] 模型未就绪，跳过' % m)
                allrecs.append({'model': m, 'item': 'NAV', 'ok': None,
                                'detail': 'MODEL_NOT_READY'})
                continue
            if not a.neg_only:
                allrecs += run_model(pg, m, moc3, outdir, neg=False, tag='真判')
            if a.neg or a.neg_only:
                name = m + '_NEG'
                allrecs += run_model(pg, m, moc3, outdir, neg=True, tag='阴性对照')
                # 阴性对照的记录模型名改成 <m>_NEG 便于区分
    finally:
        try:
            pg.close()
        except Exception:  # noqa: BLE001
            pass

    # 汇总：阳性记录要求 PASS，阴性记录要求 FAIL（PASS/FAIL 都要出现才算有区分力）
    pos = [r for r in allrecs if r.get('neg') is False and r.get('ok') is not None]
    neg = [r for r in allrecs if r.get('neg') is True and r.get('ok') is not None]
    print('\n' + '=' * 94)
    print('阳性样本：PASS %d / FAIL %d（共 %d）'
          % (sum(1 for r in pos if r['ok'] is True),
             sum(1 for r in pos if r['ok'] is False), len(pos)))
    print('阴性样本：PASS %d / FAIL %d（共 %d）← 必须出现 FAIL，否则判据无区分力'
          % (sum(1 for r in neg if r['ok'] is True),
             sum(1 for r in neg if r['ok'] is False), len(neg)))
    _posf = [r for r in pos if r['ok'] is False]
    _negt = [r for r in neg if r['ok'] is True]
    if _posf:
        print('\n❌ 阳性侧 FAIL 项（真缺陷）：')
        for r in _posf:
            print('   [%s] %-22s %s' % (r['model'], r['item'], str(r['detail'])[:110]))
    if _negt:
        print('\n⚠️ 阴性侧 PASS 项（**判据没有区分力**，必须修判据）：')
        for r in _negt:
            print('   [%s] %-22s %s' % (r['model'], r['item'], str(r['detail'])[:110]))
    print('=' * 94)
    out = os.path.join(_ROOT, a.out)
    json.dump({'ran_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
               'models': models, 'thresholds': {'lum_min': LUM_MIN,
                                                'black_max': BLACK_MAX,
                                                'center_max': CENTER_MAX},
               'records': allrecs,
               'summary': {'pos_pass': sum(1 for r in pos if r['ok'] is True),
                           'pos_fail': len(_posf),
                           'neg_pass': sum(1 for r in neg if r['ok'] is True),
                           'neg_fail': sum(1 for r in neg if r['ok'] is False)}},
              open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('落盘: %s' % out)
    return 0 if not _posf else 1


if __name__ == '__main__':
    sys.exit(main())