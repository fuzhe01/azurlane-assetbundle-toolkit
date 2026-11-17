# 可复用横向扫描器：Live2D 互动配置 × moc3 参数 × motion 组 三方对账
"""l2d_interaction_scan.py -- 横向筛查 Live2D 互动配置里"点了没反应"的行。

不依赖浏览器、不依赖单模型：把 ship_l2d_map / moc3_params / model3.json
三方对账，输出每类失效行的清单与模型分布。

用法：
    py -3 scripts/diag/l2d_interaction_scan.py            # 全库汇总
    py -3 scripts/diag/l2d_interaction_scan.py --json out.json
    py -3 scripts/diag/l2d_interaction_scan.py --model baifeng_2

判据（每类都给出「是不是真缺陷」的定性）：
  A1 动作组缺失        真缺陷：点击后 mm.startMotion 会静默失败
  A2 参数名写不进 moc3 需逐模型核：游戏侧 GetCubismParameter 用 StringComparison.Ordinal
                       ⇒ 精确匹配 ⇒ 游戏同样写不进 ⇒ 非本项目缺陷（数据如此）
  A3 两者皆无          真缺陷：既不能播动作也不能写参数 = 死区
退出码 = A1+A3 的行数（真缺陷），0 才算干净。
"""
import sys, os, json, re, collections, argparse

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
G = os.path.join(ROOT, 'Output', 'gallery_v2')
L2D = os.path.join(ROOT, 'Output', 'Live2D')


def nk(s):
    """动作组名归一：忽略大小写与下划线（真源 Name 可能是 touch_head 或 TouchHead）"""
    return re.sub(r'[^a-z0-9]', '', (s or '').strip().lower())


def load():
    m = json.load(open(os.path.join(G, 'ship_l2d_map.json'), encoding='utf-8'))
    par = json.load(open(os.path.join(G, 'moc3_params.json'), encoding='utf-8'))
    return m, par


def scan(m, par, only=None):
    buckets = collections.defaultdict(list)
    for k, rows in m.items():
        if only and k != only:
            continue
        p3 = os.path.join(L2D, k, k + '.model3.json')
        if not os.path.exists(p3):
            buckets['Z0_model_missing'].extend([(k, r.get('draw')) for r in rows])
            continue
        j = json.load(open(p3, encoding='utf-8'))
        groups = {nk(g) for g in (j.get('FileReferences', {}).get('Motions') or {})}
        ps = set(par.get(k, []))
        for r in rows:
            a, p = r.get('action'), r.get('param')
            has_a = isinstance(a, str) and bool(a)
            has_p = isinstance(p, str) and bool(p) and p != 'empty'
            a_ok = has_a and nk(a) in groups
            p_ok = has_p and p.strip() in ps
            if has_a and not a_ok:
                buckets['A1_action_missing'].append((k, r.get('draw'), a))
            if has_p and not p_ok:
                buckets['A2_param_dead'].append((k, r.get('draw'), p))
            if has_p and not p_ok and not a_ok:
                buckets['A3_fully_dead'].append((k, r.get('draw'), p, a, r.get('type'), r.get('kind')))
    return buckets


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model')
    ap.add_argument('--json')
    ap.add_argument('--verbose', action='store_true')
    ap.add_argument('--baseline', type=int, default=None,
                    help='已知真缺陷行数基线；超过才非零退出')

    args = ap.parse_args()
    _envb = os.environ.get('BASELINE')
    if getattr(args, 'baseline', None) is None and _envb not in (None, ''):
        try: args.baseline = int(_envb)
        except Exception: pass

    m, par = load()
    b = scan(m, par, args.model)

    print('=' * 68)
    print('Live2D 互动配置 横向对账（ship_l2d_map × moc3_params × model3.json）')
    print('=' * 68)
    for key in ('A1_action_missing', 'A2_param_dead', 'A3_fully_dead', 'Z0_model_missing'):
        rows = b.get(key, [])
        models = len({r[0] for r in rows})
        print(f'{key:20} 行={len(rows):5}  模型={models:4}')

    print()
    print('--- A1 动作组缺失（点击会静默失败）---')
    for r in b.get('A1_action_missing', []):
        print('  ', r)

    print()
    print('--- A3 两者皆无（死区）---')
    for r in b.get('A3_fully_dead', []):
        print('  ', r)

    if args.verbose:
        print()
        print('--- A2 参数名写不进 moc3（游戏侧 Ordinal 精确匹配 ⇒ 同样写不进）---')
        c = collections.Counter(r[0] for r in b.get('A2_param_dead', []))
        for k, n in c.most_common():
            print(f'   {k:20} {n}')

    if args.json:
        out = {k: [list(x) for x in v] for k, v in b.items()}
        json.dump(out, open(args.json, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(f'\n已写出: {args.json}')

    real = len(b.get('A1_action_missing', [])) + len(b.get('A3_fully_dead', []))
    if getattr(args, 'baseline', None) is not None:
        over = real - args.baseline
        print('\n基线 %d / 实测 %d  ⇒ %s' % (
            args.baseline, real, ('新增 %d 项（拦截）' % over) if over > 0 else '无新增'))
        return max(0, over)
    print(f'\n真缺陷行数（A1+A3）= {real}')
    return real


if __name__ == '__main__':
    sys.exit(main())
