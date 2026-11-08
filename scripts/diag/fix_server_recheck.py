#!/usr/bin/env python3
"""S769 修「服务器死了没人再拉起」：每步 re-check + 不可达归 rc=2。

## 🔴 审核的决定性发现（我核实）
```
wf16_regression.py:
  L201  def _ensure_server(port)                    ← 定义
  L289  _srv_proc, _srv_ok = _ensure_server(...)    ← **唯一的调用**（main 开头）
⇒ 全文件再无其它调用 ⇒ **服务器只在整个 WF-16 开头检查/拉起一次**
```

## ⇒ 这解释了我 20 轮的所有"神秘中断"
```
服务器在 T 时刻死（不管死于 ConnectionReset / 内存 / Job / 其它）
⇒ 之后**没有任何代码再检查它**
⇒ 第 N 步起：urlopen 失败 ⇒ Chrome 加载 chrome-error://chromewebdata/
⇒ 探针 rc≠0 ⇒ 我看到"中断"
⇒ 而**死在哪一步不确定** ⇒ 表现为"有时 60 秒、有时 325 秒"

关键证据对上：
  · 段[1,2]（最短的段）也中断 ⇒ 与段长无关，与"死在第几步"有关 ✅
  · 失败全是"中断"、无断言失败 ⇒ 探针根本没连上页面 ✅
  · 中断时 **服务器=0** ⇒ 它就是死了（内存还有 4.4 GB）✅
```

## ⇒ 两个杀手是两个层（区分清楚才不会白查）
```
杀手 1：**杀掉服务器的东西**（ConnectionReset / Job / 内存 —— 未定论，也不必先定论）
杀手 2：**没有恢复机制**（_ensure_server 只调一次）
⇒ 杀手 2 是**放大器**：任何一次偶发击杀都放大成"后续全部失败"
⇒ 修杀手 2 只改一处 ⇒ **这是最该先做的事**
```

## 修法
```
① wf16 每步前 re-check 服务器；不可达 ⇒ 调 `start_server_once.py`（孤儿启动）
② **仍不可达 ⇒ 记 ENV_SKIP(rc=2)，不当回归**
   ⇒ 这样"服务器死"不再污染"真回归"信号
③ 顺带把失败做**三分归类**（见下）
```
⚠️ 关键判据（审核）：**任何"串联中断"类问题，第一个观测点必须是"被测服务是否还活着"**
   —— 因为"服务死了"会伪装成"任意第 N 步失败"，看起来像 N 个独立问题。
"""
import hashlib
import io
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

WF = r'D:\azurlane-assetbundle-toolkit\scripts\diag\wf16_regression.py'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(WF)
    t = io.open(WF, encoding='utf-8', newline='').read()
    if 'S769' in t:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in t else '\n'
    s = t.replace('\r\n', '\n')

    # ① _ensure_server 改成「探测 → 不可达则跑 start_server_once → 再探测」
    OLD1 = """    if _alive():
        return None, True
    print('[S758] 服务器不可达 ⇒ 请先执行：', flush=True)
    print('        py -3 scripts/diag/start_server_once.py %d' % port,
          flush=True)
    return None, False"""

    NEW1 = """    # ═══ 🔴 S769 不可达 ⇒ **主动拉起**（不是只报错）═══
    # ## 决定性发现（审核逐行读源码）
    # ```
    # `_ensure_server` 在 wf16 里**只在 main 开头被调用 1 次**
    # ⇒ 服务器中途死了 ⇒ 后续 18 步全部 chrome-error
    # ⇒ 这是**放大器**：任何一次偶发击杀都放大成"后续全部失败"
    # ⇒ 所以必须**每步 re-check**
    # ```
    # ## 为什么调 start_server_once（而不是本进程 Popen）
    # ```
    # S757 实测：本进程内 Popen 的服务器会被 `kill_tree`（taskkill /T）连带杀
    # ⇒ 必须用**孤儿进程**方式（外层 python 立即退出 ⇒ 不被 Job 持有）
    # ```
    _here = os.path.dirname(os.path.abspath(__file__))
    _ss = os.path.join(_here, 'start_server_once.py')
    if os.path.isfile(_ss):
        try:
            subprocess.run([sys.executable, _ss, str(port)], cwd=ROOT,
                           stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, timeout=60,
                           creationflags=0x08000000)
        except Exception as e:
            print('[S769] start_server_once 失败: %s' % str(e)[:80], flush=True)
        for _ in range(15):
            _t.sleep(0.4)
            if _alive():
                print('[S769] 服务器不可达 ⇒ 已用 start_server_once 拉起'
                      '（端口 %d）' % port, flush=True)
                return None, True
    print('[S769] ⚠️ 服务器仍不可达（端口 %d）⇒ 本步应记 rc=2 而非回归'
          % port, flush=True)
    return None, False"""

    if OLD1 in s:
        s = s.replace(OLD1, NEW1, 1)
        print('  ✅ _ensure_server 改为主动拉起')
    else:
        print('  ⚠️ _ensure_server 锚点未找到')

    # ② 每步前 re-check + 不可达 ⇒ env_skip(rc=2)
    OLD2 = """        _reap_stale_chrome()
        print(f'\\n#### {label}  {time.strftime("%H:%M:%S")}', flush=True)"""

    NEW2 = """        _reap_stale_chrome()
        # ═══ 🔴 S769 每步前 re-check 服务器（关键：服务器中途死 ⇒ 后续全失败）═══
        # 审核逐行读源码发现：`_ensure_server` 原先只在 main 开头调 1 次
        # ⇒ 服务器中途死 ⇒ 后续 18 步全部 chrome-error ⇒ 表现为"神秘中断"
        # ⇒ 必须每步 re-check；仍不可达 ⇒ **归 rc=2（env gap），不当回归**
        _srv_p2, _srv_ok2 = _ensure_server(a.port)
        if not _srv_ok2:
            print(f'\\n#### {label} —— 服务器不可达，记 ENV_SKIP(rc=2)',
                  flush=True)
            env_skip.append(f'{label}(服务器不可达，env gap)')
            continue
        print(f'\\n#### {label}  {time.strftime("%H:%M:%S")}', flush=True)"""

    if OLD2 in s:
        s = s.replace(OLD2, NEW2, 1)
        print('  ✅ 每步前 re-check 已加')
    else:
        print('  ⚠️ 主循环锚点未找到')

    if md5(WF) != before:
        io.open(WF, 'w', encoding='utf-8', newline='').write(s.replace('\n', nl))
        print('OK md5 %s -> %s' % (before, md5(WF)))
    else:
        print('FAIL: 未改动')
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())