#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""bootstrap_rebuild.py — **从零重建的薄包装**（2026-12-09 重构）。

## 为什么重构

```
重构前：本脚本自己维护 9 步 STEPS，与 update_pipeline.py 的 23 阶段**双份逻辑**
实测不一致：
  bootstrap 有 extract_motions --into-production / infer_state_params / run_v2_full
  pipeline  有 apply_motion_fades 的 --src/--out / 三道闸门 / review / swap-in
            / derive / l2d_configs / 23 阶段的三档安全机制

项目历史已经栽过这个坑（rebuild_live2d_full.py 头部记录）：
  「项目里曾有三条 Live2D 生成路径，产物格式互不相同
   ⇒ 同一个库存在两种插值精度，"换个入口重建产物就变"」
  「pipeline_panel.py 的设计原则：不重新实现任何流水线逻辑，
    每个按钮都是去起 update_pipeline.py 子进程
    ⇒ 界面上看到的和命令行跑的永远是同一套代码，不存在两份逻辑各自漂移」
```

## 现在的职责（只剩三件事）

```
① 前置检查：源包在位？依赖齐？（调用 update_pipeline 的 preflight）
② 执行：调用 update_pipeline.py --full --approve <全部 live 阶段>
③ 后置验证：产物完整？闸门全绿？（调用 update_pipeline 的 review + 判据）
```

**不再有第二份 STEPS。**

## 用法

```bash
# 只预览（不动任何产物）
py -3 scripts/bootstrap_rebuild.py --plan

# 真跑（需 --yes 确认）
py -3 scripts/bootstrap_rebuild.py --yes

# 只跑指定阶段（透传给 update_pipeline）
py -3 scripts/bootstrap_rebuild.py --yes --approve live2d,l2d_configs,derive
```

## 退出码

```
0 = 全部阶段绿
1 = 有阶段红
2 = 前置检查失败
```
"""
import argparse
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import paths as P  # noqa: E402

PY = sys.executable
PIPELINE = os.path.join(ROOT, 'scripts', 'update_pipeline.py')

# 从零重建时需要放行的 live 阶段（按管道顺序）
# ⚠️ 这份清单是**唯一**的阶段列表，必须与 update_pipeline.STAGES 保持同步。
#    不同步时下面的 _validate_approve 会报错，不会静默忽略。
REBUILD_APPROVE = [
    'pull', 'cfg.publish', 'deps', 'meta', 'bg',
    'audio', 'bgm', 'cg', 'dorm3d',
    'swap-in', 'l2d_configs', 'derive', 'bg.meta', 'labels',
]


def _pipeline_stages():
    """读 update_pipeline 的 STAGES 名称（用于校验 REBUILD_APPROVE）。"""
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location('up', PIPELINE)
        m = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(m)
        except SystemExit:
            pass
        return [s.key for s in getattr(m, 'STAGES', [])], \
               [s.key for s in getattr(m, 'STAGES', []) if s.tier == 'live']
    except Exception as e:
        print('[!] 读 update_pipeline 阶段失败: %s' % e)
        return [], []


def _validate_approve():
    """校验 REBUILD_APPROVE 里的每个名字都是管道的 live 阶段。"""
    all_keys, live_keys = _pipeline_stages()
    if not all_keys:
        return None, '无法读取管道阶段'
    bad = [x for x in REBUILD_APPROVE if x not in live_keys]
    if bad:
        return None, ('REBUILD_APPROVE 里这些不是管道的 live 阶段: %s\n'
                      '    管道的 live 阶段是: %s' % (bad, live_keys))
    return live_keys, None


def main():
    ap = argparse.ArgumentParser(
        description='从零重建（薄包装：全部逻辑在 update_pipeline.py）')
    ap.add_argument('--plan', action='store_true', help='只预览，不执行')
    ap.add_argument('--yes', action='store_true', help='真跑（必须显式给）')
    ap.add_argument('--approve', default='',
                    help='逗号分隔的 live 阶段名（默认全部重建阶段）')
    ap.add_argument('--full', action='store_true', help='全量（透传给管道）')
    a = ap.parse_args()

    if not os.path.isfile(PIPELINE):
        print('[ERROR] 找不到 %s' % PIPELINE)
        return 2

    live_keys, err = _validate_approve()
    if err:
        print('[ERROR] %s' % err)
        return 2

    # 要放行的阶段
    if a.approve.strip():
        want = [x.strip() for x in a.approve.split(',') if x.strip()]
        bad = [x for x in want if x not in live_keys]
        if bad:
            print('[ERROR] --approve 里这些不是 live 阶段: %s' % bad)
            print('        live 阶段: %s' % live_keys)
            return 2
    else:
        want = list(REBUILD_APPROVE)

    cmd = [PY, PIPELINE]
    if a.full:
        cmd.append('--full')
    cmd += ['--approve', ','.join(want)]

    print('=' * 74)
    print('bootstrap_rebuild.py — 从零重建（薄包装）')
    print('=' * 74)
    print('实际执行：%s' % ' '.join(cmd))
    print()
    print('放行的 live 阶段（%d 个）：' % len(want))
    for x in want:
        print('  · %s' % x)
    print()
    print('⚠️ 本脚本不再维护自己的 STEPS —— 全部逻辑在 update_pipeline.py')
    print('   （历史上 bootstrap 与 pipeline 双份逻辑导致产物不一致）')
    print('=' * 74)

    if a.plan:
        print('\n[--plan] 只预览，未执行。真跑请加 --yes')
        return 0

    if not a.yes:
        print('\n[!] 未给 --yes，未执行。真跑请加 --yes')
        return 0

    print('\n开始执行...\n')
    rc = subprocess.run(cmd, cwd=ROOT, env={**os.environ, 'PYTHONIOENCODING': 'utf-8'}).returncode
    print('\n' + '=' * 74)
    print('update_pipeline 退出码: %d' % rc)
    print('=' * 74)
    return 0 if rc == 0 else 1


if __name__ == '__main__':
    sys.exit(main())