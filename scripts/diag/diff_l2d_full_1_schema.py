"""第5条主任务：SIREN vs 画廊 Live2D 逐配置文件完整对比。

SIREN 侧 9 个文件：
  char / defaults / fades / interaction / inventory / l2d / model3 / physics3 / moc3
画廊侧只有 3 个：
  model3 / physics3 / moc3

本脚本先摸清每个文件的 schema 与规模，再逐项对比。
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
SIR = os.path.join(ROOT, '.diag', 'ref_siren', 'SIREN-main', 'models',
                   'feiteliekaer', 'feiteliekaer_4')
GAL = os.path.join(ROOT, 'Output', 'Live2D', 'feiteliekaer_4')

SIREN_FILES = ['char', 'defaults', 'fades', 'interaction', 'inventory', 'l2d',
               'model3', 'physics3']


def describe(name, path):
    """输出一个文件的顶层结构与规模。"""
    if not os.path.isfile(path):
        return f'  {name:14s} ❌ 不存在'
    sz = os.path.getsize(path)
    try:
        d = json.load(io.open(path, encoding='utf-8'))
    except Exception as e:
        return f'  {name:14s} {sz//1024}KB  解析失败 {e}'
    if isinstance(d, dict):
        keys = list(d.keys())
        parts = []
        for k in keys[:8]:
            v = d[k]
            if isinstance(v, list):
                parts.append(f'{k}[{len(v)}]')
            elif isinstance(v, dict):
                parts.append(f'{k}{{{len(v)}}}')
            else:
                parts.append(f'{k}={str(v)[:20]}')
        more = f' ...+{len(keys)-8}' if len(keys) > 8 else ''
        return f'  {name:14s} {sz//1024:5d}KB  dict({len(keys)})  {" ".join(parts)}{more}'
    if isinstance(d, list):
        return f'  {name:14s} {sz//1024:5d}KB  list[{len(d)}]'
    return f'  {name:14s} {sz//1024:5d}KB  {type(d).__name__}'


print('=== SIREN 侧 ===')
for n in SIREN_FILES:
    print(describe(n, os.path.join(SIR, f'feiteliekaer_4.{n}.json')))
print(describe('moc3', os.path.join(SIR, 'feiteliekaer_4.moc3')))

print()
print('=== 画廊侧 ===')
print(describe('model3', os.path.join(GAL, 'feiteliekaer_4.model3.json')))
print(describe('physics3', os.path.join(GAL, 'feiteliekaer_4.physics3.json')))
print(describe('moc3', os.path.join(GAL, 'feiteliekaer_4.moc3')))

print()
print('=== 画廊缺失的 SIREN 数据文件 ===')
for n in ('char', 'defaults', 'fades', 'interaction', 'inventory', 'l2d'):
    p = os.path.join(SIR, f'feiteliekaer_4.{n}.json')
    if os.path.isfile(p):
        print(f'  {n:14s} {os.path.getsize(p)//1024:5d}KB  ← SIREN 独有，画廊无')
