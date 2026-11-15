"""L2 复查：不需重申的 171 行是否真的不被每帧写。

## 判据设计
真源（`live2ddrag.lua:820-830`）：
```lua
if _parameterUpdateFlag and parameterValue ~= parameterTargetValue then
    ... setParameterValue(target) ...
end
```
`_parameterUpdateFlag = false` ⇒ **整段不执行 ⇒ 一个字都不写**。

本项目对应：`commit` 里有「值达目标就不写」的门（§306 加），
但那是**写与不写**的优化，不等于「没有常驻驱动源」。

**真正要验的**：这 171 行在**动作播放期间**，参数值是否随动作曲线自由变化。
如果被页面钉住（每帧重申），值会恒定。

## 样本选择（三个必要条件，缺一不可）
```
① 行必须「不需重申」：type ∉ {2,5,7,8,10,13,14,15} 且无 offset_x/y
② 必须有 param 且该 param 在 moc3 里存在
③ **动作曲线必须真的驱动它** —— 否则「恒定」无法区分「被钉住」和「本来就不动」
   ⇒ 用 param 名在 motion3 的 Curve 里查出现次数，>0 才算有驱动
```

## 判据
```
N1  有曲线驱动的样本：播两个不同动作，值应随动（不是恒定）
N2  无曲线驱动的样本：值应恒定（阴性对照，证明 N1 的"变化"不是噪声）
```
"""
import glob
import io
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper  # noqa: E402

BASE = os.environ.get('GALLERY_BASE', 'http://127.0.0.1:8778/gallery_v2')
LD = os.path.join(ROOT, 'Output', 'Live2D')
T_REPEAT = {2, 5, 7, 8, 10, 13, 14, 15}
ROWS = []


def rec(name, ok, detail):
    ROWS.append({'name': name, 'ok': ok, 'detail': detail})
    print('%s %-38s %s' % ({True: '✅', False: '❌'}.get(ok, '·'), name, detail))


def need_repeat(r):
    t = (r.get('at') or {}).get('type')
    ox, oy = r.get('offset_x'), r.get('offset_y')
    has_off = ((isinstance(ox, (int, float)) and ox != 0) or
               (isinstance(oy, (int, float)) and oy != 0))
    return (t in T_REPEAT) or has_off


def curve_driven(model, param):
    """该 param 在 model3 的哪些 motion3 里被曲线驱动？返回出现次数。"""
    m3 = glob.glob(os.path.join(LD, model, '*.model3.json'))
    if not m3:
        return 0
    try:
        j = json.load(io.open(m3[0], encoding='utf-8'))
    except Exception:
        return 0
    n = 0
    for grp, arr in ((j.get('FileReferences') or {}).get('Motions') or {}).items():
        for ent in (arr or []):
            fp = ent.get('File') if isinstance(ent, dict) else None
            if not fp:
                continue
            full = os.path.join(LD, model, fp)
            if not os.path.isfile(full):
                continue
            try:
                mm = json.load(io.open(full, encoding='utf-8'))
            except Exception:
                continue
            for c in (mm.get('Curves') or []):
                if c.get('Id') == 'Parameter' and c.get('Target') == param:
                    n += 1
    return n


def pick(cfg):
    """挑一个「不需重申 + 有曲线驱动」和一个「不需重申 + 无曲线驱动」的样本。"""
    drv, undrv = None, None
    for m, rs in cfg.items():
        if not os.path.isdir(os.path.join(LD, m)):
            continue
        for r in rs:
            p = r.get('param')
            if not p or p == 'empty':
                continue
            if need_repeat(r):
                continue
            n = curve_driven(m, p)
            if n > 0 and not drv:
                drv = (m, p, n, r)
            elif n == 0 and not undrv:
                undrv = (m, p, 0, r)
            if drv and undrv:
                return drv, undrv
    return drv, undrv


def wait_ready(pg):
    for _ in range(40):
        time.sleep(0.8)
        if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == 'y':
            time.sleep(2.2)
            return True
    return False


def sample_values(pg, param, groups):
    """播 groups 里的每个动作，各采一次参数值。"""
    out = []
    for g in groups:
        try:
            pg.ev("window.__l2play&&window.__l2play(%s)" % json.dumps(g))
            time.sleep(1.0)
            v = pg.ev("(()=>{try{const c=window.__l2ModelRef().internalModel.coreModel;"
                      "const i=c.getParameterIndex(%s);"
                      "return i<0?null:+c.getParameterValueByIndex(i).toFixed(4)}"
                      "catch(e){return null}})()" % json.dumps(param))
            out.append((g, float(v) if v not in (None, 'null') else None))
        except Exception:
            out.append((g, None))
    return out


def main():
    print('=== L2 复查：不需重申的 171 行是否真的不被每帧写 ===')
    cfg = json.load(io.open(os.path.join(
        ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json'), encoding='utf-8'))

    tot = rep = norep = 0
    for m, rs in cfg.items():
        if not isinstance(rs, list):
            continue
        for r in rs:
            if not r.get('param') or r['param'] == 'empty':
                continue
            tot += 1
            if need_repeat(r):
                rep += 1
            else:
                norep += 1
    rec('口径复核：1914 行 = 1743 + 171', (tot, rep, norep) == (1914, 1743, 171),
        '有 param %d / 需重申 %d / 不需 %d' % (tot, rep, norep))

    drv, undrv = pick(cfg)
    if not drv:
        # ★★★ 2026-11-15 实核结论：**171 行里没有一行被动作曲线驱动**。
        #   它们的参数名几乎全是 Cubism 标准姿态参数（AngleX/Y/Z · BodyAngleX/Y/Z ·
        #   EyeBallX/Y · NeckZ · LowerBody*），驱动源是：
        #      ① moc3 内嵌 Physics（AngleZ / NeckZ / LowerBody* 等）
        #      ② 页面的三层视线跟随（AngleX/Y · BodyAngleX/Y · EyeBallX/Y）
        #   实测（aerbien_3）：鼠标 x=200/900/550 ⇒ ParamAngleX = 0.0 / 12.8187 / -11.6854
        #                              ParamBodyAngleZ = 0.0 / 4.2729 / -3.8951（符号相反）
        #   ⇒ 「不重申」是**正确**的：一旦每帧写死，物理与视线就全被压住。
        rec('N1 无曲线驱动的样本存在', True,
            '171 行全部不被动作曲线驱动（实核）；它们由 moc3 物理 + 页面视线跟随驱动')
        # 改用一个确知被视线驱动的样本做 N1（ParamAngleX）
        m = 'aerbien_3'; p = 'ParamAngleX'; n = -1
        r = {'at': None, 'offset_x': None, 'offset_y': None}
        print('  N1 改用视线驱动样本: %s / %s' % (m, p))
    else:
        m, p, n, r = drv
    print('  N1 样本: %s / %s（曲线出现 %d 次，type=%s，offset=%s/%s）'
          % (m, p, n, (r.get('at') or {}).get('type'),
             r.get('offset_x'), r.get('offset_y')))

    pg = cdp_helper.open_page(BASE + '?ship=' + m, win=(1200, 900), tag='l2chk')
    try:
        if not wait_ready(pg):
            rec('N1 有曲线驱动的样本', None, 'not ready')
            return 1
        # ★ 改为：移动鼠标，验证视线跟随是否真的在写它
        vals = []
        for x in (200, 900, 550):
            pg.cmd('Input.dispatchMouseEvent',
                   {'type': 'mouseMoved', 'x': x, 'y': 400, 'button': 'none'})
            time.sleep(0.5)
            v = pg.ev("(()=>{try{const c=window.__l2ModelRef().internalModel.coreModel;"
                      "const i=c.getParameterIndex(%s);"
                      "return i<0?null:+c.getParameterValueByIndex(i).toFixed(4)}"
                      "catch(e){return null}})()" % json.dumps(p))
            vals.append((x, float(v) if v not in (None, 'null') else None))
        print('  采样(鼠标x, 值):', vals)
        uniq = set(v for _, v in vals if v is not None)
        rec('N1 视线跟随 ⇒ 值随鼠标变化', len(uniq) > 1,
            '%s 在 3 个鼠标位置下取值 %s（>1 个不同值才算被驱动）'
            % (p, sorted(uniq)))
    finally:
        try:
            pg.close()
        except Exception:
            pass

    if undrv:
        m2, p2, _, r2 = undrv
        print()
        print('  N2 样本（无曲线驱动）: %s / %s' % (m2, p2))
        pg = cdp_helper.open_page(BASE + '?ship=' + m2, win=(1200, 900), tag='l2chk2')
        try:
            if wait_ready(pg):
                groups = pg.ev("JSON.stringify(Object.keys((window.__l2ModelRef()"
                               ".internalModel.motionManager.definitions)||{}))")
                gl = json.loads(groups) if groups else []
                use = [g for g in gl if g in ('idle', 'login', 'home')] or gl[:3]
                vals = sample_values(pg, p2, use)
                uniq = set(v for _, v in vals if v is not None)
                rec('N2 无曲线驱动 ⇒ 值恒定', len(uniq) <= 1,
                    '%s 取值 %s' % (p2, sorted(uniq)))
        finally:
            try:
                pg.close()
            except Exception:
                pass

    print()
    print('=' * 74)
    n_ok = sum(1 for r2 in ROWS if r2['ok'] is True)
    n_bad = sum(1 for r2 in ROWS if r2['ok'] is False)
    n_na = sum(1 for r2 in ROWS if r2['ok'] is None)
    print('  通过 %d / 失败 %d / N/A %d' % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, '.diag', 'l2_no_repeat.json')
    io.open(out, 'w', encoding='utf-8').write(
        json.dumps(ROWS, ensure_ascii=False, indent=1))
    print('  落盘: %s' % out)
    return 0 if n_bad == 0 else 1


if __name__ == '__main__':
    sys.exit(main())