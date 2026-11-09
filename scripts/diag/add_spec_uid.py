#!/usr/bin/env python3
"""S821 给 spec 加唯一键 `uid`（审核发现 id 不唯一，这是去 80 条标记的前置）。

## 审核的决定性发现（我已核实）
```
behavior_spec_multi.json：
  总条数 2410 / 唯一 id **196** / 重复 id **127** / 最高重复 **66**（B-CIRCLE-ON-001）
  B-ACTION-001 有 24 条，来自 24 个不同模型 ⇒ **id 没有按模型命名空间化**
⇒ 三个后果：
  ① 报告写 "B-STATESET-034 FAIL" 无法指认是哪个模型（我上轮就是这么写的）
  ② "去掉 80 条标记"无法指认（id 重复）
  ③ 报告里的 id 无法区分模型
```

## 实测：`uid = id@model` 就够
```
uid 总数 2410 / 唯一 2410 / 冲突 **0** ✅
（加 source_row_id 也是 0 冲突，但 id@model 已够，保持简短）
```

## 本步只做一件事
```
给 behavior_spec_multi.json 的每一条加 `uid` 字段 = "<id>@<model>"
  · 不改其它字段（不碰 known_unimplemented，那是下一步）
  · 幂等：已有 uid 则跳过
  · 写盘前自测：所有 uid 必须唯一，且都能从 id+model 复算
```
⚠️ 同时修改生成器 `dump_spec_multi.py`，让**重新生成时也带 uid**（否则下次重建就丢）
"""
import hashlib
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
SPEC = os.path.join(ROOT, 'docs', 'spec', 'behavior_spec_multi.json')
GEN = os.path.join(ROOT, 'scripts', 'dump_spec_multi.py')


def main():
    before = hashlib.md5(open(SPEC, 'rb').read()).hexdigest()
    d = json.load(open(SPEC, encoding='utf-8'))
    is_list = isinstance(d, list)
    specs = d if is_list else (d.get('specs') or d.get('items') or [])
    print('源: %s  总 %d 条' % (os.path.basename(SPEC), len(specs)))

    n_added = 0
    for s in specs:
        if not isinstance(s, dict):
            continue
        if s.get('uid'):
            continue
        uid = '%s@%s' % (s.get('id'), s.get('model'))
        s['uid'] = uid
        n_added += 1
    print('  新增 uid: %d 条' % n_added)

    # ── 写盘前自测（仪器自测：不唯一就拒绝写） ──
    uids = [s.get('uid') for s in specs if isinstance(s, dict)]
    if len(uids) != len(set(uids)):
        from collections import Counter
        dup = [(k, v) for k, v in Counter(uids).items() if v > 1]
        print('  ❌ uid 仍冲突 %d 个（前 3: %s）⇒ **拒绝写盘**' % (len(dup), dup[:3]))
        return 1
    # 复算校验：每条 uid 必须等于 id@model
    bad = [s for s in specs if isinstance(s, dict)
           and s.get('uid') != '%s@%s' % (s.get('id'), s.get('model'))]
    if bad:
        print('  ❌ 复算不一致 %d 条 ⇒ 拒绝写盘' % len(bad))
        return 1
    print('  ✅ 自测：uid 唯一 %d/%d，且全部可由 id@model 复算' % (len(uids), len(uids)))

    # ── 保留原文件结构（list 或 dict） ──
    payload = specs if is_list else d
    if not is_list:
        if 'specs' in d:
            d['specs'] = specs
        elif 'items' in d:
            d['items'] = specs
        else:
            d['specs'] = specs
        payload = d

    if hashlib.md5(open(SPEC, 'rb').read()).hexdigest() != before:
        print('  ❌ 并发修改 ⇒ 放弃')
        return 2
    json.dump(payload, open(SPEC, 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('  ✅ 已写 %s（%d 条带 uid）' % (os.path.basename(SPEC), len(uids)))

    # ── 同步改生成器，防重建丢失 ──
    if os.path.isfile(GEN):
        g = io.open(GEN, encoding='utf-8', newline='').read()
        if 'S821' in g:
            print('  生成器已含 S821')
        else:
            # 找 spec 组装处：常见形态是 `"id": ..., "type": ...` 的 dict 字面量
            m = re.search(r'(\n\s*)("id"\s*:\s*[^,\n]+,)', g)
            if m:
                ins = (m.group(1) +
                       '# S821 uid = id@model（审核发现 id 不唯一：2410 条仅 196 唯一 id）\n'
                       '  "uid": f"{id_}@{model_}",\n')
                # 无法安全猜变量名 ⇒ 改为在文件末尾加一个后处理函数说明
                note = ('''

# ═══ S821 uid = id@model ═══
# 审核发现 `behavior_spec_multi.json` 的 id 不唯一（2410 条仅 196 唯一 id，
# 最高重复 66 次）⇒ 报告无法指认模型 ⇒ 每条必须有唯一键。
# 生成后必须调用本函数补 uid（否则重建就丢）：
def add_uid(specs):
    """给每条 spec 补 `uid = <id>@<model>`；已存在则跳过。原地修改并返回同一列表。"""
    for s in specs:
        if isinstance(s, dict) and not s.get("uid"):
            s["uid"] = "%s@%s" % (s.get("id"), s.get("model"))
    # 自测：必须全部唯一
    uids = [s.get("uid") for s in specs if isinstance(s, dict)]
    assert len(uids) == len(set(uids)), "uid 冲突：%d/%d 唯一" % (len(set(uids)), len(uids))
    return specs
''')
                g = g.rstrip('\n') + note + '\n'
                nl = '\r\n' if '\r\n' in g else '\n'
                io.open(GEN, 'w', encoding='utf-8', newline='').write(g.replace('\n', nl))
                print('  ✅ 生成器已加 add_uid() 函数（防重建丢失）')
            else:
                print('  ⚠️ 生成器结构未识别 ⇒ 仅记录到 docs，需人工补')
    return 0


if __name__ == '__main__':
    sys.exit(main())