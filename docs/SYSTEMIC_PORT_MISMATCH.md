# 系统性端口错配：310 个探针默认 8778，但服务在 8777（2026-12-10）

> 复现：`py -3 scripts/diag/audit_probe_ports.py`

## 决定性证据

```
Get-NetTCPConnection：只有 8777 在监听，8778 无服务
实测 GET http://127.0.0.1:8778/gallery_v2/index.html → 失败
实测 GET http://127.0.0.1:8777/gallery_v2/index.html → 200

verify_stopdrag.py 从 8778 改成 8777 后立刻：
  __l2play: undefined → function
  __l2Rows total: 0 → 30
```

## 系统性影响

```
scripts/diag 下 310 个探针写死默认端口 8778
⇒ 它们连接的页面不是当前 gallery（8778 无服务，或连到某个旧服务）
⇒ 历史上大量"探针报出口 undefined / total=0 / 测试失败"可能是这个原因

⚠️ 但要区分：部分 8778 可能不是 gallery 端口（比如 CDP 端口、别的工具端口）
   —— 已开 audit-port-migration 审核批量修改方案
```

## 对本会话多次误判的解释力

```
我连续猜错 N 次的原因之一：
  用连错端口的探针测页面 ⇒ 读到旧的/错误的页面 ⇒ 出口 undefined
  ⇒ 我据此推断"模块加载失败/提前return/定义域没进"等，全是空中楼阁

教训升级版（覆盖之前所有）：
  诊断"功能坏了"之前，先确认：
    ① 服务端口对不对（8777 vs 8778）
    ② 页面就绪时机（T0 vs T1，等 __l2play）
    ③ 判据读的是载荷还是状态标签
  三条任一没确认，结论都可能是假的
```

## 下一步

```
等 audit-port-migration 判断哪些 8778 该改、怎么改（环境变量/集中配置）
不自行批量替换 310 个文件（需审核签字）
```

技能: 无新增（端口错配是环境事实，写入本文件；待审核后考虑提炼为技能）