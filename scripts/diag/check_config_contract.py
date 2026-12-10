"""检查 GALLERY_CONFIG_CONTRACT.md 的「在管道」列是否与实际管道一致。

## 为什么需要（2026-12-10 审核批 3 的教训）
```
文档 L35-45 有 11 个配置标 ❌「不在管道」
但 update_pipeline.py --plan 的 l2d_configs 阶段明确列了 12 个产物，
含其中 11 个 ⇒ 覆盖率 27% 是建立时快照，之后没更新
⇒ 判断"在不在管道"必须有可重跑的脚本
```
"""
import io
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DOC = os.path.join(ROOT, 'docs', 'GALLERY_CONFIG_CONTRACT.md')


def plan_artifacts():
    """从 --plan 与 STEPS 源码抽产物名。

    ═══ 🔴 2026-12-10 两处修正 ═══
    ```
    ① --plan 输出会按终端宽度换行
       ⇒ 先 re.sub(r'\\s+', ' ', txt) 压平
    ② **「写到:」那行只列裸名字，没有 .json 后缀**：
       写到: Output/gallery_v2（moc3_params / ship_l2d_shift / ... / touchareas）
       ⇒ 光靠 [a-z0-9_]+\\.json 抽不到，必须同时抽「写到:」括号里的裸名字
       ⇒ 更可靠的是直接从 update_pipeline.py 的 STEPS 元组里抽
    ```
    """
    import ast as _ast
    r = subprocess.run([sys.executable,
                        os.path.join(ROOT, 'scripts', 'update_pipeline.py'), '--plan'],
                       capture_output=True, text=True,
                       encoding='utf-8', errors='replace', cwd=ROOT)
    txt = (r.stdout or '') + (r.stderr or '')
    flat = re.sub(r'\s+', ' ', txt)

    names = set(re.findall(r'([a-z0-9_]+\.json)', flat))
    names |= set(re.findall(r'\b([a-z0-9_]+)/', flat))

    # ★ 从「写到:」括号里抽裸名字（无 .json 后缀）
    for m in re.finditer(r'写到:\s*[^（(]*[（(]([^）)]+)[）)]', flat):
        for tok in re.split(r'[/、,，\s]+', m.group(1)):
            tok = tok.strip()
            if re.fullmatch(r'[a-z0-9_]+', tok or ''):
                names.add(tok)
                names.add(tok + '.json')

    # ★ 兜底：从 STEPS 源码里抽全部字面量产物名
    try:
        src = io.open(os.path.join(ROOT, 'scripts', 'update_pipeline.py'),
                      encoding='utf-8', errors='replace').read()
        tree = _ast.parse(src)
        for node in _ast.walk(tree):
            if isinstance(node, _ast.Constant) and isinstance(node.value, str):
                v = node.value
                if re.fullmatch(r'[a-z0-9_]+\.json', v):
                    names.add(v)
                elif re.fullmatch(r'[a-z0-9_]+', v) and len(v) > 4:
                    names.add(v)          # 裸名，配对时用
    except Exception:
        pass

    return names, txt


def doc_rows():
    s = io.open(DOC, encoding='utf-8').read()
    rows = []
    for i, ln in enumerate(s.split('\n'), 1):
        # 🔴 2026-12-10 审核修：原来只收 ✅/❌，⚠️ 整行被静默跳过
        #    ⇒ 「不一致 0/14」是漏检得来的绿灯（skin_voice 从未被验证）
        #    现在收 ✅/❌/⚠️ 三种；⚠️ 不计入 bad 但必须出现在输出里
        m = re.match(r'\|\s*(\d+)\s*\|\s*`([^`]+)`\s*\|[^|]*\|[^|]*\|\s*([✅❌⚠️])\s*\|', ln)
        if m:
            rows.append({'idx': int(m.group(1)), 'name': m.group(2),
                         'mark': m.group(3), 'line': i})
    return rows


def main():
    names, txt = plan_artifacts()
    if not names:
        print('无法从 --plan 取到产物名')
        return 2
    rows = doc_rows()
    if not rows:
        print('无法从文档取到表格行')
        return 2

    print('=== 文档 %d 行 vs 管道 %d 个产物名 ===' % (len(rows), len(names)))
    bad = 0
    warn = 0
    for r in rows:
        base = r['name'].split('/')[0]
        stem = base[:-5] if base.endswith('.json') else base
        in_plan = (r['name'] in names) or (base in names) or \
                  (base + '.json' in names) or (stem in names)
        if r['mark'] == '⚠️':
            # ⚠️ = 已知未接管道，不算 bad，但必须出现在输出里（不能静默跳过）
            print('  warn L%-4d #%-2d %-24s 文档=⚠️ 已知未接 实际在管道=%s'
                  % (r['line'], r['idx'], r['name'], '是' if in_plan else '否'))
            warn += 1
            continue
        mark_ok = (r['mark'] == '✅') == in_plan
        flag = 'ok  ' if mark_ok else 'FAIL'
        if not mark_ok:
            bad += 1
        print('  %s L%-4d #%-2d %-24s 文档=%s 实际在管道=%s'
              % (flag, r['line'], r['idx'], r['name'], r['mark'],
                 '是' if in_plan else '否'))
    print()
    print('SUMMARY 不一致 %d / %d ｜ 已知未接（⚠️）%d 项' % (bad, len(rows), warn))
    return 0 if bad == 0 else 1


if __name__ == '__main__':
    sys.exit(main())