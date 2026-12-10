
(function(){
  var out = {};
  try{
    var mr = window.__l2ModelRef ? window.__l2ModelRef() : null;
    var am = window.__l2ApplyModel || null;
    out.hasModelRef = !!mr;
    out.hasApplyModel = !!am;
    out.sameObject = !!(mr && am && mr === am);

    if(mr){
      out.modelRef = {
        ctor: (mr.constructor && mr.constructor.name) || '?',
        sx: mr.scale && mr.scale.x,
        sy: mr.scale && mr.scale.y,
        x: mr.x, y: mr.y,
        hasInternal: !!mr.internalModel,
        hasScaleSet: !!(mr.scale && mr.scale.set)
      };
    }
    if(am){
      out.applyModel = {
        ctor: (am.constructor && am.constructor.name) || '?',
        sx: am.scale && am.scale.x,
        x: am.x, y: am.y,
        hasInternal: !!am.internalModel
      };
    }

    /* 遍历 stage 所有 children，看谁有非 1 的 scale */
    var st = null;
    try{ st = window.l2State && l2State.app && l2State.app.stage; }catch(e){}
    if(st && st.children){
      out.stageN = st.children.length;
      out.children = [];
      for(var i = 0; i < st.children.length; i++){
        var c = st.children[i];
        out.children.push({
          i: i,
          ctor: (c.constructor && c.constructor.name) || '?',
          sx: c.scale && c.scale.x,
          x: c.x, y: c.y,
          sameAsModelRef: !!(mr && c === mr),
          sameAsApply: !!(am && c === am)
        });
      }
    }else{
      out.stage = 'unavailable';
    }

    out.applyCalls = window.__applyCalls || 0;
    out.refitCalls = window.__refitCalls || 0;
    out.applyDbg = window.__applyDbg || null;
    out.applyBail = window.__applyBail || null;
    out.baseK = (typeof baseK !== 'undefined') ? baseK : 'n/a';
  }catch(e){
    out.err = String(e).slice(0, 200);
  }
  return JSON.stringify(out);
})()
