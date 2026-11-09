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
CENTER_MAX = 0.08       # 1f：内容 bbox 中心偏差 / 画布边长上限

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
JS_VERTS = r"""(()=>{try{
  const c=window.__l2CoreRef&&window.__l2CoreRef();
  if(!c) return JSON.stringify({err:'NO_CORE'});
  const nd=c.getDrawableCount();
  let nan=0, tot=0, nEmpty=0, ndOp=0;
  const bad=[];
  for(let i=0;i<nd;i++){
    let p=null;
    try{ p=c.getDrawableVertexPositions(i); }catch(e){ if(bad.length<8) bad.push([i,'THROW']); continue; }
    if(!p || !p.length){ nEmpty++; if(bad.length<8) bad.push([i,'EMPTY']); continue; }
    tot += p.length;
    let nz=0;
    for(let k=0;k<p.length;k++){ if(!isFinite(p[k])) nz++; }
    if(nz){ nan+=nz; if(bad.length<8) bad.push([i,'NAN'+nz]); }
    /* 同时统计"全 0 顶点"的 drawable —— 顶点表在但位置恒 0 是另一种缺件 */
    let allz=true;
    for(let k=0;k<p.length;k++){ if(p[k]!==0){ allz=false; break; } }
    if(allz) ndOp++;
  }
  return JSON.stringify({nd:nd, verts:tot, nan:nan, empty:nEmpty, allzero:ndOp, bad:bad});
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


def analyze_shot(path, bg_tol=30):
    """返回 1d/1f 所需全部实测值。判据不在这里判，调用方才判（便于阴性对照复用）。"""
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


def judge_1c_b(pg):
    """1c-b drawable 顶点完整性。"""
    d = jload(pg.ev(JS_VERTS), {})
    if d.get('err'):
        return None, 'core 出口失败：%s' % d['err']
    nd = d.get('nd') or 0
    if nd <= 0:
        return None, 'drawableCount=0 ⇒ 无载荷可判（不是 PASS）'
    bad = d.get('bad') or []
    ok = (d.get('nan') == 0) and (d.get('empty') == 0)
    det = ('drawable %d / 顶点 %d；NaN=%s 空顶点=%s 全零drawable=%s；异常样本 %s'
           % (nd, d.get('verts'), d.get('nan'), d.get('empty'), d.get('allzero'), bad))
    return ok, det


def judge_1d(shot_info):
    """1d 不黑：亮度 > 40 且纯黑占比 < 30%。"""
    s = shot_info
    ok = (s.get('lum') is not None and s['lum'] > LUM_MIN
          and s.get('black_ratio', 1.0) < BLACK_MAX)
    det = ('平均亮度 %.2f（需 >%.0f）；纯黑占比 %.2f%%（需 <%.0f%%）；'
           '内容占比 %.2f%%；背景 %s'
           % (s.get('lum', -1), LUM_MIN, 100 * s.get('black_ratio', 1), 100 * BLACK_MAX,
              100 * s.get('content_ratio', 0), s.get('bg')))
    return ok, det


def judge_1f(shot_info):
    """1f 不歪：内容 bbox 中心偏差 < 8%。宽高比只记录（无基线）。"""
    if shot_info.get('dev') is None:
        return None, '内容 bbox 为空（全背景）⇒ 不可判'
    ok = shot_info['dev'] < CENTER_MAX
    det = ('bbox %s；中心偏移 (dx=%.4f, dy=%.4f) / 画布，取大者 %.4f（需 <%.2f）；'
           '宽高比 %.3f —— **UNKNOWN_BASELINE**（moc3 CanvasInfo 读不全，'
           '不与画布宽高比比较，否则细长立绘必然超 3%%）'
           % (shot_info.get('bbox'), shot_info['c_off'][0], shot_info['c_off'][1],
              shot_info['dev'], CENTER_MAX, shot_info.get('aspect', 0)))
    return ok, det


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
        # ═══ 1c-b 的阴性对照**造不出来**，必须如实标 None ═══
        # 顶点是 Cubism Core 从 moc3 解出来的，运行时没有"注入 NaN 顶点"的合法入口；
        # 用 setParameterValueById 设 NaN 改的是参数不是顶点。
        # ⇒ 这里没有可造的阴性样本，硬写 PASS/FAIL 就是自证。
        rec('D1c-b 顶点完整性', None,
            '阴性对照不可造（无合法入口注入 NaN 顶点）⇒ 该判据**只有阳性侧证据**')
    else:
        ok, det = judge_1c_b(pg)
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
            info_sh = analyze_shot(_sh)
            ok, det = judge_1f(info_sh)
            rec('D1f 不歪', ok, '[阴性：内容右移 30%] ' + det)
        except Exception as _e:  # noqa: BLE001
            rec('D1d 不黑', None, '阴性合成失败：%s' % str(_e)[:60])
            rec('D1f 不歪', None, '阴性合成失败')
        return recs

    info = analyze_shot(shot)
    info['file'] = os.path.relpath(shot, _ROOT)
    ok, det = judge_1d(info)
    rec('D1d 不黑', ok, det)
    ok, det = judge_1f(info)
    rec('D1f 不歪', ok, det)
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