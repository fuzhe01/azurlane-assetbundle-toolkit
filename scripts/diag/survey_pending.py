"""盘点所有未完成项：实际检查，不凭记忆。"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'


def read(p):
    try:
        return io.open(p, encoding='utf-8', errors='replace').read()
    except OSError:
        return None


print('=' * 78)
print('① palette①②③ 是否仍是重言式')
print('=' * 78)
hud = read(ROOT + r'\gallery_src\l2d_hud_data.js')
if hud:
    # 找 sCount 的赋值
    for m in re.finditer(r'.{0,200}sCount\s*=.{0,300}', hud, re.S):
        seg = m.group(0)
        if '_valsN' in seg:
            print('  l2d_hud_data.js 的 sCount 构造：')
            for l in seg.split('\n'):
                if l.strip():
                    print('    ', l.strip()[:100])
            break
    print()
    # 找 axes / axisIds
    for m in re.finditer(r'(const|let)\s+s(Axes|AxisIds)\s*=.{0,120}', hud):
        print('    ', m.group(0).strip()[:110])

print()
print('=' * 78)
print('② fail-open：palette null 时的归因判据')
print('=' * 78)
st = read(ROOT + r'\gallery_src\l2d_selftest.js')
if st:
    i = st.find('palette④')
    if i > 0:
        print(st[max(0, i - 700):i + 250])
    else:
        print('  找不到 palette④')

print()
print('=' * 78)
print('③ 断言数是否固定')
print('=' * 78)
if st:
    calls = re.findall(r"\bok\(\s*['\"]([^'\"]+)", st)
    print('  ok() 调用点共 %d 个：' % len(calls))
    for c in calls:
        print('    -', c[:60])

print()
print('=' * 78)
print('④ 之前记录的其他未完成项')
print('=' * 78)

# 4a. WF-230 缺的启动参数
wf = read(ROOT + r'\docs\WORKFLOWS.md')
if wf:
    seg = wf[wf.find('WF-230'):wf.find('WF-230') + 2000] if 'WF-230' in wf else ''
    has_noerr = '--noerrdialogs' in seg
    has_donate = '--do-not-de-elevate' in seg
    print('  4a. WF-230 是否补了 --noerrdialogs / --do-not-de-elevate: %s / %s'
          % (has_noerr, has_donate))

# 4b. split_big_configs 是否在管线
up = read(ROOT + r'\scripts\update_pipeline.py')
if up:
    print('  4b. split_big_configs 在管线: %s' % ('split_big_configs' in up))
    print('      build_clip_state_carry 在管线: %s' % ('build_clip_state_carry' in up))

# 4c. clip_state_carry 数据
mc = ROOT + r'\Output\gallery_v2\motion_chain.json'
if os.path.isfile(mc):
    o = json.load(io.open(mc, encoding='utf-8'))
    ms = o.get('models') or {}
    n = sum(1 for v in ms.values() if v.get('clip_state_carry'))
    print('  4c. clip_state_carry 非空: %d / %d' % (n, len(ms)))

# 4d. 备份是否可 HTTP 下载
print('  4d. Output/gallery_v2 下 .bak* 文件数: %d'
      % len([f for f in os.listdir(ROOT + r'\Output\gallery_v2')
             if '.bak' in f]))

# 4e. palette 双份定义
idx = read(ROOT + r'\gallery_src\index.html')
if idx:
    n_state = len(re.findall(r'window\.__l2PaletteState\s*=', idx))
    print('  4e. __l2PaletteState 定义处数: %d（应收敛为 1）' % n_state)

# 4f. verify_pipeline_sync 孤儿
print('  4f. verify_pipeline_sync 状态：需实跑')

# 4g. 审核子代理状态
print('  4g. audit-b14-sign 是否已回：未知（后台）')

print()
print('=' * 78)
print('⑤ 之前 AUDIT 里记的「待修」清单')
print('=' * 78)
docp = ROOT + r'\docs\AUDIT_REJECT_FIX_zerocdp.md'
d = read(docp)
if d:
    i = d.find('未修的部分')
    if i > 0:
        print(d[i:i + 700])