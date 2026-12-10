"""只读汇总批17 各专项验证脚本的真实判据质量（读代码 + 已实跑的结果）。"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
D = r'D:\azurlane-assetbundle-toolkit\scripts\diag'

print('=== 批17 判据质量盘点（按"是否有阳性载荷"分类）===')
print()
print('【有真载荷 + 阴性，判据合格】')
print('  D18 主路径   verify_d18_cdp_real.py   6/6 PASS，读 __l2ClickRule.isClick')
print('  D18 语音     verify_d18_voice_stat.py 统计版 PASS，读字幕正文')
print('  L1 构图      verify_d27_d33_l1.py     computeFraming 真调 + 改 shift 结果变化（x 520.5→672.7）')
print()
print('【只有阴性/出口存在，缺阳性载荷 —— INVALID_EVIDENCE】')
print('  D33 stopDrag verify_d27_d33_l1.py     D33d 只是"可调用无异常"（状态标签）')
print('               verify_stopdrag.py       本模型 type14=0，②无法注入(no drag row)')
print('               ⇒ "拖动中播动作真的清空 dragDown"从未被真实验证')
print('  D27 listener verify_d27_d33_l1.py     "出口存在" + 数据三元组结构，无行为载荷')
print('  D19 type3     verify_l4_type3.py       需实跑确认（本轮未跑）')
print()
print('【selftest 通过但可能是常量/存在断言】')
print('  6 个 selftest 共 443 条全过，但 D18 曾证明"常量断言假绿"')
print('  ⇒ 不能只看 selftest PASS，要看判据读的是什么载荷')

print()
print('=== 结论 ===')
print('批17 已完成：D18（两条路径）、L1（构图）')
print('批17 待补阳性载荷：D33 stopDrag、D27 listener、D19 type3 等')
print('方法：按方向B，用真源行号 + 功能载荷判据 + 阴性对照，逐项收口')