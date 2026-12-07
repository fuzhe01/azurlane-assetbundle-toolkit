"""验收：参数·部件面板能正常构建（idName 修复）。

判据：
- P1 点击 l2PanelBtn 后面板**不含**「面板构建失败」
- P2 面板含参数/部件条目（说明 buildL2Panel 跑到成功分支）
- P3 idName 在页面作用域可用（不抛 ReferenceError）
- P4 无 __l2BootErr
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4&tab=live2d'

READY = ("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
         "var g=m&&m.internalModel&&(m.internalModel.motionManager.state||{}).currentGroup;"
         "return g?1:0})()")

OPEN_PANEL = r"""(function(){try{
  var btn=document.getElementById('l2PanelBtn');
  if(!btn) return JSON.stringify({err:'l2PanelBtn 不存在'});
  btn.click();
  var pn=document.getElementById('l2panel');
  if(!pn) return JSON.stringify({err:'l2panel 不存在'});
  var html=pn.innerHTML||'';
  var fail=html.indexOf('面板构建失败')>=0;
  var msg='';
  if(fail){ var m=html.match(/面板构建失败：([^<]*)/); msg=m?m[1]:''; }
  // 统计条目数（参数/部件行的典型形态：input[type=range] 或 Param/Part 标签）
  var ctrl=pn.querySelectorAll('input[type=range],input[type=checkbox]').length;
  return JSON.stringify({
    fail: fail, msg: msg, ctrl: ctrl, len: html.length,
    hasParamWord: html.indexOf('Param')>=0 || html.indexOf('参数')>=0 || html.indexOf('部件')>=0,
    boot: window.__l2BootErr||null
  });
}catch(e){ return 'ERR:'+e; }})()"""

pg = cdp_helper.open_page(URL, win=(1400, 900), tag='panel')
ok = True
try:
    for _ in range(70):
        if str(pg.ev(READY)).strip() in ('1', 'True'):
            break
        time.sleep(1)
    time.sleep(2)
    r = pg.ev(OPEN_PANEL)
    print('结果:', r[:500])
    d = json.loads(r) if r.startswith('{') else {}
    if d.get('err'):
        ok = False
        print('  [FAIL]', d['err'])
    else:
        checks = [
            ('P1 面板不含「构建失败」', d.get('fail') is False),
            ('P2 面板有控件（参数/部件行）', (d.get('ctrl') or 0) > 0),
            ('P3 面板有参数/部件文案', d.get('hasParamWord') is True),
            ('P4 无 boot 错误', d.get('boot') is None),
        ]
        for n, good in checks:
            print(f"  [{'PASS' if good else 'FAIL'}] {n}")
            if not good:
                ok = False
        if d.get('fail'):
            print('  报错内容:', d.get('msg'))
        print(f"  面板 HTML 长度: {d.get('len')}  控件数: {d.get('ctrl')}")
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass

print('\n结论:', 'PASS' if ok else 'FAIL')
sys.exit(0 if ok else 1)