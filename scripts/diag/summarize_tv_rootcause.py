"""汇总目前三个层面已发现的根因（不等审核员，先把确定事实记下）。

三个 bug：
1. TV 换台画面 1-2-3-1-1-1（应 1-2-3-1-2-3）
2. idle21 符纸：6/7 竞态、8 后第三张被去掉
3. idle21 touch_idle23 有时无效

已发现：
A 数据层（真源 ship_l2d.lua）
B 导出层（motion3 / interaction）
C 运行时层（页面已有诊断）
"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
LUA = os.path.join(ROOT, '.diag', 'ref_siren', 'SIREN-main', '.tmp',
                   'lua', 'CN', 'sharecfg', 'ship_l2d.lua')
lines = io.open(LUA, encoding='utf-8', errors='replace').read().split('\n')


def block(bid):
    pat = re.compile(r'pg\.base\.ship_l2d\[%s\]' % bid)
    s = next((i for i, l in enumerate(lines) if pat.search(l)), None)
    if s is None:
        return None
    e = s + 1
    while e < len(lines) and 'pg.base.ship_l2d[' not in lines[e]:
        e += 1
    return lines[s:e]


def field(blk, name):
    if not blk:
        return None
    for ln in blk:
        m = re.match(r'\s*%s\s*=\s*(.+?),?\s*$' % re.escape(name), ln)
        if m:
            return m.group(1).rstrip(',')
    return None


def action_trigger(blk):
    if not blk:
        return None
    for i, ln in enumerate(blk):
        if re.match(r'\s*action_trigger\s*=\s*\{', ln):
            return ' '.join(x.strip() for x in blk[i:i + 6])
    return None


print('=== feiteliekaer_4 (skin 403143) 关键判定区真源 ===')
print(f'{"id":>8s} {"draw":16s} {"param":18s} {"kind":>5s} {"drag":>5s} '
      f'{"ignoreAct":>9s} {"revert":>6s} {"action_trigger"}')
print('-' * 130)
for bid in ('40314306', '40314307', '40314308', '40314323', '40314324',
            '40314396', '40314397'):
    b = block(bid)
    if not b:
        print(f'{bid}: 未找到')
        continue
    print(f'{bid:>8s} {str(field(b,"draw_able_name")).strip(chr(34)):16s} '
          f'{str(field(b,"parameter")).strip(chr(34)):18s} '
          f'{str(field(b,"kind")):>5s} {str(field(b,"drag_direct")):>5s} '
          f'{str(field(b,"ignore_action")):>9s} {str(field(b,"revert")):>6s} '
          f'{action_trigger(b)}')

print()
print('=== 关键语义（从真源字段直接读，不猜）===')
print('1. TouchDrag23/24：parameter=touch_drag27/26 的 listener（改参数），'
      'draw_able_name 是判定区名')
print('2. TouchDrag6/7/8：parameter="empty"，没有 listener，'
      '靠 action_trigger.action 播动作')
print('   6/7 ignore_action=1（忽略动作？或被当作 drag？），'
      '8 有 focus=1/down=1 且 ignore_action=0')
print('3. 三者 revert=-1（不自动回退），save_parameter=0')

# 检查 kind=2 在 live2ddrag.lua 的语义
L2D = os.path.join(ROOT, '.diag', 'ref_siren', 'SIREN-main', '.tmp',
                   'lua', 'CN', 'sharecfg', 'live2ddrag.lua')
print()
print('=== live2ddrag.lua 里 type=2 / ignore_action / focus / down 的处理 ===')
if os.path.isfile(L2D):
    ls = io.open(L2D, encoding='utf-8', errors='replace').read().split('\n')
    for i, ln in enumerate(ls, 1):
        if any(k in ln for k in ('ignore_action', 'ignoreAction', 'focus', '.down',
                                 'action_trigger', 'actionTrigger')):
            print(f'  L{i}: {ln.strip()[:120]}')
else:
    print('  live2ddrag.lua 未找到')
