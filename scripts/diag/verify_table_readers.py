# S429 verify when motion_curve_sets / curve_nature are actually USED.
# If they are only read inside renderLive2D (model open), then eager loading at
# L6403-6404 is a pure 100.2MB waste on the home page and lazy-loading is justified.
# Judgement per stage-5 threshold: >10MB eager on a page that never uses it => worth fixing.
# NOTE: no triple-quotes inside this file
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def main():
    src = io.open(P, encoding='utf-8', newline='').read()
    lines = src.replace('\r\n', '\n').split('\n')

    print('=' * 78)
    print('S429 who reads MOTION_CURVE_SETS / CURVE_NATURE ?')
    print('=' * 78)

    for var in ('MOTION_CURVE_SETS', 'CURVE_NATURE'):
        print('\n--- %s ---' % var)
        reads = []
        for i, l in enumerate(lines):
            s = l.strip()
            if s.startswith('*') or s.startswith('//') or s.startswith('/*'):
                continue
            if var not in l:
                continue
            # 排除定义行与 "load" 调用
            if re.search(var + r'\s*=', l) or ('load' + var.title().replace('_', '') in l):
                continue
            reads.append((i + 1, s[:100]))
        print('  非定义读取点 %d 处：' % len(reads))
        for ln, txt in reads[:12]:
            print('   L%-6d %s' % (ln, txt))
        # 判定这些读取点是否都在 renderLive2D 作用域内
        inside = 0
        for ln, _ in reads[:12]:
            # 往上找最近的顶层 function 定义
            for k in range(ln - 1, max(ln - 400, 0), -1):
                s2 = lines[k].strip()
                if s2.startswith('function ') or (s2.startswith('const ')
                                                  and '=>' in s2):
                    if 'renderLive2D' in s2 or 'L2d' in s2 or 'render' in s2:
                        inside += 1
                    break
        print('  => 其中在 renderLive2D/渲染相关函数内的: %d / %d'
              % (inside, min(len(reads), 12)))

    print('')
    print('=' * 78)
    print('Verdict rule: if all readers sit inside renderLive2D (model-open path),')
    print('then eager loading at L6403-6404 wastes ~100MB on the home page.')
    print('=' * 78)
    return 0


if __name__ == '__main__':
    sys.exit(main())