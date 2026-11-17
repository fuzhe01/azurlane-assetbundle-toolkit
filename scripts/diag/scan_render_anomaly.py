"""scan_render_anomaly.py — 渲染异常离线扫描（R1 参数配置层 / R2 数据一致性层）。

## 为什么先做离线版
浏览器侧的「画面异常」检测受相位漂移、坐标系换算、渲染时序三重干扰，
本轮实测单次画面测量噪声极差可达 85%（见 `docs/DIAG_feiteliekaer_4_ghost_20261118.md`）。
而**配置层的异常可以完全离线判定**，零噪声、3 秒扫完全库。

## R1 超界遮挡风险（G-31 同族）
```
定义：某些行在数据层标 `ignore_action=1`，其参数若被动作曲线覆盖，
      会打开「超界遮挡件」（顶点跳度数百倍画布）⇒ 全屏黑/大块异物。
G-31 已修：`ignore_action=1` 的行改为每帧重申（`_T_REPEAT` 分支）。
本扫描：找出**该修但可能漏修**的组合 ——
      `ignore_action=1` 且 `start_value != 0` 且 `mode==1`（实测只有 13 行，10 个模型）
      + 扩展口径：`ignore_action=1` 且 `param` 非空（全量，用于观察）
```

## R2 「参数名在 moc3 里不存在」一致性
```
定义：`ship_l2d_map` 引用的参数名，在该模型 `moc3_params` 里找不到。
判据分级（依据 IL2CPP 反汇编 `Live2dChar.GetCubismParameter` 用
      `StringComparison.Ordinal` 精确匹配）：
  exact 命中      ⇒ 正常
  归一化后可命中  ⇒ 游戏侧也查不到（Ordinal 不归一）⇒ **不算缺陷**
  归一化也查不到  ⇒ 数据错名（如 jianye_4 的 `Paran` vs `Param`）⇒ 真缺陷
```

## R3 动作组缺失（配置层）
```
`ship_l2d_map` 引用的 `action` 在 `model3.json` 的 `Motions` 键里不存在
⇒ 点击后 startMotion 静默失败。按名字归一（忽略大小写/下划线）判定。
```

## 用法
```
py -3 scripts/diag/scan_render_anomaly.py                # 全库
py -3 scripts/diag/scan_render_anomaly.py --json out.json
py -3 scripts/diag/scan_render_anomaly.py --model ougen_8
```
退出码 = R2(真缺陷) + R3 的行数，0 才算干净。
"""
import argparse
import collections
import json
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
G = os.path.join(ROOT, 'Output', 'gallery_v2')
L2D = os.path.join(ROOT, 'Output', 'Live2D')


def nk(s):
    """动作组名归一：忽略大小写与下划线"""
    return re.sub(r'[^a-z0-9]', '', (s or '').strip().lower())


def pnorm(s):
    """参数名归一：去空白、小写、去 Param 前缀、去下划线。
    仅用于判定「游戏侧 Ordinal 也查不到」的前提，不用于等价改写。"""
    s = (s or '').strip().lower()
    s = re.sub(r'^param', '', s)
    return s.replace('_', '')


def load():
    m = json.load(open(os.path.join(G, 'ship_l2d_map.json'), encoding='utf-8'))
    par = json.load(open(os.path.join(G, 'moc3_params.json'), encoding='utf-8'))
    return m, par


def scan(m, par, only=None):
    R1a = []   # G-31 精确口径
    R1b = []   # 扩展观察口径
    R2d_act = []   # 参数名写不进 moc3，但有可播动作（点有反应，参数状态无效）
    R2d_dead = []  # 参数名写不进 且 无动作（真死区）
    R2i = []   # 仅归一化后可命中（游戏侧同样失效，不计缺陷）
    R3 = []    # 动作组缺失
    Z0 = []    # map 有、磁盘无 model3

    for k, rows in m.items():
        if only and k != only:
            continue
        p3 = os.path.join(L2D, k, k + '.model3.json')
        if not os.path.exists(p3):
            Z0.extend([(k, r.get('draw')) for r in rows])
            continue
        j = json.load(open(p3, encoding='utf-8'))
        groups = {nk(g) for g in (j.get('FileReferences', {}).get('Motions') or {})}
        ps = set(par.get(k, []))
        pmap = collections.defaultdict(list)
        for p in ps:
            pmap[pnorm(p)].append(p)

        for r in rows:
            a, pv = r.get('action'), r.get('param')
            ia = r.get('ignore_action')
            sv = r.get('start_value')
            mode = r.get('mode')

            if ia == 1:
                item = (k, r.get('draw'), pv, sv, mode, r.get('range'))
                if mode == 1 and sv not in (0, None):
                    R1a.append(item)
                if isinstance(pv, str) and pv and pv != 'empty':
                    R1b.append(item)

            if isinstance(pv, str) and pv and pv != 'empty' and pv.strip() not in ps:
                tgt = (k, r.get('draw'), pv, r.get('type'), r.get('kind'))
                if pmap.get(pnorm(pv)):
                    R2i.append(tgt + (pmap[pnorm(pv)][0],))
                elif isinstance(a, str) and a:
                    # ★ 关键区分（2026-11-18）：参数名写不进 moc3，但**有可播动作**时
                    #   点击仍会播那条动作，只是"参数状态"不生效。
                    #   与「既无动作又无参数」的死区不是一回事，不能合并计数。
                    R2d_act.append(tgt + (a,))
                else:
                    R2d_dead.append(tgt)

            if isinstance(a, str) and a and nk(a) not in groups:
                R3.append((k, r.get('draw'), a))
    return dict(R1a=R1a, R1b=R1b, R2d_act=R2d_act, R2d_dead=R2d_dead,
                R2i=R2i, R3=R3, Z0=Z0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model')
    ap.add_argument('--json')
    ap.add_argument('--verbose', action='store_true')
    # ★ 2026-11-18：接入回归用。已知真缺陷数当基线，只有**超过**才非零退出，
    #   否则回归会因为"已知问题仍在"永久报红（那是噪声，不是新缺陷）。
    ap.add_argument('--baseline', type=int, default=None,
                    help='已知真缺陷行数基线；超过才非零退出')

    a = ap.parse_args()
    _envb = os.environ.get('BASELINE')
    if a.baseline is None and _envb not in (None, ''):
        try: a.baseline = int(_envb)
        except Exception: pass

    m, par = load()
    b = scan(m, par, a.model)

    print('=' * 72)
    print('渲染异常离线扫描（R1 参数配置 / R2 参数名一致性 / R3 动作组）')
    print('=' * 72)

    def line(tag, key, note):
        rows = b[key]
        models = len({r[0] for r in rows})
        print('%-26s 行=%-5d 模型=%-4d  %s' % (tag, len(rows), models, note))

    line('R1a 超界遮挡(G-31口径)', 'R1a', 'ignore_action=1 + mode=1 + start!=0')
    line('R1b 同族观察(全量)', 'R1b', 'ignore_action=1 且有参数名')
    line('R2i 参数名仅归一化可中', 'R2i', '游戏侧 Ordinal 亦失效 → 不计缺陷')
    line('R2d-act 参数名无效但有动作', 'R2d_act', '点了会播动作，仅参数状态不生效')
    line('R2d-dead 参数名无效且无动作', 'R2d_dead', '★ 真死区')
    line('R3 动作组缺失', 'R3', '点击后 startMotion 静默失败')
    line('Z0 磁盘无 model3', 'Z0', '源包已删，不可恢复')

    print()
    print('--- R2d-dead 真死区（既无动作、参数也无效）---')
    for r in b['R2d_dead']:
        print('   %-16s draw=%-14s param=%-24s type=%s kind=%s' % (r[0], str(r[1]) or '-', r[2], r[3], r[4]))
    print()
    print('--- R2d-act 参数无效但有动作（非死区，前 15）---')
    for r in b['R2d_act'][:15]:
        print('   %-16s draw=%-14s param=%-24s action=%s' % (r[0], str(r[1]) or '-', r[2], r[5]))

    print()
    print('--- R3 动作组缺失 ---')
    for r in b['R3']:
        print('   %-16s draw=%-14s action=%s' % r)

    print()
    print('--- Z0 磁盘无 model3 ---')
    zm = collections.Counter(r[0] for r in b['Z0'])
    for k, n in zm.most_common():
        print('   %-16s 行=%d' % (k, n))

    if a.verbose:
        print()
        print('--- R1a 超界遮挡风险（G-31 口径，需每帧重申）---')
        for r in b['R1a']:
            print('   %-16s draw=%-14s param=%-20s start=%-6s mode=%s range=%s' % (
                r[0], str(r[1]) or '-', str(r[2]), r[5] if False else r[3], r[4], r[5]))
        print()
        print('--- R2i 仅归一化可命中（前 40，非缺陷）---')
        for r in b['R2i'][:40]:
            print('   %-16s %-24s → %s' % (r[0], r[2], r[3]))

    if a.json:
        out = {k: [list(x) for x in v] for k, v in b.items()}
        json.dump(out, open(a.json, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('\n已写出: %s' % a.json)

    real = len(b['R2d_dead']) + len(b['R3'])
    if a.baseline is not None:
        over = real - a.baseline
        print()
        print('基线 %d / 实测 %d  ⇒ %s' % (
            a.baseline, real, ('新增 %d 项（拦截）' % over) if over > 0 else '无新增'))
        return max(0, over)
    print()
    print('真缺陷行数（R2d-dead + R3）= %d' % real)
    print('R1a（需每帧重申，G-31 已修，此处为核对口径）= %d 行 / %d 模型'
          % (len(b['R1a']), len({r[0] for r in b['R1a']})))
    return real


if __name__ == '__main__':
    sys.exit(main())
