#!/usr/bin/env python3
"""全局性 vs 单模型性审计：找出所有「只对某个模型成立的修复」。

## 用户判据（2026-11-04）

> 「之前的另一个对话也修了很多问题，看看哪些是全局性问题，哪些是单 live2d 模型问题。
>   全局性问题的价值更高，才有拎出来修的必要，单独一个模型的问题一定是真源端出问题了。」

## 本脚本要产出的东西

1. **硬编码模型名清单**：前端/脚本里写死 `ougen_8` / `qiershazhi_2` 之类的地方
   —— 每一处都是「只会在这些模型上生效」的补丁，是**单模型性**的直接证据
2. **硬编码参数名清单**：如 `Param500` / `KissShow` —— 同上，参数名跨模型不通用
3. **判定规则**：
   - 若某修复的逻辑**只引用具体模型名/参数名** ⇒ 单模型性（价值低，且多为真源缺口的补丁）
   - 若逻辑走「遍历全部 + 通用判据」 ⇒ 全局性（价值高）
   - 若某 hardcode 有**真源依据**（游戏数据里就写着该模型的该参数）⇒ 保留，但须标注来源

## 判据（自动分类）
· `HARD_MODEL`  硬编码模型名 → 单模型性
· `HARD_PARAM`  硬编码参数名 → 单模型性（除非有真源注释）
· `GENERIC`     无硬编码 → 全局性

用法:
  py -3 scripts/diag/globality_audit.py
  py -3 scripts/diag/globality_audit.py --show-code   # 打印命中行上下文
"""
import os
import re
import sys
import glob
import argparse
import collections

sys.stdout.reconfigure(encoding='utf-8')

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))

# 模型名形态：小写字母+数字+_数字，如 ougen_8 / aersasi_3 / tiancheng_cv_2
MODEL_RE = re.compile(r"""['"]([a-z][a-z0-9_]*_\d+)['"]""")
# 参数名形态：Param<数字> 或常见状态参数名
PARAM_RE = re.compile(r"""['"](Param\d+|KissShow|ButtHeart1|ShoseOff|Stock\d|Cloth\d|BondEyes|BondMouth|ChestMoney|NeckMoney|MoveCamera|ShowStar|L2dPlusShowStar)['"]""")

# 这些是真源表里的常量（不算单模型硬编码）
SOT_CONST = {'ParamAngleX', 'ParamAngleY', 'ParamAngleZ', 'ParamBodyAngleX',
             'ParamBodyAngleY', 'ParamEyeBallX', 'ParamEyeBallY'}


def scan(path, patterns):
    """返回 [(lineno, line, matched)]"""
    out = []
    try:
        with open(path, encoding='utf-8', errors='ignore') as f:
            for i, line in enumerate(f, 1):
                for name, rx in patterns:
                    for m in rx.finditer(line):
                        out.append((i, line.rstrip(), m.group(1), name))
    except Exception:
        pass
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--show-code', action='store_true')
    ap.add_argument('--file', default=None, help='只扫单个文件')
    a = ap.parse_args()

    targets = [a.file] if a.file else (
        [os.path.join(ROOT, 'gallery_src', 'index.html')] +
        sorted(glob.glob(os.path.join(ROOT, 'scripts', '*.py'))) +
        sorted(glob.glob(os.path.join(ROOT, 'scripts', 'diag', '*.py'))))

    pats = [('HARD_MODEL', MODEL_RE), ('HARD_PARAM', PARAM_RE)]

    print('=' * 78)
    print('全局性 / 单模型性 审计')
    print('=' * 78)

    # ---------- 1. 硬编码模型名 ----------
    print('\n【1】硬编码模型名（= 单模型性补丁）')
    model_hits = collections.defaultdict(list)
    total_model = 0
    for t in targets:
        if not os.path.exists(t):
            continue
        hits = scan(t, patterns=[('M', MODEL_RE)])
        if hits:
            rel = os.path.relpath(t, ROOT)
            for ln, line, name, _ in hits:
                model_hits[rel].append((ln, name, line))
                total_model += 1
    if not model_hits:
        print('  ✅ 没有硬编码模型名')
    else:
        print(f'  共 {total_model} 处，分布在 {len(model_hits)} 个文件：')
        for f, hs in sorted(model_hits.items(), key=lambda t: -len(t[1])):
            names = collections.Counter(h[1] for h in hs)
            print(f'    {f:<46} {len(hs):>3} 处  {dict(names)}')
            if a.show_code:
                for ln, name, line in hs[:10]:
                    print(f'       L{ln}: {line.strip()[:120]}')

    # ---------- 2. 硬编码参数名 ----------
    print('\n【2】硬编码参数名（参数名跨模型不通用 ⇒ 单模型性）')
    param_hits = collections.defaultdict(list)
    total_param = 0
    for t in targets:
        if not os.path.exists(t):
            continue
        hits = scan(t, patterns=[('P', PARAM_RE)])
        if hits:
            rel = os.path.relpath(t, ROOT)
            for ln, line, name, _ in hits:
                if name in SOT_CONST:
                    continue
                param_hits[rel].append((ln, name, line))
                total_param += 1
    if not param_hits:
        print('  ✅ 没有硬编码参数名（除 Cubism 标准常量）')
    else:
        print(f'  共 {total_param} 处，分布在 {len(param_hits)} 个文件：')
        for f, hs in sorted(param_hits.items(), key=lambda t: -len(t[1])):
            names = collections.Counter(h[1] for h in hs)
            print(f'    {f:<46} {len(hs):>3} 处  {dict(names)}')

    # ---------- 3. 有真源依据的 hardcode ----------
    print('\n【3】哪些 hardcode 旁边写了真源依据（可保留，但应是「配置」不是「补丁」）')
    for f, hs in sorted(param_hits.items(), key=lambda t: -len(t[1])):
        for ln, name, line in hs[:20]:
            # 往回看 8 行找真源关键词
            try:
                with open(os.path.join(ROOT, f), encoding='utf-8', errors='ignore') as fp:
                    lines = fp.readlines()
                ctx = ''.join(lines[max(0, ln - 8):ln])
            except Exception:
                ctx = ''
            has_sot = any(k in ctx for k in ('真源', 'ship_l2d', '实测', 'CubismLookParameter',
                                             'SOURCE_OF_TRUTH', 'listener_data', 'action_trigger'))
            mark = '有真源依据' if has_sot else '⚠️ 无真源依据'
            print(f'    {f}:{ln}  {name:<16} {mark}')

    print('\n' + '=' * 78)
    print('【结论口径】')
    print('  硬编码模型名 = 绝对单模型性 ⇒ 要么改成遍历，要么标注为「真源配置表」')
    print('  硬编码参数名 = 单模型性（参数名跨模型不通用）⇒ 同上')
    print('  两者有「全库遍历 + 通用判据」替代方案时，优先全局方案')
    return 0


if __name__ == '__main__':
    sys.exit(main())
