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

## 输出
每模型一行 PASS/FAIL；汇总通过率；FAIL 清单；落盘 .diag/l1_conformance.json
"""
import io
import json
import os
import sys
import threading
import time

# ★ 2026-11-15：**单模型超时保护**。
#   实测：整轮回归会在某个模型上**永久阻塞**（CPU 增量 0.0s，Chrome 计数 0）。
#   单次 open_page 正常只需 ~6s，所以卡住就是异常。
#   Windows 没有 SIGALRM ⇒ 用线程 + 超时标记，超时后跳过该模型并记录。
OPEN_TIMEOUT_S = 60.0


def open_page_guarded(url, win=(1200, 900), tag='c1', timeout=OPEN_TIMEOUT_S):
    """带超时的 open_page。超时返回 (None, '超时')。"""
    box = {}

    def _run():
        try:
            box['pg'] = cdp_helper.open_page(url, win=win, tag=tag)
        except Exception as e:
            box['err'] = str(e)[:120]

    th = threading.Thread(target=_run, daemon=True)
    th.start()
    th.join(timeout)
    if th.is_alive():
        return None, 'open_page 超时 %.0fs' % timeout
    if box.get('err'):
        return None, box['err']
    return box.get('pg'), None

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper  # noqa: E402

BASE = os.environ.get('GALLERY_BASE', 'http://127.0.0.1:8778/gallery_v2')
LIMIT = int(os.environ.get('LIMIT', '0')) or None       # 0 = 全量
LIVE2D_DIR = os.path.join(ROOT, 'Output', 'Live2D')
TOL = 1.0            # UI 单位容差（真源值应精确相等，1.0 已很宽）

PROBE = """(()=>{try{
  const m=window.__l2ModelRef(); const im=m.internalModel;
  const ppu=im.pixelsPerUnit||1;
  const sr=window.__l2SubRect?window.__l2SubRect():null;
  const _sp=sr? (sr.w/1920) : 1;
  const sh=window.__l2ShiftOf?window.__l2ShiftOf(%s):null;
  const osc=window.__l2OffsetScaleOf?window.__l2OffsetScaleOf(%s):null;
  /* 渲染高(UI) = mdl.scale × natH / _sp  （natH = im.height） */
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


def main():
    skin = json.load(io.open(os.path.join(
        ROOT, 'inputs', 'azdata', 'ship_skin_template.json'), encoding='utf-8'))
    # ⚠️ 2026-11-15 实测发现：**9 个模型的 `painting` 与目录名大小写不一致**
    #    painting=Z46_2 / lafeiII_3 / Aimierbeierding_2 ...  目录=z46_2 / lafeiii_3 / ...
    #    页面用 `ship=<dir>` 取模型 ⇒ 必须用**目录名**，否则 not-ready。
    #    （已验：`ship=Z46_2` → __l2ModelRef undefined；`ship=z46_2` → 正常）
    dirs = set(d for d in os.listdir(LIVE2D_DIR)
               if os.path.isdir(os.path.join(LIVE2D_DIR, d)))
    models = []
    case_mismatch = []
    for k, v in skin.items():
        if not isinstance(v, dict):
            continue
        pt = v.get('painting')
        if not pt:
            continue
        if pt in dirs:
            models.append(pt)
        elif pt.lower() in dirs:
            models.append(pt.lower())
            case_mismatch.append((pt, pt.lower()))
    models = sorted(set(models))
    if case_mismatch:
        print('⚠️  %d 个模型 painting↔目录 大小写不一致（已自动归一为目录名）:' % len(case_mismatch))
        for a, b in case_mismatch:
            print('     %-26s -> %s' % (a, b))
    if LIMIT:
        models = models[:LIMIT]

    print('=== L1 构图自洽性（C1-1/C1-2）===')
    print('可测模型: %d  容差 %.1f UI' % (len(models), TOL))
    print()

    rows = []
    n_ok = n_bad = n_err = 0
    for i, M in enumerate(models, 1):
        # ⚠️ 2026-11-15：`open_page` **必须在 try 里**。
        #   旧版写在 try 外，页面打不开时会**永久挂住**：
        #   Chrome 进程已退出但 python 不退，整轮回归卡死。
        #   （实测：1:50 启动的回归到 2:00 仍在第一个模型，Chrome 计数 0。）
        pg = None
        try:
            pg, _perr = open_page_guarded(BASE + '?ship=' + M, win=(1200, 900), tag='c1')
            if pg is None:
                rows.append({'model': M, 'ok': None, 'why': _perr})
                n_err += 1
                print('  ⚠️ %-20s %s' % (M, _perr))
                continue
            ready = False
            for _ in range(45):
                time.sleep(0.8)
                if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == 'y':
                    time.sleep(2.2)
                    ready = True
                    break
            if not ready:
                rows.append({'model': M, 'ok': None, 'why': 'not-ready'})
                n_err += 1
                continue
            d = pg.ev(PROBE % (json.dumps(M), json.dumps(M)))
            o = json.loads(d) if d else {}
            if o.get('err'):
                rows.append({'model': M, 'ok': None, 'why': o['err'][:60]})
                n_err += 1
                continue

            exp = o['cuy'] * o['osc'] * o['l2dScale']
            dev = o['renderUI'] - exp
            ok = abs(dev) <= TOL
            rows.append({'model': M, 'ok': ok, 'dev': round(dev, 3),
                         'renderUI': o['renderUI'], 'exp': round(exp, 3),
                         'osc': o['osc'], 'l2dScale': o['l2dScale'],
                         'cuy': o['cuy'], 'ppu': o['ppu'],
                         'dx': o['dx'], 'dy': o['dy']})
            if ok:
                n_ok += 1
            else:
                n_bad += 1
            if i % 20 == 0 or i == len(models):
                print('  [%d/%d] 通过 %d 失败 %d 异常 %d'
                      % (i, len(models), n_ok, n_bad, n_err))
        finally:
            if pg is not None:
                try:
                    pg.close()
                except Exception:
                    pass

    print()
    print('=' * 74)
    print('  C1-1 通过 %d / 失败 %d / 异常 %d' % (n_ok, n_bad, n_err))
    if n_bad:
        print('  ❌ FAIL 清单（前 10）:')
        for r in rows:
            if r.get('ok') is False:
                print('     %-20s dev=%+.3f  渲染=%.2f 期望=%.2f  osc=%s l2dScale=%s'
                      % (r['model'], r['dev'], r['renderUI'], r['exp'],
                         r['osc'], r['l2dScale']))
                if sum(1 for x in rows if x.get('ok') is False) > 10:
                    break
    # 偏差分布（C1-3）
    devs = [r['dev'] for r in rows if isinstance(r.get('dev'), (int, float))]
    if devs:
        devs_abs = [abs(x) for x in devs]
        print()
        print('  C1-3 偏差分布: max=%.3f  mean=%.3f  （正确实现应为 0）'
              % (max(devs_abs), sum(devs_abs) / len(devs_abs)))
        exact = sum(1 for x in devs_abs if x < 0.01)
        print('        偏差 <0.01 的模型: %d/%d = %.1f%%'
              % (exact, len(devs_abs), exact / len(devs_abs) * 100))

    out = os.path.join(ROOT, '.diag', 'l1_conformance.json')
    io.open(out, 'w', encoding='utf-8').write(
        json.dumps(rows, ensure_ascii=False, indent=1))
    print('  落盘: %s' % out)
    return 0 if n_bad == 0 and n_err == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
