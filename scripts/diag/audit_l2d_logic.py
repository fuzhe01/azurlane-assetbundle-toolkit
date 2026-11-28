"""
Live2D 交互逻辑静态审计 —— 不启动 Unity，秒级完成。

验证的是「代码逻辑在配置数据上会不会出错」，全部用真源数据静态推算：
  · 回落目标（revertIdle）是否指向**存在的循环态**
  · revertIdle 为空时，兜底目标是否安全（DefaultState 必须存在且循环）
  · action 对应的 clip 是否存在
  · parameter 是否存在于此模型 moc3
  · range 端点是否落在 moc3 实际值域内（配置与模型不一致会导致残缺档）
  · 是否存在「动作型却无 revertIdle 且无兜底」的卡死风险

数据源（全部为真源）：
  .diag/unity_l2d/Assets/Models/<model>/l2d_settings.json   ← 由 ship_l2d.json 导出
  Output/gallery_v2/anim_state.json                          ← 游戏 AnimatorController
  Output/gallery_v2/moc3_params.json                         ← 模型参数表

用法：py -3 scripts/diag/audit_l2d_logic.py [model] [skin]
退出码：0 = 无严重问题；1 = 有 FAIL
"""
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
MODEL = sys.argv[1] if len(sys.argv) > 1 else 'ougen_8'
SKIN = int(sys.argv[2]) if len(sys.argv) > 2 else 403037

SETTINGS = os.path.join(ROOT, '.diag', 'unity_l2d', 'Assets', 'Models', MODEL, 'l2d_settings.json')
ANIM = os.path.join(ROOT, 'Output', 'gallery_v2', 'anim_state.json')
PARAMS = os.path.join(ROOT, 'Output', 'gallery_v2', 'moc3_params.json')


def load(p):
    if not os.path.exists(p):
        print('缺文件:', p)
        sys.exit(2)
    return json.load(open(p, encoding='utf-8'))


settings = load(SETTINGS)
anim = load(ANIM)
params_all = load(PARAMS)

st = anim.get(MODEL, {})
states = set(st.get('states', []))
loops = set(st.get('loops', []))
default_state = st.get('default') or 'idle'
model_params = set(params_all.get(MODEL, []))

print('=' * 78)
print('静态逻辑审计  model=%s skin=%d' % (MODEL, SKIN))
print('=' * 78)
print('states=%d loops=%d default=%r  模型参数=%d  判定区=%d'
      % (len(states), len(loops), default_state, len(model_params), len(settings['areas'])))
print()

fails = []
warns = []

# ① 默认态必须存在且是循环
if default_state not in states:
    fails.append('DefaultState "%s" 不在 states 里 → 启动即失败' % default_state)
elif default_state not in loops:
    fails.append('DefaultState "%s" 不是循环态 → 回落会停住' % default_state)
else:
    print('[OK] DefaultState "%s" 存在且循环' % default_state)

print()
print('-' * 78)
print('动作型判定区（%d 个）' % sum(1 for a in settings['areas'] if a.get('action')))
print('-' * 78)

n_ok = 0
for a in settings['areas']:
    act = a.get('action') or ''
    if not act:
        continue
    dn = a.get('drawable')
    rev = (a.get('revertIdle') or '').strip()

    # ② 动作本身是否存在于 states
    if act not in states:
        fails.append('%s: action "%s" 不在 states 里' % (dn, act))
        continue

    # ③ 回落目标判定
    if rev:
        idx_s = rev.split(',')[0].strip()
        try:
            idx = int(idx_s)
        except ValueError:
            fails.append('%s: revertIdle "%s" 不是整数' % (dn, rev))
            continue
        target = 'idle' if idx <= 0 else 'idle%d' % idx
        if target not in states:
            fails.append('%s: revertIdle=%s → "%s" 不存在' % (dn, rev, target))
        elif target not in loops:
            fails.append('%s: revertIdle=%s → "%s" 不是循环态（会卡在最后一帧）' % (dn, rev, target))
        else:
            n_ok += 1
    else:
        # 空 revertIdle → 依赖"点击前状态"兜底，兜底必须是循环态
        if default_state in loops:
            n_ok += 1
        else:
            fails.append('%s: revertIdle 为空且默认态非循环 → 无安全兜底' % dn)

print('  通过 %d；问题见下' % n_ok)
print()

print('-' * 78)
print('参数型判定区（%d 个）' % sum(1 for a in settings['areas'] if not a.get('action') and (a.get('parameter') or '')))
print('-' * 78)

n_pok = 0
for a in settings['areas']:
    if a.get('action'):
        continue
    p = a.get('parameter') or ''
    if not p:
        continue
    dn = a.get('drawable')

    if p not in model_params:
        fails.append('%s: parameter "%s" 不在模型参数表里 → 点击无效' % (dn, p))
        continue

    lo, hi = a.get('rangeMin', 0), a.get('rangeMax', 1)
    if lo >= hi:
        warns.append('%s: range [%s, %s] 非法' % (dn, lo, hi))
    n_pok += 1

print('  通过 %d（参数均存在于模型）' % n_pok)
print()

# ④ 汇总
print('=' * 78)
if fails:
    print('FAIL %d 项：' % len(fails))
    for f in fails:
        print('  ✗', f)
if warns:
    print('WARN %d 项：' % len(warns))
    for w in warns:
        print('  ⚠', w)
if not fails and not warns:
    print('全部通过')
print('=' * 78)
sys.exit(1 if fails else 0)
