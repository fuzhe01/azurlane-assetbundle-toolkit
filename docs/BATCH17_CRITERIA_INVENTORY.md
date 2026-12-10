# 批17 判据质量盘点（2026-12-10）

## 已完成（真载荷 + 阴性，判据合格）

| 项 | 脚本 | 判据 |
|---|---|---|
| D18 主路径 | verify_d18_cdp_real.py | 6/6 PASS，读 __l2ClickRule.isClick（CDP 真实事件） |
| D18 语音 | verify_d18_voice_stat.py | 统计版 PASS，读字幕正文，阴性 30px 恒 False |
| L1 构图 | verify_d27_d33_l1.py | computeFraming 真调 + 改 shift 结果变化（x 520.5→672.7） |

## 未达标（缺阳性载荷 —— INVALID_EVIDENCE）

| 项 | 现状 |
|---|---|
| D33 stopDrag | D33d 只是「可调用无异常」状态标签；verify_stopdrag.py 本模型 type14=0，②无法注入（no drag row）⇒ 「拖动中播动作真的清空 dragDown」从未真实验证 |
| D27 listener | 只验证出口存在 + 数据三元组结构，无行为载荷 |
| D19 type3 | verify_l4_type3.py 未实跑确认 |

## 不能只看 selftest PASS

6 个 selftest 共 443 条全过，但 D18 曾证明「常量断言假绿」（eq(CLICK_RADIUS,30) 掩盖了真缺陷）。
⇒ 每项必须看判据读的是什么载荷。

## 下一步

按方向 B，用真源行号 + 功能载荷判据 + 阴性对照逐项收口：
D33 stopDrag（找有 type14 的模型做阳性）/ D27 listener / D19 type3 等。
