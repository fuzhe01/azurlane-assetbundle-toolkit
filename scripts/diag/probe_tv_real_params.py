"""查 d27 越界后，真正驱动电视画面的参数（Param68/28/200 + DIANHU/JLF）如何响应。"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag')
sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

CUT = r"""(function(){var tl=document.getElementById('mTabs');if(!tl)return 'NO';
for(var i=0;i<tl.children.length;i++){var c=tl.children[i];
if(c.dataset&&c.dataset.k==='live2d'&&!c.classList.contains('dis')){
if(c.classList.contains('on'))return 'A';c.click();return 'OK';}}return 'NO_TAB';})()"""

READ = r"""(function(){
  var r=window.__l2ModelRef&&window.__l2ModelRef();
  var cm=r&&r.internalModel&&r.internalModel.coreModel;
  if(!cm) return JSON.stringify({err:'NO_CORE'});
  var names=['touch_drag27','Param68','Param28','Param200','Param53','Param29',
             'DIANHU4','DIANHU5','DIANHU10','DIANHU11','JLF13','JLF14','JLF15'];
  var o={};
  for(var k=0;k<names.length;k++){
    var n=names[k];
    var i=-1;
    try{ i=cm.getParameterIndex(n); }catch(e){}
    o[n]= i>=0? +cm.getParameterValueByIndex(i).toFixed(3): null;
  }
  return JSON.stringify(o);})()"""

SET27 = r"""(function(v){
  var cm=window.__l2ModelRef().internalModel.coreModel;
  var i=cm.getParameterIndex('touch_drag27');
  if(i<0) return 'NO';
  cm._parameterValues[i]=v;
  return 'OK';
})(__V__)"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='tvparam')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)
    pg.ev("(function(){window.__l2RangePatchRefresh&&window.__l2RangePatchRefresh();return 1})()")
    time.sleep(1)
    print(f'{"d27":>4s}  ' + '  '.join(f'{n[:9]:>9s}' for n in
          ('P68', 'P28', 'P200', 'P53', 'P29', 'DH4', 'DH5', 'DH10', 'DH11', 'JLF13', 'JLF14', 'JLF15')))
    print('-' * 130)
    for v in range(0, 7):
        pg.ev(SET27.replace('__V__', str(v)))
        time.sleep(1.5)
        s = pg.ev(READ)
        if isinstance(s, str):
            try:
                s = json.loads(s)
            except Exception:
                continue
        vals = [s.get(k) for k in ('Param68', 'Param28', 'Param200', 'Param53', 'Param29',
                                   'DIANHU4', 'DIANHU5', 'DIANHU10', 'DIANHU11',
                                   'JLF13', 'JLF14', 'JLF15')]
        print(f'{v:>4d}  ' + '  '.join(f'{(str(x) if x is not None else "-"):>9s}' for x in vals))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass