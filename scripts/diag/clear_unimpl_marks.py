#!/usr/bin/env python3
"""S822 去掉 80 条 `known_unimplemented` 标记，**保留溯源**（审核 Q1 判 (b) 的步骤 2）。

## 为什么去标记
```
80 条的 unimpl_reason 统一是：
  「listener_data.change 通道当前不生效：_listenerApplyFor 内 execL(tgt,v,prio)
    把 paramExec **对象**当函数调用 ⇒ TypeError ⇒ 被 catch(e){} 静默吞掉 ⇒ n 恒 0」
⇒ 本轮 S810-S815 把这一机制修好了（四层缺陷全修）
  · verify_change_channel.py 三条真断言通过（含两条阴性对照）
  · B-STATESET-034@anninvwang_2 FAIL → PASS
⇒ **该标记已变成掩盖** ⇒ 必须去掉，让它们重新进分母
```

## 为什么**保留溯源**（审核理由，我采纳）
```
若直接 del s['known_unimplemented']：
  将来某条又 FAIL ⇒ **分不清是"回归"还是"本来就不行"**
⇒ 改成：
  s['was_known_unimplemented'] = {
     'until':            '<本轮 commit>',
     'reason_at_time':   <原 unimpl_reason>,
     'cleared_because':  'change 通道已修（S810-S815 四层缺陷全修，verify_change_channel 3/3 通过）'
  }
  del s['known_unimplemented']; del s['unimpl_reason']
```

## 判据（本步自测）
```
① 去标记的必须**恰好 80 条**（不多不少）
② 每条的 uid 必须存在（用 S821 的 uid 指认，不再用重复的 id）
③ 每条必须带 was_known_unimplemented 且三个字段齐全
④ 写盘前核对：原 80 条 uid 集合 == 新带溯源字段的 uid 集合
```
"""
import hashlib
import io
import json
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
SPEC = os.path.join(ROOT, 'docs', 'spec', 'behavior_spec_multi.json')

CLEARED_BECAUSE = ('change 通道已修（S810-S815 四层缺陷全修：execL.put / state_sets norm 比较 / '
                   '通道1移出 idleSet / state_set 观测时机；verify_change_channel 3/3 通过）')


def git_head():
    try:
        r = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=ROOT,
                           capture_output=True, text=True, timeout=20,
                           creationflags=0x08000000)
        return (r.stdout or '').strip() or 'UNKNOWN'
    except Exception:
        return 'UNKNOWN'


def main():
    before = hashlib.md5(open(SPEC, 'rb').read()).hexdigest()
    d = json.load(open(SPEC, encoding='utf-8'))
    is_list = isinstance(d, list)
    specs = d if is_list else (d.get('specs') or d.get('items') or [])
    print('源: %s  总 %d 条' % (os.path.basename(SPEC), len(specs)))

    ku = [s for s in specs if isinstance(s, dict) and s.get('known_unimplemented')]
    print('  待去标记: **%d** 条' % len(ku))
    if len(ku) != 80:
        print('  ⚠️ 不是 80 条（实际 %d）⇒ 仍按实际处理，但请核对该数' % len(ku))

    # ① 前置：每条必须有 uid
    no_uid = [s for s in ku if not s.get('uid')]
    if no_uid:
        print('  ❌ %d 条缺 uid（S821 未生效）⇒ 拒绝继续' % len(no_uid))
        return 1
    ku_uids_before = sorted(s['uid'] for s in ku)
    print('  其中带 uid: %d/%d ✅' % (len(ku) - len(no_uid), len(ku)))

    head = git_head()
    n = 0
    for s in ku:
        s['was_known_unimplemented'] = {
            'until': head,
            'reason_at_time': str(s.get('unimpl_reason') or ''),
            'cleared_because': CLEARED_BECAUSE,
        }
        s.pop('known_unimplemented', None)
        s.pop('unimpl_reason', None)
        n += 1
    print('  已去标记 + 保留溯源: %d 条（until=%s）' % (n, head))

    # ② 自测：新带溯源字段的 uid 集合必须与原 80 条一致
    after_ku = [s for s in specs
                if isinstance(s, dict) and s.get('was_known_unimplemented')]
    ku_uids_after = sorted(s['uid'] for s in after_ku)
    if ku_uids_before != ku_uids_after:
        print('  ❌ uid 集合不一致 ⇒ 拒绝写盘')
        print('     before %d / after %d' % (len(ku_uids_before), len(ku_uids_after)))
        return 1
    print('  ✅ 自测：溯源 uid 集合与原 80 条完全一致')

    # ③ 自测：不应再有 known_unimplemented
    left = [s for s in specs if isinstance(s, dict) and s.get('known_unimplemented')]
    if left:
        print('  ❌ 仍残留 %d 条 known_unimplemented ⇒ 拒绝写盘' % len(left))
        return 1
    print('  ✅ 自测：known_unimplemented 已清零')

    # ④ 自测：三个字段齐全
    bad = [s for s in after_ku
           if not all(k in s['was_known_unimplemented']
                      for k in ('until', 'reason_at_time', 'cleared_because'))]
    if bad:
        print('  ❌ %d 条溯源字段不全 ⇒ 拒绝写盘' % len(bad))
        return 1
    print('  ✅ 自测：溯源三字段齐全（until / reason_at_time / cleared_because）')

    if hashlib.md5(open(SPEC, 'rb').read()).hexdigest() != before:
        print('  ❌ 并发修改 ⇒ 放弃')
        return 2
    payload = specs if is_list else d
    if not is_list:
        if 'specs' in d:
            d['specs'] = specs
        elif 'items' in d:
            d['items'] = specs
        payload = d
    json.dump(payload, open(SPEC, 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('  ✅ 已写 %s' % os.path.basename(SPEC))

    # ⑤ 打印受影响模型清单（用 uid，可指认）
    print('')
    print('  受影响 uid（前 12）:')
    for u in ku_uids_after[:12]:
        print('    %s' % u)
    print('    …… 共 %d 条' % len(ku_uids_after))
    return 0


if __name__ == '__main__':
    sys.exit(main())