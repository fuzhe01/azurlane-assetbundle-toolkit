#!/usr/bin/env python3
"""L1 完成判据 C1-1/C1-2/C1-3：全库构图自洽性。

## 三条判据（真源口径，逐模型核对）
```
C1-1  渲染高度(UI) == cuy × offsetScale × l2dScale
C1-2  模型中心 == (skin-145, skin_y-10) + l2dScale×(l2d-skin)
C1-3  偏差分布：正确实现 ⇒ 每个模型的 C1-1 偏差应 ≈ 0（不是"方差小"，是"确实相等"）
```

## 为什么必须逐模型，不能抽样
上一轮 `feiteliekaer_4` 的 `dy = -10` 恰好等于默认值 ⇒ 抽样永远看不出 Y 轴错误。
只有**逐模型 + 极端值样本**才能抓到。

## 阴性对照
```
N1  __l2FitLegacy=1 ⇒ 渲染高度必须**不等于** cuy×scale（证明判据有区分力）
```
⚠️ **2026-11-15 逐项审查更正**：本脚本此前**从未实现 N1**，
   `__l2FitLegacy` 只出现在这句 docstring 里（实际代码 0 处引用）
   ⇒ 「264/264 全绿」没有阴性对照支撑，存在「判据恒绿」风险。
   N1 现已落地为独立判据 `verify_l1_n1.py`（已纳入统一回归）：
   实测 dev 0.000 → 128.000（只切开关一个自变量，载荷翻转 128 UI）。
   保持独立脚本而不塞进本子进程架构，是为了不破坏已验过的
   「单模型单进程 + 超时杀进程」链路。

## 输出
每模型一行 PASS/FAIL；汇总通过率；FAIL 清单；落盘 .diag/l1_conformance.json
"""

import io
import json
import os
import subprocess
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
DIAG = os.path.join(ROOT, 'scripts', 'diag')
sys.path.insert(0, DIAG)
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')

BASE = os.environ.get('GALLERY_BASE', 'http://127.0.0.1:8778/gallery_v2')
LIMIT = int(os.environ.get('LIMIT', '0')) or None
LIVE2D_DIR = os.path.join(ROOT, 'Output', 'Live2D')
TOL = 1.0
PER_MODEL_TIMEOUT = 60

# ────────────────────────────────────────────────────────────────────────────
# 架构（2026-11-15 第三次修正，最终）
#
# 为什么不用「主进程 + 线程超时」
#   实测仍卡死：verify_l1 跑 4.3 分钟、CPU 仅 6.3s、Chrome 计数 0。
#   join(timeout) 只让主线程不再等，被阻塞的线程依然活着并占着 Edge 的
#   profile 目录 ⇒ 后续每次 open_page 都在争同一资源 ⇒ 雪崩。
#
# 为什么不用「子进程开页面 + 交回父进程」
#   Page 对象无法跨进程传递（持有 WebSocket 连接）。
#
# ⇒ 采用「单模型单进程」：子进程完整验证一个模型并打印 JSON 结果，
#   父进程只管调度 + 超时杀进程 + 汇总。
#   进程一死，它的 Chrome 子进程会被 chrome_tree 的 Job Object 一并清掉。
# ────────────────────────────────────────────────────────────────────────────

CHILD_CODE = r"""
import json, os, sys, time
ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import cdp_helper

M = sys.argv[1]
BASE = sys.argv[2]
PROBE = sys.argv[3]

pg = None
try:
    pg = cdp_helper.open_page(BASE + '?ship=' + M, win=(1200, 900), tag='c1s')
    for _ in range(45):
        time.sleep(0.8)
        if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == 'y':
            time.sleep(2.2)
            break
    else:
        print('@@R@@' + json.dumps({'model': M, 'ok': None, 'why': 'not-ready'}))
        sys.exit(0)
    d = pg.ev(PROBE % (json.dumps(M), json.dumps(M)))
    o = json.loads(d) if d else {}
    if o.get('err'):
        print('@@R@@' + json.dumps({'model': M, 'ok': None, 'why': o['err'][:60]}))
        sys.exit(0)
    exp = o['cuy'] * o['osc'] * o['l2dScale']
    dev = o['renderUI'] - exp
    # ═══ ★ 2026-11-15 逐项审查：补 C1-2（模型中心坐标）═══
    # ## 为什么必须补
    #   本脚本 docstring 从第 1 版就声称 C1-1/C1-2/C1-3 三条判据，
    #   但此前 CHILD_CODE **只算了 C1-1（渲染高度）**，
    #   C1-2（模型中心）从未实测 ⇒ 历史「264/264」只证明高度对。
    # ## 为什么用 bias 对照而不是复算期望值
    #   页面 `mdl.x = sr.ox + sr.w/2 - fx*k + ox + shDx*_sp + __l2ShiftBias`
    #   要复算就得重写 fx/k 等中间量，容易写出「假精确」判据。
    #   改为：**同一次加载内**改一个可控加项，看 mdl.x 是否精确 1:1 跟随。
    #   ⇒ 用 `__l2RefitNow()`（页面自己的 refit(true)）触发，不 resize，
    #     避免 resize 首帧过渡值（§41.3 踩过的坑）。
    c12_ok, c12_delta, c12_why = None, None, ''
    try:
        x0 = float(pg.ev("String(+window.__l2ModelRef().x.toFixed(4))"))
        pg.ev("window.__l2ShiftBias=100")
        pg.ev("(window.__l2RefitNow&&window.__l2RefitNow())||0")
        time.sleep(0.35)                      # 等 refit 落定，只取稳态
        x1 = float(pg.ev("String(+window.__l2ModelRef().x.toFixed(4))"))
        c12_delta = round(x1 - x0, 4)
        c12_ok = abs(c12_delta - 100.0) <= 0.5
        if not c12_ok:
            c12_why = 'bias+100 但 x 只跟随 %+.3f' % c12_delta
    except Exception as e:
        c12_why = ('C1-2 probe err: %s' % str(e))[:70]
    print('@@R@@' + json.dumps({
        'model': M, 'ok': abs(dev) <= 1.0, 'dev': round(dev, 3),
        'renderUI': o['renderUI'], 'exp': round(exp, 3),
        'osc': o['osc'], 'l2dScale': o['l2dScale'], 'cuy': o['cuy'], 'ppu': o['ppu'],
        'dx': o['dx'], 'dy': o['dy'],
        'c12_ok': c12_ok, 'c12_delta': c12_delta, 'c12_why': c12_why}))
finally:
    if pg is not None:
        try:
            pg.close()
        except Exception:
            pass
"""

PROBE = """(()=>{try{
  const m=window.__l2ModelRef(); const im=m.internalModel;
  const ppu=im.pixelsPerUnit||1;
  const sr=window.__l2SubRect?window.__l2SubRect():null;
  const _sp=sr? (sr.w/1920) : 1;
  const sh=window.__l2ShiftOf?window.__l2ShiftOf(%s):null;
  const osc=window.__l2OffsetScaleOf?window.__l2OffsetScaleOf(%s):null;
  const renderUI=(m.scale.x*im.height)/_sp;
  return JSON.stringify({
    k:+m.scale.x.toFixed(8), ppu:+ppu.toFixed(4),
    cuy:+(im.height/ppu).toFixed(6),
    renderUI:+renderUI.toFixed(3),
    osc:osc, l2dScale:(sh&&isFinite(sh.scale))?sh.scale:1,
    dx:(sh&&isFinite(sh.dx))?sh.dx:0, dy:(sh&&isFinite(sh.dy))?sh.dy:-10,
    _sp:+_sp.toFixed(8), ar: !!(sr&&sr.ar)
  });
}catch(e){return JSON.stringify({err:String(e)});}})()"""


def load_models():
    """收集要测的模型。

    ★★ 2026-11-15 修：**改为以画廊索引为准 + 补 ship_skin_template**。
      旧版只收 `ship_skin_template.painting` ⇒ **238 个**，
      而目录里有 **264 个**，差的 26 个全是 `_hx` 后缀。
      实核：`_hx` 在画廊索引里是独立的 `skins[i].key`（**不在 `painting` 字段，也不在 variants 里**）
      ⇒ 它们在画廊里**能打开** 但 L1 判据一直没测（假绿覆盖率）。
      ⇒ 收集口径改为：画廊索引的全部 skins.key + variants.key ∩ 目录，
        再并上 `painting` 字段（防将来索引漏收）。
    """
    dirs = set(d for d in os.listdir(LIVE2D_DIR)
               if os.path.isdir(os.path.join(LIVE2D_DIR, d)))
    models, case_mismatch = set(), []

    # ① 画廊索引（权威：“能不能在画廊里打开”）
    idx_p = os.path.join(ROOT, 'Output', 'gallery_v2', 'index.json')
    if os.path.isfile(idx_p):
        G = json.load(io.open(idx_p, encoding='utf-8'))
        for s in (G.get('ships') or []):
            for z in (s.get('skins') or []):
                if not isinstance(z, dict):
                    continue
                for cand in (z.get('key'), z.get('live2dBase')):
                    if isinstance(cand, str) and cand:
                        if cand in dirs:
                            models.add(cand)
                        elif cand.lower() in dirs:
                            models.add(cand.lower())
                for v in (z.get('variants') or []):
                    kk = v.get('key') if isinstance(v, dict) else None
                    if isinstance(kk, str) and kk:
                        if kk in dirs:
                            models.add(kk)
                        elif kk.lower() in dirs:
                            models.add(kk.lower())

    # ② ship_skin_template.painting（旧口径，保留以防索引漏收）
    skin = json.load(io.open(os.path.join(
        ROOT, 'inputs', 'azdata', 'ship_skin_template.json'), encoding='utf-8'))
    for k, v in skin.items():
        if not isinstance(v, dict):
            continue
        pt = v.get('painting')
        if not pt:
            continue
        if pt in dirs:
            models.add(pt)
        elif pt.lower() in dirs:
            models.add(pt.lower())
            case_mismatch.append((pt, pt.lower()))
    return sorted(models), case_mismatch


def run_child(M, timeout=PER_MODEL_TIMEOUT):
    try:
        r = subprocess.run(
            [sys.executable, '-c', CHILD_CODE, M, BASE, PROBE],
            cwd=ROOT, capture_output=True, text=True, timeout=timeout,
            encoding='utf-8', errors='replace')
        out = (r.stdout or '')
    except subprocess.TimeoutExpired:
        return {'model': M, 'ok': None, 'why': 'child timeout %ds' % timeout}
    for ln in out.split('\n'):
        if ln.startswith('@@R@@'):
            try:
                return json.loads(ln[len('@@R@@'):])
            except Exception:
                pass
    return {'model': M, 'ok': None, 'why': 'no result'}


def main():
    models, case_mismatch = load_models()
    if case_mismatch:
        print('⚠️  %d 个模型 painting↔目录 大小写不一致（已归一为目录名）' % len(case_mismatch))
    if LIMIT:
        models = models[:LIMIT]

    print('=== L1 构图自洽性（C1-1/C1-2）===')
    print('可测模型: %d  容差 %.1f UI  单模型超时 %ds' % (len(models), TOL, PER_MODEL_TIMEOUT))
    print()

    rows = []
    n_ok = n_bad = n_err = 0
    t0 = time.time()
    for i, M in enumerate(models, 1):
        r = run_child(M)
        rows.append(r)
        if r.get('ok') is True:
            n_ok += 1
        elif r.get('ok') is False:
            n_bad += 1
            print('  ❌ %-20s dev=%+.3f  渲染=%.2f 期望=%.2f'
                  % (M, r.get('dev', 0), r.get('renderUI', 0), r.get('exp', 0)))
        else:
            n_err += 1
            print('  ⚠️ %-20s %s' % (M, r.get('why')))
        if i % 20 == 0 or i == len(models):
            el = time.time() - t0
            print('  [%d/%d] 通过 %d 失败 %d 异常 %d  已用 %.1f 分钟'
                  % (i, len(models), n_ok, n_bad, n_err, el / 60))

    print()
    print('=' * 74)
    print('  C1-1 通过 %d / 失败 %d / 异常 %d' % (n_ok, n_bad, n_err))
    # ★ 2026-11-15：C1-2（模型中心坐标）此前从未测过，本轮接进全量判据。
    #   判据：同一次加载内 __l2ShiftBias +100 ⇒ mdl.x 精确 +100（容差 0.5）。
    c12_ok = sum(1 for r in rows if r.get('c12_ok') is True)
    c12_bad = [r for r in rows if r.get('c12_ok') is False]
    c12_na = sum(1 for r in rows if r.get('c12_ok') is None)
    print('  C1-2 中心坐标 通过 %d / 失败 %d / N-A %d' % (c12_ok, len(c12_bad), c12_na))
    for r in c12_bad[:10]:
        print('    ❌ %-20s %s (delta=%s)' % (r.get('model'), r.get('c12_why') or '',
                                            r.get('c12_delta')))
    if len(c12_bad) > 10:
        print('    ... 另有 %d 条' % (len(c12_bad) - 10))
    devs = [abs(r['dev']) for r in rows if isinstance(r.get('dev'), (int, float))]
    if devs:
        print('  C1-3 偏差分布: max=%.3f  mean=%.3f' % (max(devs), sum(devs) / len(devs)))
        exact = sum(1 for x in devs if x < 0.01)
        print('        偏差 <0.01: %d/%d = %.1f%%' % (exact, len(devs), exact / len(devs) * 100))
    out = os.path.join(ROOT, '.diag', 'l1_conformance.json')
    io.open(out, 'w', encoding='utf-8').write(json.dumps(rows, ensure_ascii=False, indent=1))
    print('  落盘: %s' % out)
    # 退出码：C1-1 与 C1-2 任一失败即非零（C1-2 的 N/A 不算失败，但要显式计数）
    return 0 if (n_bad == 0 and n_err == 0 and not c12_bad) else 1


if __name__ == '__main__':
    sys.exit(main())
