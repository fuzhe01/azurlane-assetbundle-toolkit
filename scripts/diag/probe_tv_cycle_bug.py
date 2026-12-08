"""诊断 feiteliekaer_4 idle1 电视切换：为什么右切序列是 1-2-3-1-1-1。

## 用户实测
初始参数下右切：画面 1-2-3-1-1-1（第4次后不再变）
期望：1-2-3-1-2-3 循环（p mod 3 + 1）

## 假设
动画曲线按「动作播放次数」或某个有限 keyframe 驱动电视画面，
只有前几次切换有曲线，之后 p 继续涨但画面参数不再变化 ⇒ 卡住。
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
KEY = 'feiteliekaer_4'

# 找 feiteliekaer_4 的 live2d 数据
cands = []
for base in (r'Output\gallery_v2', r'Output', r'inputs'):
    for root, dirs, files in os.walk(base):
        for f in files:
            if KEY in f.lower() and (f.endswith('.json') or f.endswith('.motion3.json')):
                cands.append(os.path.join(root, f))
        if root.count(os.sep) - base.count(os.sep) > 3:
            dirs[:] = []
print(f'feiteliekaer_4 相关文件 {len(cands)}:')
for c in cands[:20]:
    print('  ', c)
