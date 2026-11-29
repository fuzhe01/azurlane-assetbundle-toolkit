"""三处修复的静态判据（不启动 Unity，秒级）。

P1 存档：AlInteractive 有 TryLoadDrag/SaveDrag + PlayerPrefs + 键格式
P2 步长：过渡用 Time.fixedDeltaTime（不是 Time.deltaTime）
P3 回弹点：ApplyRevert 只在 stopDrag/拖拽结束分支，不在 OnClick
"""
import re
import sys

ROOT = r'D:\azurlane-assetbundle-toolkit\.diag\unity_l2d\Assets\Scripts\AlInteractive.cs'
src = open(ROOT, encoding='utf-8').read()
lines = src.split('\n')


def region(start_pat, end_pat):
    """抽取某方法体（简单大括号配平）。"""
    si = next(i for i, l in enumerate(lines) if re.search(start_pat, l))
    depth = 0; started = False
    for i in range(si, len(lines)):
        depth += lines[i].count('{') - lines[i].count('}')
        if '{' in lines[i]: started = True
        if started and depth <= 0:
            return '\n'.join(lines[si:i+1]), si, i
    return '\n'.join(lines[si:]), si, len(lines)-1


def strip_comments(text):
    """去掉 // 注释行/行尾注释——否则注释里提到 ApplyRevert 会被误判为真调用（本轮踩过）。"""
    out = []
    for line in text.split('\n'):
        # 去掉行尾 // 之后的内容（简单处理，够本判据用）
        idx = line.find('//')
        out.append(line[:idx] if idx >= 0 else line)
    return '\n'.join(out)

fails = []

# P1
print('=== P1 存档 ===')
checks = {
    'PlayerPrefs.SetFloat': 'PlayerPrefs.SetFloat' in src,
    'PlayerPrefs.HasKey': 'PlayerPrefs.HasKey' in src,
    '键格式 l2d_drag_': 'l2d_drag_' in src,
    'revert<0 前置': 'a.revert < 0f' in src or 'a.revert >= 0f' in src,
    'saveParameter 前置': 'saveParameter' in src,
    'Start 读存档': 'TryLoadDrag' in src and src.count('TryLoadDrag') >= 2,
}
for k, v in checks.items():
    print(f'  {"OK" if v else "FAIL"} {k}')
    if not v: fails.append('P1:'+k)

# P2
print()
print('=== P2 固定步长 ===')
late, _, _ = region(r'private void LateUpdate', r'^        }')
dt_ok = 'Time.fixedDeltaTime' in late
dt_bad = re.search(r'var dt\s*=\s*Time\.deltaTime', late) is not None
print(f'  {"OK" if dt_ok else "FAIL"} LateUpdate 用 Time.fixedDeltaTime')
print(f'  {"OK" if not dt_bad else "FAIL"} LateUpdate 未用 Time.deltaTime 作过渡步长')
if not dt_ok or dt_bad: fails.append('P2:dt')

# P3
print()
print('=== P3 回弹调用点 ===')
click, _, _ = region(r'private void OnClick', r'^        }')
click_nocomment = strip_comments(click)
click_has_revert = 'ApplyRevert' in click_nocomment
print(f'  {"OK" if not click_has_revert else "FAIL"} OnClick 不调 ApplyRevert（已排除注释）')
if click_has_revert: fails.append('P3:OnClick调了ApplyRevert')
# stopDrag 分支应有 ApplyRevert（MouseUp 的 else 分支 + 拖拽结束分支）
n_apply = src.count('ApplyRevert(')
print(f'  ApplyRevert 调用数(含定义外): {n_apply}')
print(f'  {"OK" if n_apply>=3 else "FAIL"} stopDrag 两处仍调 ApplyRevert')

print()
print('=== 结论 ===')
if fails:
    for f in fails: print('  ✗', f)
    sys.exit(1)
print('  三处静态判据全部通过')
