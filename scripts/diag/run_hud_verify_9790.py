"""用 9790 端口跑全部 HUD 验证（chrome_tree 启动的实例，不会被宿主清理）。

## 为什么单独写
```
之前用 9785，每次命令结束 Edge 就被宿主清理掉
chrome_tree.launch 带 Job Object，父进程不死就不会被清
⇒ 改用 9790
```
"""
import json
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# 临时把脚本里的端口 9785 改 9790 跑（不修改源文件）
TARGETS = [
    'verify_rings_fire',
    'survey_hud14_live',
    'verify_d35_negative',
    'verify_hud_group2',
]


def sh(args):
    r = subprocess.run(args, capture_output=True, text=True,
                       encoding='utf-8', errors='replace', cwd=r'D:\azurlane-assetbundle-toolkit')
    return (r.stdout or '') + (r.stderr or ''), r.returncode


for name in TARGETS:
    print('=' * 70)
    print('跑 %s（端口 9790）' % name)
    print('=' * 70)
    # 用 sed 式临时替换：读原文件，替换端口，写临时文件，跑完删
    import io
    import os
    import tempfile
    src = r'D:\azurlane-assetbundle-toolkit\scripts\diag\%s.py' % name
    if not os.path.isfile(src):
        print('  文件不存在')
        continue
    txt = io.open(src, encoding='utf-8').read()
    txt2 = txt.replace('[9785, 9222, 9333]', '[9790, 9785, 9222]')
    if txt2 == txt:
        # 试试其它形式
        txt2 = txt.replace('9785', '9790')
    tmp = os.path.join(tempfile.gettempdir(), 'run_%s.py' % name)
    io.open(tmp, 'w', encoding='utf-8').write(txt2)
    out, rc = sh(['py', '-3', tmp])
    # 输出末尾 20 行
    lines = out.strip().split('\n')
    for l in lines[-20:]:
        print(l)
    print('  exit=%d' % rc)
    print()
    try:
        os.remove(tmp)
    except OSError:
        pass