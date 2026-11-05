#!/usr/bin/env python3
"""共用断言库：让验收脚本**能真的失败**。

## 为什么要有这个（审计的核心批评）
```
本项目 8 个 commit 的验收脚本里，只有 1 个会真的失败。
其余全部是「print(期望值) + 无条件 return 0」
⇒ 它们不是闸门，是「打印给分析师看」
⇒ 这是「完成度被系统性高估」的根因
```

## 三条硬规则（本库强制）
```
① 每个判据必须有**明确的通过条件**（不是"打印出来让人看"）
② 阴性对照必须有**区分力**：
   判据要设计成「实现全错时，阳性红、阴性也红」的形态，
   而不是「阴性天然为真」（例：不注入时计数必然不增 ⇒ 那个阴性没有意义）
③ 任一判据失败 ⇒ 进程退出码非 0 ⇒ WF-16 能感知
```

## 用法
```python
from assertkit import Assert

a = Assert('verify_xxx')
a.check('opacity 从 0 升到 >0.5', before=0, after=1.0,
        ok=after > 0.5)
a.check_not('动作名不许混进 pins', leaked=[], ok=len(leaked)==0)
a.finish()          # 有失败 ⇒ sys.exit(1)，并打印失败清单
```
"""
import json
import sys

sys.stdout.reconfigure(encoding='utf-8')


class Assert:
    def __init__(self, name, strict=True):
        self.name = name
        self.strict = strict
        self.rows = []

    def _add(self, expect, detail, ok):
        self.rows.append({'expect': expect, 'detail': detail, 'ok': bool(ok)})
        mark = '✅' if ok else '❌'
        d = detail if isinstance(detail, str) else json.dumps(detail, ensure_ascii=False)
        print(f'  {mark} {expect}')
        if d:
            print(f'       {d[:220]}')
        return bool(ok)

    def check(self, expect, detail='', ok=False):
        """正判据：ok 为真才通过。注意**默认 False** —— 忘记赋值就会红，不会假绿。"""
        return self._add(expect, detail, ok)

    def check_not(self, expect, detail='', ok=False):
        """负判据（"不许出现"）：语义同 check，但命名上提醒是反向断言。"""
        return self._add(expect, detail, ok)

    def eq(self, expect, actual, want, detail=''):
        ok = actual == want
        return self._add(expect, f'实际={actual!r}  期望={want!r}  {detail}', ok)

    def gt(self, expect, actual, floor, detail=''):
        ok = (actual is not None) and (actual > floor)
        return self._add(expect, f'实际={actual!r}  须 > {floor}  {detail}', ok)

    def finish(self):
        total = len(self.rows)
        passed = sum(1 for r in self.rows if r['ok'])
        failed = [r for r in self.rows if not r['ok']]
        print()
        print('=' * 92)
        if failed:
            print(f'❌ [{self.name}] 失败 {len(failed)}/{total}')
            for r in failed:
                print(f'   · {r["expect"]}')
            print('=' * 92)
            if self.strict:
                sys.exit(1)
            return False
        print(f'✅ [{self.name}] 全部 {total} 条判据通过')
        print('=' * 92)
        return True


def self_test():
    """自测：证明本库**能失败**（否则它自己就是假闸门）。"""
    print('=' * 92)
    print('assertkit 自测')
    print('=' * 92)

    a = Assert('self-test-positive', strict=False)
    a.check('这条会通过', 'ok=True', ok=True)
    r1 = a.finish()

    b = Assert('self-test-negative', strict=False)
    b.check('这条**必须**失败（默认 ok=False）', '', )
    r2 = b.finish()

    print()
    print('判读：')
    print(f'  阳性组返回 {r1}  （期望 True）')
    print(f'  阴性组返回 {r2}  （**期望 False**）')
    ok = (r1 is True) and (r2 is False)
    print(f'  ⇒ {"✅ 本库能失败，不是假闸门" if ok else "❌ 本库永远是绿的，不能用"}')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(self_test())
