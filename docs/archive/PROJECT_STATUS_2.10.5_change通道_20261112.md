<!-- PROJECT_STATUS §2.10.5 逐字外迁 | 原第 206-264 行 | 外迁日期 2026-11-12 |
-->  变更通道已在 S810-S833 全修；本段为历史记录，正文状态见主文档 §2.10。

#### 2.10.5 `listener_data.change` 通道：四层缺陷已全修，相对语义 ✅（S810-S833）

**① 四层缺陷与修复（每层都由拦截 `put` 实测判定，详见 TROUBLESHOOTING §S810-S815 / §S830-S833）**

| 层 | 缺陷 | 修法 | 判据证据 |
|---|---|---|---|
| L1 | `execL(tgt,v,prio)` 把 paramExec **对象当函数调** ⇒ `TypeError` 被空 catch 吞 ⇒ 计数恒 0 ⇒ **60 行从未写入** | 改 `execL.put(...)` + 失败走 `__l2ErrRec` | S810 计数 0→递增 |
| L2 | `state_sets` 用 **norm 后的键** 查 **原始键**表 ⇒ 永远 `undefined` ⇒ 目标参数名解析失败 | 遍历键 + norm 比较（三级 fallback） | S812 `hitsN:1 / writesN:0` → 能解析 |
| L3 | 通道 1（`ON_ACTION_PLAY`）被 `if(idleSet.has(g))` 包住 ⇒ 只有播待机组才发 ⇒ **42 行 type=1 收不到事件** | 移到 idleSet 判断之外；通道 3 保留在内 | S814 手动调 ret:true 但 play 后计数仍 0 → 定位到分支 |
| L4 | ①`getParameterValueByIndex(tgt)` **传名称不传索引** ⇒ `NaN` ⇒ 读 0 ⇒ 所有 `mode=1` 退化成绝对；②导出丢 `mode`（33% 条目）；③两个写者互相打架 | ①传索引 `i`；②导出 `state_modes`；③`mode=1` 不进 pins、由 `_listenerApplyFor` 写回解算值 | S828 put 实参 `v=0`→`v=7`；S830 put 213 次中正确值仅 1 次；S833 A 类 4/4 |

**② 验收数字（2026-11-09，`scripts/diag/verify_s832_relative.py`）**
```
A 相对语义     4/4 ✅  yuanchou_3/ZD1→1  nabulesi_2/touch_drag10→50
                        ankeleiqi_4/touch_drag9→10  beilaosenlin_2/dxbz4→1
B 绝对回归     1/2     ButtHeart1→0 ✅；→12 ❌ **非缺陷**（touch_idle11 与 idle
                        的曲线都驱动它 ⇒ §312「曲线驱动就让路」是设计行为，修前 put 也是 2 次）
C 阴性对照     ✅      不触发时 ZD1 停在 0（非无条件写死）
D 数据结构     ✅      59 行 state_modes 与 state_sets 键集完全一致；mode {1:83, 2:85}
```

**③ 全库 spec 通过率（如实口径，不接受合并成一个数）**
```
仅「原 80 条 known_unimplemented」子集（**唯一可用口径**，`.diag/s867_ku80.json`）：
```
PASS 29 / FAIL 0 / CONFOUNDED 36 / NO_DISCRIMINATION 15 / ERROR 0 / SKIP 0   （total 80）
pass_rate = **null**（闸门③：有 NO_DISCRIMINATION ⇒ 不输出合并百分比）

★ 判据有效的条目上 **FAIL = 0**（产品 0 缺陷）
★ 7 条原 FAIL 全部归入 NO_DISCRIMINATION（触发组曲线 nature=anim ⇒ 结构上不可判）
★ 6 条原 PASS 也同桶（假绿），故 PASS 从 35 降到 29
⚠️ 不输出 83.3%（旧 35/42，分母混进 13 条不可判 + 6 假绿 + 7 假红），
   也不输出 29/29=100%（只覆盖 judgeable 子集，且 36 条 CONFOUNDED 从未判别）
⚠️ 旧产物 s835(59.5) / s844(83.3) / s848(83.3) 的 pass_rate **全部作废**，勿引用
```

**耗时实测（替换旧的「~4s/条 ⇒ 2.7 小时」估算）**：
```
s844 = 1391.9s / 80 = **17.40 s/条**
s848 = 1327.7s / 80 = **16.60 s/条**
s867 =  764.4s / 80 = ** 9.56 s/条**（NO_DISCRIMINATION 在 nav 之前返回，省 15 次导航+模型加载）
⇒ 全库 2410 条：按 **s867 实测 9.56 s/条 = 6.4 小时**（当前代码口径）
⇒ 但 80 条只跨 21 个模型，全库跨 90 个 ⇒ 导航开销上升
⇒ **6.4 小时是下限，估计 8–9 小时**
⚠️ 先前用 s844 的 17.4 s/条外推得 11.6 小时，**已撤回**
```
  ⇒ 在跑完前不得再声称任何「全库通过率」
⚠️ S832 之后 A 类 4 条已转为 PASS，该子集真实数字需重跑才能更新（估 ~74%）
```

**④ 已排除的假设（下个会话不要重跑）**
```
❌ 「评估器窗口太短」—— `__l2SmoothCfg={on:false}`，平滑层未启用，smooth 不参与
❌ 「S829 是回归」—— S829 修的是传名不传索引，修完 v 从 0 变回正确值
❌ 「清空 actionStatePins 能证明因果」—— 清空后 `play()` 内部又写回 pins，A/B 结果相同
❌ 「state_sets 补 parameter 名」—— **用户明确否决**：游戏只执行它配置里写的东西，
   凭空补参数名 = 编造游戏没有的行为，违反「与游戏对齐」。此路永久封闭
```
