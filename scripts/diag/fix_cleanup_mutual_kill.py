#!/usr/bin/env python3
"""S766 修「清理动作互杀」：`AL_NO_PURGE` 开关 + wf16 串跑时禁用 probe_guard purge。

## 🔴 真凶确认（审核逐行读源码定位，我核实）
```
probe_guard.py L176-179（**无条件**路径）：
    if time.time() - t0 > timeout:
        print('[GUARD%s] ⚠️ Chrome 进程 %d 个仍 > %d，强制清理')
        purge_residual()
        return chrome_procs() <= cap

purge_residual 的匹配（L83）：
    Where-Object { $_.CommandLine -match '\\.diag' }
    ⇒ **命中所有 .diag profile 的 Chrome**，包括**正在跑的那一步**

## 触发链条
```
wf16 第 4 步 → interact_verify 子进程
  → 起 Chrome 前调 ensure_single → wait_chrome_free
  → 前序 3 步残留累积 ⇒ .diag Chrome > MAX_CHROME_PROCS(24)
  → 等 25 秒仍不降 ⇒ **超时无条件 purge_residual()**
  → 按 `[.]diag` 匹配 ⇒ 把**正在跑的 Chrome 也杀掉**
  → Stop-Process -Force = TerminateProcess ⇒ **退出码 -1** ✅ 完全对得上
```

## 为什么"单独跑 rc=0"
```
单独跑时 .diag Chrome < 24 ⇒ 不进 purge 分支 ⇒ 正常
串联时前序残留累积 ⇒ 触发 ⇒ 杀掉自己
```

## 修法（审核第 3 条：清理只留一个权威来源）
```
① `purge_residual` 加 `AL_NO_PURGE=1` 逃生开关（A/B 与应急）
② `wf16_regression.py` 跑子步骤时设 `AL_NO_PURGE=1`
   ⇒ 因为 wf16 **自己已有** `_reap_stale_chrome()`（每步前清）
   ⇒ 两层清理叠加 = 互杀 ⇒ 串跑时**只留 wf16 那一层**
③ 单独跑探针时行为不变（无 AL_NO_PURGE ⇒ purge 仍生效，防并发）
```
⚠️ 关键判据：**清理动作只能有一个权威来源**（审核原话）。
"""
import hashlib
import io
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
PG = os.path.join(ROOT, 'scripts', 'diag', 'probe_guard.py')
WF = os.path.join(ROOT, 'scripts', 'diag', 'wf16_regression.py')


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    # ① probe_guard：加 AL_NO_PURGE 开关
    b1 = md5(PG)
    t = io.open(PG, encoding='utf-8', newline='').read()
    if 'S766' in t:
        print('probe_guard 已 patched')
    else:
        nl = '\r\n' if '\r\n' in t else '\n'
        s = t.replace('\r\n', '\n')
        OLD = '''def purge_residual(timeout=12.0):
    """清掉 .diag profile 的残留 Chrome，等到归零。"""
    kill = ("$ErrorActionPreference='SilentlyContinue';"'''
        NEW = '''def purge_residual(timeout=12.0):
    """清掉 .diag profile 的残留 Chrome，等到归零。

    ## ═══ 🔴 S766 `AL_NO_PURGE=1` 逃生开关（清理只留一个权威来源）═══
    ```
    真凶（S766 确认，审核逐行读源码定位）：
      L176-179 是**无条件**路径：
        if time.time() - t0 > timeout:
            purge_residual()        ← 不看是谁在跑，直接按 `[.]diag` 全杀
      而本函数的匹配 `CommandLine -match '\\.diag'`
        ⇒ **命中所有 .diag profile 的 Chrome**，包括**正在跑的那一步**

    触发链条：
      wf16 第 4 步 → interact_verify → ensure_single → wait_chrome_free
      → 前序 3 步残留累积 ⇒ .diag Chrome > 24
      → 等 25 秒不降 ⇒ **超时无条件 purge**
      → 把正在跑的 Chrome 也杀掉 ⇒ Stop-Process = TerminateProcess
      ⇒ **退出码 -1** ✅
    ```
    ## 为什么"单独跑 rc=0"
    ```
    单独跑时 .dia Chrome < 24 ⇒ 不进 purge 分支 ⇒ 正常
    串联时前序残留累积 ⇒ 触发 ⇒ 杀掉自己
    ```
    ## 判据
    ```
    清理动作只能有**一个权威来源**：
      · 单独跑探针：probe_guard 的 purge 是唯一清理者 ⇒ 保持生效
      · wf16 串跑：wf16 自己每步前有 `_reap_stale_chrome()` ⇒ **必须关掉 purge**
        （两层叠加 = 互杀）
    ```
    """
    if os.environ.get('AL_NO_PURGE') == '1':
        # 逃生：不动任何进程（由调用方自己的清理层负责）
        return True
    kill = ("$ErrorActionPreference='SilentlyContinue';"'''
        if OLD in s:
            s = s.replace(OLD, NEW, 1)
            if 'import os' not in s.split('def ')[0]:
                s = s.replace('import subprocess', 'import os\nimport subprocess', 1)
            io.open(PG, 'w', encoding='utf-8', newline='').write(s.replace('\n', nl))
            print('  ✅ probe_guard 已加 AL_NO_PURGE（md5 %s -> %s）' % (b1, md5(PG)))
        else:
            print('  ⚠️ purge_residual 锚点未找到')

    # ② wf16：跑子步骤时设 AL_NO_PURGE=1
    b2 = md5(WF)
    t2 = io.open(WF, encoding='utf-8', newline='').read()
    if 'AL_NO_PURGE' in t2:
        print('wf16 已 patched')
    else:
        nl2 = '\r\n' if '\r\n' in t2 else '\n'
        s2 = t2.replace('\r\n', '\n')
        OLD2 = """        env = dict(os.environ, PYTHONIOENCODING='utf-8',
                   GALLERY_URL=url, GALLERY_BASE=base,
                   INTV_URL=os.environ.get('INTV_URL') or url)"""
        NEW2 = """        # ═══ 🔴 S766 串跑时禁用 probe_guard 的 purge（清理只留一个权威来源）═══
        # ## 真凶（S766 确认）
        # ```
        # probe_guard.py L176-179 是**无条件**路径：
        #   if time.time() - t0 > timeout: purge_residual()
        # 而 purge 按 `CommandLine -match '\\.diag'` 匹配
        # ⇒ **命中所有 .diag Chrome，包括正在跑的那一步**
        # 触发：wf16 第 4 步 → 前序残留累积 > 24 → 等 25s 不降 → 无条件 purge
        #      → 杀掉正在跑的 Chrome ⇒ Stop-Process = TerminateProcess ⇒ **rc=-1**
        # ```
        # ## 修法：wf16 自己已有 `_reap_stale_chrome()`（每步前清）
        # ⇒ 两层清理叠加 = 互杀 ⇒ 串跑时**关掉 probe_guard 那一层**
        env = dict(os.environ, PYTHONIOENCODING='utf-8',
                   GALLERY_URL=url, GALLERY_BASE=base,
                   AL_NO_PURGE='1',
                   INTV_URL=os.environ.get('INTV_URL') or url)"""
        if OLD2 in s2:
            s2 = s2.replace(OLD2, NEW2, 1)
            io.open(WF, 'w', encoding='utf-8', newline='').write(s2.replace('\n', nl2))
            print('  ✅ wf16 已设 AL_NO_PURGE（md5 %s -> %s）' % (b2, md5(WF)))
        else:
            print('  ⚠️ wf16 env 锚点未找到')
    return 0


if __name__ == '__main__':
    sys.exit(main())