#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""siren_paths.py — SIREN 路径常量（**唯一权威**）

## 为什么需要这个模块
SIREN 原先放在 `.diag/ref_siren/SIREN-main`（临时产物区，`.gitignore` 里），
但它是**长期依赖**（工具与方法的金矿，不是临时文件）。
2026-12-13 内嵌到 `third_party/siren`（源码入库，依赖/产物/资产不入库）。

迁移前全库有 **22 处**硬编码 `.diag/ref_siren/SIREN-main` 路径。
如果各处继续手写路径，下次再搬一次就要改 22 个地方。
⇒ 统一到这里，其它脚本一律 `from siren_paths import SIREN_SRC`。

## 目录约定
```
third_party/siren/          源码（入库，约 1.4 MB / 152 文件）
  src/ scripts/ public/     实际代码
  package.json vite.config.js
  node_modules/             ← 不入库，npm install 重建
  models/                   ← 不入库，资产（对应 Output/Live2D）
  dist/                     ← 不入库，构建产物
  .tmp/                     ← 不入库，临时

Output/gallery_v2/siren/    静态站产物（不入库，由 build_siren_static.mjs 生成）
```
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

#: SIREN 源码根（入库）
SIREN_SRC = os.path.join(ROOT, 'third_party', 'siren')

#: SIREN 的 models 目录（不入库；烘焙产物，含 <角色>/<skin_id>/）
SIREN_MODELS = os.path.join(SIREN_SRC, 'models')

#: SIREN 的 Lua 快照目录（不入库；由 pull_lua.js 拉取）
SIREN_LUA = os.path.join(SIREN_SRC, '.tmp', 'lua', 'CN')

#: 画廊里的 SIREN 静态站产物（不入库）
SIREN_DIST = os.path.join(ROOT, 'Output', 'gallery_v2', 'siren')

#: 旧位置（仅供迁移期兼容判断，不应再被写入）
SIREN_LEGACY = os.path.join(ROOT, '.diag', 'ref_siren', 'SIREN-main')


def model_dir(skin):
    """某皮肤在 SIREN models 下的目录（如 feiteliekaer_4）。

    ⚠️ SIREN 的目录层级是 `models/<角色名>/<skin_id>/`，角色名要去 catalog 查。
    这个函数只按 skin_id 全盘搜，找不到返回 None。
    """
    if not os.path.isdir(SIREN_MODELS):
        return None
    for ch in os.listdir(SIREN_MODELS):
        p = os.path.join(SIREN_MODELS, ch, skin)
        if os.path.isdir(p):
            return p
    return None


def catalog_path():
    """catalog.json 的路径（源码里在 public/ 下）。"""
    return os.path.join(SIREN_SRC, 'public', 'catalog.json')


if __name__ == '__main__':
    import sys
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    for name in ('SIREN_SRC', 'SIREN_MODELS', 'SIREN_LUA', 'SIREN_DIST', 'SIREN_LEGACY'):
        p = globals()[name]
        print('%-14s %s  %s' % (name, '存在' if os.path.exists(p) else '不存在', p))
    print()
    print('catalog:', catalog_path(), '存在' if os.path.isfile(catalog_path()) else '不存在')
    print('feiteliekaer_4:', model_dir('feiteliekaer_4'))
