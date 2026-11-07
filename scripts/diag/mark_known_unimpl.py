#!/usr/bin/env python3
"""S604 按审核 P0：把 80 条 state_set 标 `KNOWN_UNIMPLEMENTED`，不计入通过率。

## 依据
```
`listener_data.change` 通道因 `execL` 缺陷从未写入（详见 PROJECT_STATUS 2.10.1）
⇒ 依赖该通道的规格测的是**不存在的功能**
⇒ 它们当前的 81% 通过率靠 `captureActionState` + 曲线，**不是靠功能本身**
⇒ 必须标 KNOWN_UNIMPLEMENTED，不计入通过率
```

## 实现
```
① 规格侧：给 80 条 state_set 加 `known_unimplemented: true` + `unimpl_reason`
② eval 侧：判定后若 spec 带该标记 ⇒ verdict 改写为 `KNOWN_UNIMPL`，
   并从通过率分母**排除**
③ 汇总分栏：PASS / PASS_UNIMPL / FAIL / ERROR / CONFOUNDED / KNOWN_UNIMPL
```
"""
import hashlib
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
SPEC = os.path.join(ROOT, 'docs', 'spec', 'behavior_spec_multi.json')
EVAL = os.path.join(ROOT, 'scripts', 'diag', 'eval_behavior_spec.py')

REASON = ('listener_data.change 通道当前不生效：`_listenerApplyFor` 内 '
          '`execL(tgt,v,prio)` 把 paramExec **对象**当函数调用 ⇒ TypeError '
          '⇒ 被 catch(e){} 静默吞掉 ⇒ n 恒 0 ⇒ 从未写入。'
          '详见 PROJECT_STATUS 2.10.1')


def patch_spec():
    d = json.load(open(SPEC, encoding='utf-8'))
    sp = d.get('specs') or []
    n = 0
    for s in sp:
        if s.get('type') == 'state_set':
            s['known_unimplemented'] = True
            s['unimpl_reason'] = REASON
            n += 1
    if n == 0:
        print('spec: 无 state_set 可标')
        return 0
    io.open(SPEC, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(d, ensure_ascii=False, indent=1))
    print('spec: 已标 %d 条 state_set 为 known_unimplemented' % n)
    return n


def patch_eval():
    text = io.open(EVAL, encoding='utf-8', newline='').read()
    if 'S604' in text:
        print('eval: 已存在')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    OLD = """            r.update(pref)
            results.append(r)"""
    NEW = """            # ═══ 🔴 S604 依赖「未实现功能」的规格 ⇒ 标 KNOWN_UNIMPL，不进通过率 ═══
            # ## 为什么
            # ```
            # `listener_data.change` 通道因 `execL` 缺陷从未写入（详见 PROJECT_STATUS 2.10.1）
            # ⇒ 依赖它的规格测的是**不存在的功能**
            # ⇒ 它们即使"通过"也是靠 captureActionState + 曲线，不是靠功能本身
            # ⇒ 必须单列，否则通过率会让人误以为功能正常
            # ```
            if s.get('known_unimplemented'):
                r['known_unimpl'] = True
                r['unimpl_reason'] = s.get('unimpl_reason')
                if r.get('verdict') == 'PASS':
                    r['verdict_orig'] = 'PASS'
                    r['verdict'] = 'KNOWN_UNIMPL_PASS'
                elif r.get('verdict') == 'FAIL':
                    r['verdict_orig'] = 'FAIL'
                    r['verdict'] = 'KNOWN_UNIMPL_FAIL'
                else:
                    r['verdict_orig'] = r.get('verdict')
                    r['verdict'] = 'KNOWN_UNIMPL'
            r.update(pref)
            results.append(r)"""

    if OLD not in t:
        print('eval: FAIL anchor 未找到')
        return 1
    t = t.replace(OLD, NEW, 1)

    if 'known_unimplemented' not in t.split('results.append')[0]:
        pass
    io.open(EVAL, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('eval: 已加 KNOWN_UNIMPL 改写')
    return 0


def main():
    patch_spec()
    patch_eval()
    return 0


if __name__ == '__main__':
    sys.exit(main())