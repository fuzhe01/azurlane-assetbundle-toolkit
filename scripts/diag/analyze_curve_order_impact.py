"""离线分析：Curves 未排序到底会丢多少求值。

## 背景
体检 D 项报了 167 个模型 / 1808 个 motion3 未按 Model→Parameter→PartOpacity 排序。
但「内核遇逆序即停」这句话**没有任何文档或源码证据**，是我自己写的假设。

## 两种可能的语义
① 内核按数组顺序逐条求值，不检查 Target ⇒ **乱序无害**（顺序只影响 PartOpacity
   与 Parameter 的相互覆盖关系，因为 PartOpacity 写的是 part 而不是 param）
② 内核按 Target 分组、遇逆序停 ⇒ 乱序后面的全部失效（我的假设）

## 本脚本能回答什么
统计「乱序点之后还有多少条 Parameter 曲线」——这是假设②成立时的损失上限。
再检查这些文件的乱序点分布：如果乱序点之后几乎没有 Parameter，那即使假设②成立也无影响。

## 判据
· 乱序点之后 Parameter=0 的文件 ⇒ 无论哪种语义都无害
· 大量 Parameter 在乱序点之后 ⇒ 才值得做运行时实验
"""
import glob
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ORDER = {'Model': 0, 'Parameter': 1, 'PartOpacity': 2}
LIVE2D = r'Output\Live2D'


def analyze(path):
    try:
        d = json.load(io.open(path, encoding='utf-8'))
    except Exception:
        return None
    cs = d.get('Curves') or []
    if not cs:
        return None
    last = -1
    first_bad = None
    for i, c in enumerate(cs):
        r = ORDER.get(c.get('Target'), 1)
        if first_bad is None and r < last:
            first_bad = i
        last = max(last, r) if first_bad is None else last
        if first_bad is not None:
            break
    if first_bad is None:
        return None
    after = cs[first_bad + 1:] if first_bad + 1 < len(cs) else []
    after_param = sum(1 for c in after if c.get('Target') == 'Parameter')
    after_part = sum(1 for c in after if c.get('Target') == 'PartOpacity')
    before_param = sum(1 for c in cs[:first_bad + 1] if c.get('Target') == 'Parameter')
    return {
        'total': len(cs),
        'first_bad': first_bad,
        'after_total': len(after),
        'after_param': after_param,
        'after_part': after_part,
        'before_param': before_param,
        'bad_target': cs[first_bad].get('Target'),
        'prev_target': cs[first_bad - 1].get('Target') if first_bad > 0 else None,
    }


def main():
    files = []
    for m in sorted(os.listdir(LIVE2D)):
        md = os.path.join(LIVE2D, m, 'motion')
        if os.path.isdir(md):
            files.extend(glob.glob(os.path.join(md, '*.motion3.json')))
    print('[*] motion3 总数: %d' % len(files))
    print()

    rows = []
    for f in files:
        r = analyze(f)
        if r:
            r['file'] = f
            rows.append(r)

    print('未排序文件: %d (%.1f%%)' % (len(rows), 100.0 * len(rows) / max(1, len(files))))
    print()

    if not rows:
        return

    # 分类
    zero_after = [r for r in rows if r['after_param'] == 0 and r['after_part'] == 0]
    only_part = [r for r in rows if r['after_param'] == 0 and r['after_part'] > 0]
    has_param = [r for r in rows if r['after_param'] > 0]

    print('=== 按「乱序点之后还剩什么」分类 ===')
    print('  A. 乱序点之后什么都没有      : %d 个  ⇒ 无论哪种语义都无害' % len(zero_after))
    print('  B. 只剩 PartOpacity          : %d 个  ⇒ 只影响部件可见性' % len(only_part))
    print('  C. 还有 Parameter            : %d 个  ⇒ 假设②成立时这些参数失效' % len(has_param))
    print()

    if has_param:
        print('=== C 类明细（按 after_param 降序，前 15）===')
        print('%-44s %6s %6s %6s %8s' % ('文件', '总曲线', '乱序@', '后Param', '后Part'))
        for r in sorted(has_param, key=lambda x: -x['after_param'])[:15]:
            rel = r['file'].replace(LIVE2D + os.sep, '')
            print('%-44s %6d %6d %6d %8d' % (rel[:44], r['total'], r['first_bad'],
                                            r['after_param'], r['after_part']))
        print()
        # 乱序模式
        pat = {}
        for r in has_param:
            k = '%s→%s' % (r['prev_target'], r['bad_target'])
            pat[k] = pat.get(k, 0) + 1
        print('  乱序模式分布:', pat)
        print()

    if only_part:
        pat2 = {}
        for r in only_part:
            k = '%s→%s' % (r['prev_target'], r['bad_target'])
            pat2[k] = pat2.get(k, 0) + 1
        print('  B 类乱序模式:', pat2)


if __name__ == '__main__':
    main()
