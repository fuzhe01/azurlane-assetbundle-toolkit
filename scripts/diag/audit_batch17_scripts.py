"""只读审计：批17 各专项验证脚本的判据质量（是否读载荷 + 有无阴性对照）。"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
D = r'D:\azurlane-assetbundle-toolkit\scripts\diag'

FILES = ['verify_d27_d33_l1.py', 'verify_l4_type3.py', 'verify_stopdrag.py',
         'verify_stopdrag_pos.py', 'verify_type3_action_list_ring.py',
         'verify_type3_no_batch_play.py', 'verify_type1_hold_time.py']

for fn in FILES:
    p = os.path.join(D, fn)
    if not os.path.isfile(p):
        continue
    s = io.open(p, encoding='utf-8', errors='replace').read()
    # 找判据形态
    n_eq = len(re.findall(r'\b(eq|assert|expect|chk)\s*\(', s))
    n_neg = len(re.findall(r'阴性|NEG|negative|关掉|消融|false.*expect|expect.*False', s, re.I))
    n_payload = len(re.findall(r'before|after|delta|currentGroup|getParameter|\.scale|\.x\b|值变化|前后', s))
    # 找真实返回值读取（typeof window.* / JSON.stringify）
    n_exit = len(re.findall(r'window\.__l2\w+|JSON\.stringify|typeof', s))
    print('%-36s 判据%3d 阴性%3d 载荷%3d 出口%3d' % (fn, n_eq, n_neg, n_payload, n_exit))