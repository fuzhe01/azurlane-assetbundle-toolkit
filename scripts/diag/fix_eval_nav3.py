# S409c move nav_to_model INSIDE run_action / run_state_set (previous insert landed
# at module level, before the `def`, causing "ob is not defined").
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\eval_behavior_spec.py'
CALL = 'nav_to_model(ob, args.url, sp.get("model") or "")'


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    # ① 删掉所有模块级的误插（缩进 0 且以 nav_to_model 开头）
    removed = 0
    out = []
    for l in lines:
        if l.startswith(CALL):
            removed += 1
            continue
        out.append(l)
    lines = out
    print('removed %d misplaced module-level calls' % removed)

    # ② 在 run_action / run_state_set 的函数体内（`ok, g = goto_idle(...)` 之后）插入
    inserted = 0
    i = 0
    while i < len(lines):
        l = lines[i]
        if l.strip().startswith('def run_action(') or l.strip().startswith('def run_state_set('):
            # 往下找 goto_idle 行
            j = i
            while j < len(lines) and 'goto_idle(' not in lines[j]:
                j += 1
            if j < len(lines):
                ind = '    '
                # 在该 goto_idle 行之前插入导航
                lines.insert(j, ind + '# S409c navigate to THIS spec\'s model first'
                                  + ' (multi-model spec file covers 137 models)')
                lines.insert(j + 1, ind + CALL)
                inserted += 1
                i = j + 2
        i += 1
    print('inserted %d in-function calls' % inserted)

    io.open(P, 'w', encoding='utf-8', newline='').write(nl.join(lines))
    return 0 if inserted else 1


if __name__ == '__main__':
    _sys.exit(main())