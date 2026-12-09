"""定位崩溃差异：为什么 TouchDrag24 能过，23/25 崩。

## 现象
```
TouchDrag24  ✅ PASS  (on 0→1 cellVal 0→1 core 0→1)
TouchDrag23  ❌ ConnectionResetError（切 tab 后、几何定位前后都崩过）
TouchDrag25  ❌ 同上
```
内存充足（6.6 GB），不是资源问题。

## 差异点（待查）
① 三个区的 n（可点像素数）不同：24 n=260、23 n=340+、25 n=152
② 点击后触发的动作不同：
   23/24 → listener 改 touch_drag26/27（电视换台）
   25    → 直接改 touch_drag25
③ 可能是某个区的动作播放导致渲染进程崩

## 本脚本
不点任何东西，只切 tab + 轮询，看哪个阶段崩。
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag')
sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

CUT = ('(function(){var tl=document.getElementById("mTabs");'
       'if(!tl)return "NO";for(var i=0;i<tl.children.length;i++){'
       'var c=tl.children[i];if(c.dataset&&c.dataset.k==="live2d"){'
       'c.click();return "OK";}}return "NOT_FOUND";})()')

PLAY = "(function(){try{window.__l2play('idle1')}catch(e){};return 1})()"

STATE = ('(function(){return JSON.stringify({'
         'wrap:!!document.getElementById("l2wrap"),'
         'model:!!(window.__l2ModelRef&&window.__l2ModelRef()),'
         'sof:typeof window.__L2_SCREENOF});})()')

GEO = r"""(function(){
  var o={};
  ['TouchDrag23','TouchDrag24','TouchDrag25'].forEach(function(n){
    try{ var s=window.__L2_SCREENOF(n);
      o[n]=s&&s.cx!==undefined?[s.cx,s.cy,s.n]:null; }catch(e){ o[n]='ERR'; }
  });
  return JSON.stringify(o);
})()"""


def run(label, do_play):
    pg = None
    t_click = None
    try:
        pg = cdp_helper.open_page(
            'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
            win=(1400, 900), tag='dx_' + label)
        time.sleep(20)
        print(f'  [{label}] open OK')
        print(f'  [{label}] 切 tab:', pg.ev(CUT))
        t_click = time.time()
        for k in range(12):
            time.sleep(1.5)
            try:
                s = pg.ev(STATE)
            except Exception as e:
                dt = time.time() - t_click
                print(f'  [{label}] ❌ 切tab后 {dt:.1f}s 崩: {type(e).__name__}')
                return ('CRASH', dt)
            if k == 0 and do_play:
                pg.ev(PLAY)
            if k in (2, 6, 11):
                try:
                    print(f'  [{label}] {int((k+1)*1.5)}s geo:', pg.ev(GEO))
                except Exception:
                    pass
        print(f'  [{label}] ✅ 18s 存活')
        return ('OK', time.time() - t_click)
    except Exception as e:
        print(f'  [{label}] ❌ 早期崩: {type(e).__name__} {str(e)[:50]}')
        return ('EARLY', 0)
    finally:
        if pg is not None:
            try:
                cdp_helper.release_page(pg)
            except Exception:
                pass
        Get = None
        time.sleep(3)


print('=== A. 不播 idle1，只切 tab 轮询 ===')
rA = run('A_noplay', False)

print('\n=== B. 播 idle1 + 轮询 ===')
rB = run('B_play', True)

print('\n' + '=' * 60)
print('A 不播: %s %.1fs' % rA)
print('B 播:   %s %.1fs' % rB)