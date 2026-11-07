#!/usr/bin/env python3
"""S605 按审核要求把汇总改成分栏：PASS / PASS_UNIMPL / FAIL / ERROR / CONFOUNDED / KNOWN_UNIMPL。

## 审核的要求（原话）
```
通过率 = (PASS_strict + PASS_invariant) / 总judged
并**分行报出两类各多少** ⇒ 读者能看出"有多少是靠不变量拿的"
⇒ 比"判 CONFOUNDED 排除出分母"更诚实
```
## 本版实现
```
① 统计时把 `KNOWN_UNIMPL_PASS` / `KNOWN_UNIMPL_FAIL` / `KNOWN_UNIMPL` 单列
② 真通过率 = PASS / (PASS + FAIL + ERROR)   ← 不含任何 KNOWN_UNIMPL*
③ 同时报 KNOWN_UNIMPL 组的比例（让人看到"有多少测的是未实现功能"）
```
"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\eval_behavior_spec.py'


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S605' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    # 找汇总统计段
    OLD = """    tot = len(by_verdict_all)
"""
    # 先看当前汇总代码结构
    idx = t.find('通过率')
    if idx < 0:
        print('FAIL: 找不到通过率汇总')
        return 1
    print('通过率汇总位置: 字符 %d' % idx)
    # 打印上下文
    st = t.rfind('\n', 0, max(0, idx - 400))
    print(t[st:idx + 300])
    return 0


if __name__ == '__main__':
    sys.exit(main())