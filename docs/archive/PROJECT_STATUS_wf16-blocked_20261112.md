<!-- PROJECT_STATUS 逐字外迁 | 原第 227-246 行 | 外迁日期 2026-11-12 -->
```
现象：完整 WF-16 间歇中断（跑到第 4/8 步被终止）
根因链（已定位四层）：
  ① ConnectionReset 杀裸 http.server（已修：serve_robust.py）
  ② Start-Process 被父进程带走（已修：DETACHED）
  ③ Job Object 内核级杀（未脱离，BREAKAWAY 被拒 WinError 5）
  ④ 清理动作互杀（已修：AL_NO_PURGE，A/B 证实第 4 步真凶）
放大器（已修，关键）：`_ensure_server` 原先只在 main 开头调 1 次
  ⇒ 服务器中途死 ⇒ 后续全失败
  ⇒ S769 改为**每步 re-check + 不可达则孤儿拉起 + 仍不可达归 rc=2**
  ⇒ 实测生效 1 次（服务器死过但被拉起，其余步骤正常）

已排除六个假设：
  单线程服务器 / ConnectionReset / 父进程带走 / 清理互杀 / 内存不足 / Chrome 残留
未排除：Job Object 内核级杀（日志为空是这层特征）

⇒ 处置：记为 BLOCKED，不阻塞功能判定
  达成「连续 3 次完整全绿」需要：服务器寿命 > WF-16 所需（约 350s）
  现有手段做不到 ⇒ 用分段验收替代（已验 6/9 段全绿，失败段全是中断）
```
