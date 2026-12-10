import io
import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
lines = io.open(r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html',
                encoding='utf-8', errors='replace').read().split('\n')
print('=== L2820..L2865 playTap 实现 ===')
for i in range(2819, min(2866, len(lines))):
    print('%5d| %s' % (i + 1, lines[i][:110]))
print()
print('=== L2650..L2660 __l2VoiceSnap ===')
for i in range(2649, min(2661, len(lines))):
    print('%5d| %s' % (i + 1, lines[i][:110]))