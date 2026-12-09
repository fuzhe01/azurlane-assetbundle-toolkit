"""定位崩溃：是 tab 切换本身，还是 live2d 渲染内容。

## 审核员的观察（t1）
```
CUT 切到 live2d 标签后 3s 内渲染进程被连杀
同页不切标签存活 12s+
AL_GPU=0 也一样
```

## 本脚本
分三组对照（每组新开页面）：
  A. 完全不切 tab，只轮询 → 建立"不切不崩"基线
  B. 切 tab 但立刻停止轮询 → 看是否在切换瞬间崩
  C. 切 tab 后持续轮询（复刻 CUT 路径）→ 复现崩溃

判据：每组记录存活时长 + 最后一个成功读数。
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag')
sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

TITLE = '(function(){return document.title})()'
TABCOUNT = ('(function(){var tl=document.getElementById("mTabs");'
            'return tl?tl.children.length:-1})()')
CLICK_TAB = ('(function(){var tl=document.getElementById("mTabs");if(!tl)return "NO";'
             'for(var i=0;i<tl.children.length;i++){var c=tl.children[i];'
             'if(c.dataset&&c.dataset.k==="live2d"){c.click();return "CLICKED";}}'
             'return "NOT_FOUND";})()')
STATE = ('(function(){return JSON.stringify({wrap:!!document.getElementById("l2wrap"),'
         'model:!!(window.__l2ModelRef&&window.__l2ModelRef()),'
         'sof:typeof window.__L2_SCREENOF});})()')


def run_group(name, do_click, poll_count):
    pg = None
    t0 = time.time()
    last = None
    try:
        pg = cdp_helper.open_page(
            'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
            win=(1400, 900), tag='crash_' + name)
        time.sleep(12)
        t1 = time.time()
        print(f'  {name}: 打开成功 {t1-t0:.1f}s')
        print(f'    title:', pg.ev(TITLE))
        print(f'    tabs:', pg.ev(TABCOUNT))
        if do_click:
            print(f'    点 tab:', pg.ev(CLICK_TAB))
            t1 = time.time()
        # 轮询
        for k in range(poll_count):
            time.sleep(1.0)
            try:
                s = pg.ev(STATE)
                last = s
            except Exception as e:
                print(f'    ❌ 第 {k+1} 次轮询崩: {type(e).__name__} '
                      f'(切 tab 后 {time.time()-t1:.1f}s)')
                return ('CRASH', time.time() - t1, last)
        print(f'    ✅ {poll_count} 次轮询全部成功 (切 tab 后 {time.time()-t1:.1f}s)')
        print(f'    最后读数: {last}')
        return ('OK', time.time() - t1, last)
    except Exception as e:
        print(f'  {name}: ❌ 崩溃 {type(e).__name__} {str(e)[:60]}')
        return ('EARLY_CRASH', time.time() - t0, last)
    finally:
        if pg is not None:
            try:
                cdp_helper.release_page(pg)
            except Exception:
                pass
        time.sleep(3)


print('=== A. 不切 tab，轮询 10 次 ===')
rA = run_group('A_noclick', False, 10)

print('\n=== B. 切 tab 后只轮询 2 次（探切换瞬间）===')
rB = run_group('B_click2', True, 2)

print('\n=== C. 切 tab 后轮询 10 次（复刻 CUT 路径）===')
rC = run_group('C_click10', True, 10)

print('\n' + '=' * 60)
print('A 不切:      %s  存活 %.1fs' % (rA[0], rA[1]))
print('B 切+2次:    %s  存活 %.1fs' % (rB[0], rB[1]))
print('C 切+10次:   %s  存活 %.1fs' % (rC[0], rC[1]))