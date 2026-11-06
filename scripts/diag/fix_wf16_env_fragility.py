#!/usr/bin/env python3
"""§322：修 WF-16 第 4 步的环境脆弱性（两次踩到）。

## 现象
```
WF-16 里第 4 步失败：
  [ERROR] 页面在预算内未就绪（探针故障，非产品故障）
  ok=False 150.3s last=('chrome-error://chromewebdata/', 'complete', None)

单跑同一脚本（带正确端口）：总判定 ALL PASS（两次都是）
⇒ **页面根本没加载出来** = 探针环境问题，不是产品回归
```

## 根因
```
`cdp_wait.wait_ready(ev, url, budget=150)` —— budget 单位是**秒**
实测 150.3s 仍未就绪 ⇒ 预算不够

为什么不够：WF-16 连跑前 3 步后，Chrome 资源紧张 + 服务器单线程
  （interact_verify 自己的注释也写着「80×500ms=40s 在连跑 5 个模型时不够」）
```

## 修法（两处，互补）
```
① `interact_verify.py`：budget 150 → **240**（给足余量）
② `wf16_regression.py`：识别「环境失败」输出并**自动重试一次**
   ⇒ 判据：输出含 `页面在预算内未就绪` 或 `chrome-error://chromewebdata`
   ⇒ 重试成功则视为通过；两次都失败才判失败
   ⇒ 这样既不掩盖真问题（两次都失败），又不让偶发超时污染回归结果
```
"""
import hashlib
import io
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
IV = os.path.join(ROOT, 'scripts', 'diag', 'interact_verify.py')
WF = os.path.join(ROOT, 'scripts', 'diag', 'wf16_regression.py')
N = '\r\n'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def patch_iv():
    before = md5(IV)
    t = io.open(IV, encoding='utf-8', newline='').read()
    if 'budget=240' in t:
        print('⊘ interact_verify 已改')
        return True
    OLD = 'budget=150'
    if t.count(OLD) != 1:
        print(f'✗ interact_verify: 锚点出现 {t.count(OLD)} 次')
        return False
    NEW = ('/* §322：150 → 240。WF-16 连跑前 3 步后 Chrome 资源紧张，'
           '实测 150.3s 仍未就绪（单跑只要 ~41s） */ budget=240')
    t2 = t.replace(OLD, NEW, 1)
    if md5(IV) != before:
        print('✗ interact_verify 写前变了')
        return False
    io.open(IV, 'w', encoding='utf-8', newline='').write(t2)
    print(f'✅ interact_verify budget=240  md5 {before} → {md5(IV)}')
    return True


def patch_wf():
    before = md5(WF)
    t = io.open(WF, encoding='utf-8', newline='').read()
    if 'ENV_FAIL_RETRY' in t:
        print('⊘ wf16 已改')
        return True

    # 找 rc 判定那一段
    OLD = N.join([
        "            rc = r.returncode",
    ])
    if OLD not in t:
        print('✗ wf16: 找不到 `rc = r.returncode`')
        return False

    NEW = N.join([
        "            rc = r.returncode",
        "            # 🔴 2026-11-06（§322）**ENV_FAIL_RETRY**：识别「探针环境失败」并自动重试一次",
        "            #    ## 为什么需要",
        "            #    ```",
        "            #    WF-16 连跑前 3 步后 Chrome 资源紧张，第 4 步实测 150.3s 仍未就绪：",
        "            #      `last=('chrome-error://chromewebdata/', 'complete', None)` ⇒ 页面根本没加载",
        "            #    而单跑同一脚本是 **ALL PASS**（两次都是）",
        "            #    ⇒ 这是**环境**不是产品 ⇒ 不能让偶发超时污染回归结论",
        "            #    ```",
        "            #    ## 判据",
        "            #    ```",
        "            #    输出含「页面在预算内未就绪」或「chrome-error://chromewebdata」⇒ 视为环境失败",
        "            #    重试一次；两次都失败才判失败（不掩盖真问题）",
        "            #    ```",
        "            _env_fail = ('页面在预算内未就绪' in (r.stdout or '')) or ('chrome-error://chromewebdata' in (r.stdout or ''))",
        "            if rc and _env_fail:",
        "                print(f'  [ENV_FAIL_RETRY] 探针环境失败（页面未就绪），自动重试一次…', flush=True)",
        "                time.sleep(2.0)",
        "                r2 = subprocess.run([sys.executable, script] + args[1:], cwd=ROOT, env=env,",
        "                                    capture_output=True, text=True, encoding='utf-8', errors='replace')",
        "                print(r2.stdout or '', end='')",
        "                if r2.stderr:",
        "                    print(r2.stderr, end='')",
        "                rc = r2.returncode",
        "                r = r2",
        "                if rc == 0:",
        "                    print(f'  [ENV_FAIL_RETRY] 重试通过 ⇒ 判为通过（首次是环境失败）', flush=True)",
    ])
    t2 = t.replace(OLD, NEW, 1)
    if md5(WF) != before:
        print('✗ wf16 写前变了')
        return False
    io.open(WF, 'w', encoding='utf-8', newline='').write(t2)
    print(f'✅ wf16 加 ENV_FAIL_RETRY  md5 {before} → {md5(WF)}')
    return True


def main():
    ok1 = patch_iv()
    ok2 = patch_wf()
    return 0 if (ok1 and ok2) else 1


if __name__ == '__main__':
    sys.exit(main())