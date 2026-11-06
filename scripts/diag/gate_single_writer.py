#!/usr/bin/env python3
"""阶段 2「封 core」的**最小可行形态**：构建期闸门 —— 不许新增直写者。

## 为什么不做运行时 throw（本轮实测的结论）
```
方案 A：把 6 个直写点全部收编成 paramExec.put
  ⇒ 实测失败（§318）：put 在 beforeModelUpdate 入队，commit 在 afterMotionUpdate
    ⇒ 值晚一帧 ⇒ 视线跟随幅度 25.21 → 8.403（只剩 1/3）
  ⇒ 而且现有 6 个直写点各有明确职责：
      口型（引擎级独立通道）/ 反应跟随 / 视线跟随 / 参数面板 / 诊断开关
  ⇒ **强行收编代价高于收益**

方案 B（本闸门）：现有直写点保留但要登记；**新增直写点必须显式加白名单**
  ⇒ 拦住"下一轮顺手加写者"，这是慢性病的根源
  ⇒ 零行为改动 ⇒ 零回归风险
```

## 判据（必须能失败）
```
① 统计剥注释后 `core.setParameterValueBy*` 的调用点
② 对每个调用点，向上找最近的"归属标签"（函数名 / 出口名 / 相关注释关键词）
③ 标签必须在 ALLOWED 里
④ 不在 ⇒ 红，并打印新调用点的行号与上下文
⑤ **自测**：故意插一个假调用点 ⇒ 必须变红
```
"""
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
P = os.path.join(ROOT, 'gallery_src', 'index.html')

# ── 允许的直写者（按"归属标签"识别，不按行号，避免行号漂移）──
ALLOWED = {
    'paramExec.commit': '唯一合法写入口（commit 里的 core.setParameterValueById(pid, v)）',
    '_lookWrite': '视线/跟随分派器（§318 统一入口，内部可选直写）',
    'voiceMouth': '口型通道（引擎级，真源也是独立路径）',
    'ParamMouth': '口型参数名（同上）',
    '_pinT': '姿势基线钉值（仅诊断/基线）',
    '_frz': 'Hand 冻结诊断（?frz 开关）',
    '_reactTw': '反应过渡（react_pos）',
    'grab': '参数面板滑块（用户手动调参）',
    'saved': '参数面板"恢复"（用户手动）',
    'pins': '装扮 pin 直写（§318 待收编，先登记）',
    'circleDrag': '圆盘拖动（circle 型互动区）',
    'split': '分屏线拖动',
    'look': '视线跟随（旧路径，§318 已抽成 _lookWrite）',
}

# 已知的历史直写点（用于回归对比，不是白名单本体）
BASELINE_COUNT = 17


def strip_comments(text):
    out = []
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        if c == '/' and i + 1 < n and text[i + 1] == '*':
            j = text.find('*/', i + 2)
            if j < 0:
                break
            out.append('\n' * text.count('\n', i, j))
            i = j + 2
            continue
        if c == '/' and i + 1 < n and text[i + 1] == '/':
            j = text.find('\n', i)
            if j < 0:
                break
            i = j
            continue
        out.append(c)
        i += 1
    return ''.join(out)


def owner_of(code, pos):
    """向上找归属标签：最近的函数名 / 出口名 / 关键词。"""
    head = code[:pos]
    lines = head.split('\n')
    # 向上最多 120 行
    for i in range(len(lines) - 1, max(-1, len(lines) - 121), -1):
        l = lines[i]
        m = re.search(r'(?:function\s+|const\s+|let\s+|window\.)([A-Za-z_$][\w$]*)', l)
        if m:
            return m.group(1)
        # 参数面板一类没有函数名，靠标识符
        for kw in ('grab', 'saved', 'pins', 'split', 'ParamMouth', 'look'):
            if kw in l:
                return kw
    return '?'


def scan(code):
    hits = []
    for m in re.finditer(r'core\d?\.setParameterValueBy(?:Id|Index)\s*\(', code):
        ln = code[:m.start()].count('\n') + 1
        own = owner_of(code, m.start())
        ctx = code[max(0, m.start() - 70):m.start() + 90].replace('\n', ' ')
        hits.append({'line': ln, 'owner': own, 'ctx': ctx.strip()[:130]})
    return hits


def main():
    src = open(P, encoding='utf-8').read()
    code = strip_comments(src)
    hits = scan(code)

    print('=' * 96)
    print('阶段 2 闸门：直写 core 的调用点必须已登记')
    print('=' * 96)
    print(f'\n剥注释后直写点: **{len(hits)}** 处（基线 {BASELINE_COUNT}）\n')

    unreg = []
    for h in hits:
        ok = h['owner'] in ALLOWED
        mark = '✅' if ok else '❌'
        print(f'  {mark} L{h["line"]:<6} owner={h["owner"]:<18} {h["ctx"][:90]}')
        if not ok:
            unreg.append(h)

    print('\n' + '=' * 96)
    fail = False
    if len(hits) > BASELINE_COUNT:
        print(f'✗ 直写点数量 {len(hits)} > 基线 {BASELINE_COUNT} ⇒ **新增了写者**')
        fail = True
    if unreg:
        print(f'✗ {len(unreg)} 个直写点的 owner 不在白名单里：')
        for h in unreg:
            print(f'    L{h["line"]} owner={h["owner"]}  {h["ctx"][:110]}')
        print('\n  ⇒ 若这是**故意新增**的写者：')
        print('     ① 先问「为什么不能走 paramExec.put」')
        print('     ② 若确有必要，把它加进本脚本的 ALLOWED 并写理由')
        print('     ③ 同时把 BASELINE_COUNT +1')
        fail = True
    if not fail:
        print(f'✅ 全部 {len(hits)} 个直写点已登记，且未超过基线')
    print('=' * 96)
    return 1 if fail else 0


if __name__ == '__main__':
    sys.exit(main())