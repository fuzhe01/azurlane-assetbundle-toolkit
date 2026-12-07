"""第5条 - 11【重做】：用**官方中文名**定位电视相关参数，重建证据链。

## 我之前的错误（审核指出）
把 `Param15` 当成「画面开关」，实际官方名是 **「嘴巴切换」**。
`verify_p_to_picture.py` 拿 Param15=0/1 切那 21 个 drawable ⇒ 那是**嘴型互斥组**，
不是电视画面 ⇒ 整个 C 项论据无效。

## 正确做法
1. 从 `l2d_runtime_meta.json[KEY].params` 拿全部 478 个参数的**官方中文名**
2. 筛出名字含「电视 / 换台 / 画面 / 屏幕」的参数 → 这才是电视链
3. 逐个扫 p=0..3，看哪个参数真的跟着 p 变（且**可逆性检验**通过）
"""
import io
import json
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
d = json.load(io.open(ROOT + r'\Output\gallery_v2\l2d_runtime_meta.json',
                     encoding='utf-8'))
m = d.get('feiteliekaer_4') or {}
params = m.get('params') or {}

print(f'参数总数: {len(params)}')
print()

KW = ('电视', '换台', '画面', '屏幕', '频道', '信号', '雪花', '天线', '遥控')
tv = {k: v for k, v in params.items() if any(w in str(v) for w in KW)}
print(f'=== 名字含电视类关键词的参数: {len(tv)} ===')
for k, v in sorted(tv.items()):
    print(f'  {k:22s} {v}')

print()
KW2 = ('嘴', '口', '表情', '眼', '眉')
mouth = {k: v for k, v in params.items() if any(w in str(v) for w in KW2)}
print(f'=== 名字含嘴/表情/眼类的参数: {len(mouth)}（对照）===')
for k, v in sorted(mouth.items())[:20]:
    print(f'  {k:22s} {v}')

print()
print('=== 关键三个量的官方名 ===')
for k in ('touch_drag23', 'touch_drag24', 'touch_drag26', 'touch_drag27', 'Param15'):
    print(f'  {k:22s} {params.get(k)!r}')

# 输出 TV 参数名到临时文件供运行时探针使用
out = ROOT + r'\.diag\tv_params.json'
io.open(out, 'w', encoding='utf-8', newline='').write(
    json.dumps(tv, ensure_ascii=False, indent=1))
print(f'\n已写 {out}（{len(tv)} 条）')
