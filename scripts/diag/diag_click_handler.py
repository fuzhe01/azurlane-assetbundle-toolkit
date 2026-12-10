"""只读：确认 __l2ClickRule 是否可经真实点击触发（合成事件失败的备选）。

## 从代码看触发条件（L19491 上下文）
```
- handler 是 onUp（pointerup）
- 需要 clickDownX/clickDownY（pointerdown 时设置）
- 需要 downAt 存在
- __l2ClickRule 在 L19491 无条件赋值（只要走到 onUp 这段）
```

## 合成事件为什么没触发
可能：handler 绑在 document/window 而非 l2wrap；或 onUp 前面有
`if(!dragging) return;` 早退（L19414），合成 pointerdown 没建立 dragging 状态。

## 结论
这个验证需要真实点击序列（down → move → up），合成单事件不够。
留待 wincu 真鼠标或专门的驱动脚本，不在本只读脚本里做。
"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
lines = io.open(r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html',
                encoding='utf-8', errors='replace').read().split('\n')

print('=== onUp handler 起点与早退条件（L19390-19430）===')
for i in range(19389, min(19431, len(lines))):
    t = lines[i]
    mark = ''
    if re.search(r'addEventListener|function onUp|const onUp', t):
        mark = '  ←handler'
    if re.search(r'if\(!dragging\)|if\(e\.button|downAt|clickDown', t):
        mark += '  ←门控'
    print('%5d| %s%s' % (i + 1, t[:100], mark))

print()
print('=== pointerdown 绑在哪（找 clickDownX=）===')
for i, l in enumerate(lines, 1):
    if 'clickDownX=' in l or 'clickDownY=' in l:
        print('  L%-6d %s' % (i, l.strip()[:100]))