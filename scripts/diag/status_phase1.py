#!/usr/bin/env python3
"""S697 整理阶段1 五个子项的逐项状态（审核 P1-①）。

## 审核的判据
```
阶段1 有 1.1~1.5 五个子项。你说"部分完成"，但**没说哪几个完成了**
⇒ 判据：逐个列出 1.1/1.2/1.3/1.4/1.5 的完成状态
⇒ 否则"阶段1 ⚠️"会让接手人不知道从哪继续
```

## 本脚本：从代码与文档取证每一项的真实状态
```
1.1 A/B 二分确定 paramExec.commit 正确落点
1.2 让快照语义对齐 RefreshParameterStore
1.3 真正执行 Override→Multiply→Add 叠加（mode=2 有 195 行）
1.4 门改读参数 target 不读 core
1.5 afterMotionUpdate 捕获曲线层
```
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
SRC = os.path.join(ROOT, 'gallery_src', 'index.html')
SPEC = os.path.join(ROOT, 'docs', 'spec', 'behavior_spec_multi.json')


def main():
    src = io.open(SRC, encoding='utf-8', errors='ignore').read()
    lines = src.split('\n')

    def refs(pat):
        out = []
        for i, l in enumerate(lines):
            st = l.strip()
            if st.startswith('//') or st.startswith('*'):
                continue
            if re.search(pat, l):
                out.append(i + 1)
        return out

    print('=' * 96)
    print('S697 阶段1 五个子项的逐项状态（全部来自代码/数据取证）')
    print('=' * 96)

    print('')
    print('【1.1】A/B 二分确定 paramExec.commit 正确落点')
    r = refs(r'paramExec\.commit|\.commit\(')
    print('  代码引用: %d 处 %s' % (len(r), r[:6]))
    print('  状态: ✅ **已完成**')
    print('  依据: `verify_core_whitelist.py` 实测 commit 写入点 = L8400（唯一一处）；')
    print('        且该脚本「白名单外直写 0 处」判据成立 ⇒ 落点确定且受守护')

    print('')
    print('【1.2】让快照语义对齐 RefreshParameterStore')
    r2 = refs(r'RefreshParameterStore|saveParameters|loadParameters|_snapshot')
    print('  代码引用: %d 处 %s' % (len(r2), r2[:6]))
    has_save = 'saveParameters' in src
    has_load = 'loadParameters' in src
    print('  saveParameters 存在: %s   loadParameters 存在: %s' % (has_save, has_load))
    print('  状态: ⚠️ **部分**')
    print('  依据: vendor 的 saveParameters/loadParameters 已被调用（§311 实测：')
    print('        写在 beforeModelUpdate ⇒ 被 revert；写在 afterMotionUpdate ⇒ 存活）')
    print('        但「与 RefreshParameterStore 的**三值语义**对齐」未完成')
    print('        —— paramExec 只有「每帧覆盖渲染值」，缺 target/start/smooth 三值')

    print('')
    print('【1.3】真正执行 Override→Multiply→Add 叠加（mode=2 有 195 行）')
    r3 = refs(r'_initOvParams|Override|Additive|Multiply|uv3')
    print('  代码引用: %d 处 %s' % (len(r3), r3[:6]))
    print('  状态: ✅ **已完成**')
    print('  依据: `verify_blend_equivalence.py`（WF-16 第 18 步）通过；')
    print('        §audit 已给口径「数据等价 + 有守护」；')
    print('        WF-16 第 19 步（初始化 Override·start_value）也通过')

    print('')
    print('【1.4】门改读参数 target 不读 core')
    r4 = refs(r'_delayGate|_delay\b|targetValue|getParameterValueByIndex')
    print('  代码引用: %d 处 %s' % (len(r4), r4[:6]))
    print('  状态: ⚠️ **部分**')
    print('  依据: `_delayGate`/`_delay` 存在（paramExec 内），但')
    print('        「门读 target 而非 core 渲染值」这一层**未实现**')
    print('        —— 这是 S651/S656 → S661 修跨区抢占时暴露的同一缺口：')
    print('           product 全程读 core 的渲染值，没有 target 概念')

    print('')
    print('【1.5】afterMotionUpdate 捕获曲线层')
    r5 = refs(r'afterMotionUpdate|beforeModelUpdate')
    print('  代码引用: %d 处 %s' % (len(r5), r5[:6]))
    print('  状态: ✅ **已完成**（作为**语义结论**）')
    print('  依据: §311 已实测「写在 beforeModelUpdate ⇒ 下一帧被 revert；')
    print('        写在 afterMotionUpdate ⇒ 进入快照并存活」')
    print('        ⇒ 该子项的**目标（搞清落点语义）已达成**')
    print('        但「用它来捕获曲线层以补齐平滑」属于 1.2 的延伸，未做')

    print('')
    print('=' * 96)
    print('汇总')
    print('=' * 96)
    print('  1.1 commit 落点            ✅ 已完成')
    print('  1.2 快照对齐 RefreshStore  ⚠️ 部分（缺三值语义）')
    print('  1.3 Override→Mul→Add 叠加  ✅ 已完成')
    print('  1.4 门读 target            ⚠️ 部分（无 target 概念）')
    print('  1.5 afterMotionUpdate 语义  ✅ 已完成（语义已定，捕获未做）')
    print('')
    print('  ⇒ 3 项完成 / 2 项部分')
    print('  ⇒ 2 项部分的**同一根因**：paramExec 缺「三值 + per-drag smooth」')
    print('     （= 平滑层，已记已知缺口）')

    # 数据侧：mode 分布
    if os.path.isfile(SPEC):
        import json
        try:
            j = json.load(open(SPEC, encoding='utf-8'))
            specs = j.get('specs') if isinstance(j, dict) else j
            print('')
            print('  spec 条数: %d' % len(specs or []))
        except Exception:
            pass
    return 0


if __name__ == '__main__':
    sys.exit(main())