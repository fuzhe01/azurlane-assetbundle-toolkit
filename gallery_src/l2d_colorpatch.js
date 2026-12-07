/* ===================== Live2D Cubism 4.2 颜色补丁 =====================
 *
 * ## 问题（2026-12-08，用户报「部分 live2d 颜色错误」）
 * `vendor/live2d/pixi-live2d-display-cubism4.min.js` 是 **0.4.0**，
 * 其渲染器对应 **Cubism 4.0**，片元着色器**没有** `u_multiplyColor` / `u_screenColor`
 * （实测：文件里 `multiplyColor` 出现 0 次）。
 *
 * Cubism **4.2** 引入「按部件的乘法色(multiply) + 滤色(screen)」：
 * moc3 v4 的关键帧颜色由 Core 在 `update()` 算进
 * `model._model.drawables.multiplyColors / screenColors`（Float32Array，每 drawable 4 分量）。
 * 调色板换色、特效件着色都靠它。
 *
 * ## 实测证据（feiteliekaer_4，未打补丁时）
 * ```
 * multiplyColors: 1651 drawable / 6604 float，非默认值 629 个
 *   #100 rgb=(0.878,0.878,0.878)  #165 (0.925,0.933,0.996)  #211 (0.49,0.349,0.349)
 * screenColors:
 *   #100 rgb=(0.443,0.435,0.435)  #251 (0.494,0.365,0.447)  #799 (0.125,0.059,0.055)
 * ⇒ 这些颜色在 0.4.0 里**被完全忽略** ⇒ 部件呈未染色原色 ⇒ 观感"颜色错误"
 * ```
 *
 * ## 修法（三步）
 *   1. 替换 vendor 导出的片元源码常量（`PIXI.live2d.fragmentShaderSrc*`），
 *      按官方 4.2 公式加入 multiply/screen 运算。
 *   2. 复刻 `doDrawModel`，循环体内记录当前 drawable 下标。
 *   3. `setupShaderProgram` 收尾后补写两个 uniform（此时 program 仍在用）。
 *
 * ## ⚠️ 时序是本补丁的核心难点（实测两次踩坑）
 * ```
 * 坑1：只替换导出常量不够
 *   首次绘制时 CubismShader_WebGL 已用旧源编译好 program（存在 `_shaderSets`）。
 *   之后改常量不会触发重编译 ⇒ getUniformLocation('u_multiplyColor') 恒 null
 *   ⇒ 实测 104332 次调用全部落在 noLoc 分支，一次都没写进去。
 *
 * 坑2：inst.release() 清不掉
 *   实测 release() 后 `_shaderSets` 仍是 10 项，u_baseColor 有、u_multiplyColor 无。
 *
 * ⇒ 正解：**在 vendor 加载完成、任何模型开始绘制之前**替换源码。
 *   页面的 `loadLive2DRuntime()` 在 `loadScriptOnce(pixi-live2d-display)` 之后
 *   立即调用 `window.__l2InstallColorPatch()`，此时 `_shaderSets` 还是空数组，
 *   `generateShaders()` 会在首次绘制时用**已替换的源码**编译。
 *   同时保留轮询兜底与 `rebuildShaders()`（对已编译的旧 program 就地重链接）。
 * ```
 *
 * ## 无效色规则（照抄 SIREN `src/l2d/fx/colorPatches.js`，有实测依据）
 * multiply/screen 的 rgb 同时全 0 是编辑器"未设置"残留
 * （feiteliekaer_4 有 #180~184 等数百个）。官方 4.2 语义会渲成纯黑并显形，
 * 那不是作者意图 ⇒ 两边同时全 0 时回退默认色 (1,1,1) / (0,0,0)。
 *
 * ## 开关
 * `window.__l2NoColorPatch = 1` 关闭（消融对照用，验收脚本的阴性侧依赖它）。
 */
(function () {
  'use strict';

  if (window.__l2ColorPatchScriptLoaded) return;
  window.__l2ColorPatchScriptLoaded = true;

  /* 关闭开关（三个来源，任一命中即关）：
     · `?nocolorpatch=1`        —— 验收脚本用（URL 可控，最可靠）
     · `localStorage.__l2NoColorPatch=1`
     · `window.__l2NoColorPatch=1`（必须在脚本加载前设） */
  try {
    if (!window.__l2NoColorPatch) {
      if (/[?&]nocolorpatch=1\b/.test(location.search)) window.__l2NoColorPatch = 1;
      else if (localStorage.getItem('__l2NoColorPatch') === '1') window.__l2NoColorPatch = 1;
    }
  } catch (e) { /* localStorage 可能被禁 */ }

  /** 给一个片元着色器源补上 multiply/screen 运算。
   *  公式与官方 4.2 fragshadersrc*.frag 逐字一致：
   *    texColor.rgb *= u_multiplyColor.rgb
   *    texColor.rgb = texColor.rgb + u_screenColor.rgb*texColor.a - texColor.rgb*u_screenColor.rgb
   */
  function patchFrag(src) {
    if (typeof src !== 'string') return src;
    if (src.indexOf('u_multiplyColor') >= 0) return src;   // 已补过

    // 1) 声明两个 uniform
    let out = src.replace(
      /uniform\s+vec4\s+u_baseColor\s*;/,
      'uniform vec4       u_baseColor;uniform vec4       u_multiplyColor;uniform vec4       u_screenColor;'
    );
    if (out.indexOf('u_multiplyColor') < 0) return src;    // 结构不匹配

    const MUL =
      'texColor.rgb = texColor.rgb * u_multiplyColor.rgb;' +
      'texColor.rgb = (texColor.rgb + u_screenColor.rgb * texColor.a) - (texColor.rgb * u_screenColor.rgb);';

    // 2) 形态 A：无遮罩普通件
    let p = out.replace(
      /gl_FragColor\s*=\s*texture2D\s*\(\s*s_texture0\s*,\s*v_texCoord\s*\)\s*\*\s*u_baseColor\s*;/,
      'vec4 texColor = texture2D(s_texture0, v_texCoord);' + MUL +
      'vec4 _c = texColor * u_baseColor;gl_FragColor = vec4(_c.rgb, _c.a);'
    );
    if (p !== out) return p;

    // 3) 形态 B：带遮罩件
    p = out.replace(
      /vec4\s+col_formask\s*=\s*texture2D\s*\(\s*s_texture0\s*,\s*v_texCoord\s*\)\s*\*\s*u_baseColor\s*;/,
      'vec4 texColor = texture2D(s_texture0, v_texCoord);' + MUL +
      'vec4 col_formask = texColor * u_baseColor;'
    );
    if (p !== out) return p;

    // 4) setupMask（只取 alpha）→ 不动
    return src;
  }

  /** 替换 vendor 导出常量。
   *  ⚠️ 这个只对「还没编译的 set 且 generateShaders 读导出对象」的版本有效。
   * 实测 0.4.0 的 generateShaders 读的是**内部闭包变量**（`Ut/Nt/Vt/Gt/jt/Xt/zt`），
   * 所以本函数返回 0，真正的修补靠下面的 `patchGlShaderSource()`。 */
  function patchExports() {
    const L = window.PIXI && PIXI.live2d;
    if (!L) return 0;
    let n = 0;
    ['fragmentShaderSrcPremultipliedAlpha',
     'fragmentShaderSrcMaskPremultipliedAlpha',
     'fragmentShaderSrcMaskInvertedPremultipliedAlpha'].forEach(function (k) {
      const v = L[k];
      if (typeof v === 'string') {
        const nv = patchFrag(v);
        if (nv !== v) { L[k] = nv; n++; }
      }
    });
    return n;
  }

  /** 已有 program 就地重编译（应对「补丁装晚了，program 已用旧源编译」）。
   *  ⚠️ 实测：generateShaders() 用的是 vendor 内部闭包变量（Ut/Nt/Vt/Gt/jt/Xt/zt），
   *     不是导出对象属性 ⇒ 单改 `PIXI.live2d.fragmentShaderSrc*` 对已编译 program 无效。
   *     所以这里用 `gl.shaderSource` 补丁后的源码重编译。 */
  function rebuildShaders() {
    const L = window.PIXI && PIXI.live2d;
    if (!L || !L.CubismShader_WebGL) return 0;
    const inst = L.CubismShader_WebGL.getInstance && L.CubismShader_WebGL.getInstance();
    if (!inst || !inst.gl) return 0;
    const gl = inst.gl;
    const sets = inst._shaderSets || [];
    let n = 0;
    for (let i = 0; i < sets.length; i++) {
      const s = sets[i];
      const prog = s && s.shaderProgram;
      if (!prog) continue;
      if (gl.getUniformLocation(prog, 'u_multiplyColor')) continue;  // 已是新源
      // 只处理有 u_channelFlag 的（遮罩件）与无它的（普通件）；setupMask 只取 alpha
      const hasChannel = !!gl.getUniformLocation(prog, 'u_channelFlag');
      const hasTex1 = !!(s.samplerTexture1Location !== undefined && s.samplerTexture1Location !== null);
      let frag, vert;
      if (hasChannel && hasTex1) { frag = L.fragmentShaderSrcMaskPremultipliedAlpha; vert = L.vertexShaderSrcMasked; }
      else if (hasChannel) { continue; }                              // setupMask 跳过
      else { frag = L.fragmentShaderSrcPremultipliedAlpha; vert = L.vertexShaderSrc; }
      if (typeof frag !== 'string' || frag.indexOf('u_multiplyColor') < 0) continue;
      try {
        const fs = gl.createShader(gl.FRAGMENT_SHADER);
        gl.shaderSource(fs, frag); gl.compileShader(fs);
        if (!gl.getShaderParameter(fs, gl.COMPILE_STATUS)) {
          window.__l2ColorPatchErr = 'F:' + (gl.getShaderInfoLog(fs) || '').slice(0, 150);
          gl.deleteShader(fs); continue;
        }
        const vs = gl.createShader(gl.VERTEX_SHADER);
        gl.shaderSource(vs, vert); gl.compileShader(vs);
        if (!gl.getShaderParameter(vs, gl.COMPILE_STATUS)) {
          window.__l2ColorPatchErr = 'V:' + (gl.getShaderInfoLog(vs) || '').slice(0, 150);
          gl.deleteShader(fs); gl.deleteShader(vs); continue;
        }
        const np = gl.createProgram();
        gl.attachShader(np, vs); gl.attachShader(np, fs);
        gl.linkProgram(np);
        if (!gl.getProgramParameter(np, gl.LINK_STATUS)) {
          window.__l2ColorPatchErr = 'L:' + (gl.getProgramInfoLog(np) || '').slice(0, 150);
          gl.deleteShader(fs); gl.deleteShader(vs); gl.deleteProgram(np); continue;
        }
        // 换 program 并刷新该 set 缓存的所有 location
        s.shaderProgram = np;
        const refr = function (key, uname, isAttr) {
          if (s[key] === undefined) return;
          const loc = isAttr ? gl.getAttribLocation(np, uname) : gl.getUniformLocation(np, uname);
          if (loc !== null && loc !== undefined) s[key] = loc;
        };
        refr('samplerTexture0Location', 's_texture0', false);
        refr('samplerTexture1Location', 's_texture1', false);
        refr('baseColorLocation', 'u_baseColor', false);
        refr('channelFlagLocation', 'u_channelFlag', false);
        refr('clipMatrixLocation', 'u_clipMatrix', false);
        refr('mvpMatrixLocation', 'u_mvpMatrix', false);
        refr('positionLocation', 'a_position', true);
        refr('texCoordLocation', 'a_texCoord', true);
        gl.deleteShader(fs); gl.deleteShader(vs);
        n++;
      } catch (e) {
        window.__l2ColorPatchErr = String(e).slice(0, 150);
      }
    }
    return n;
  }

  /** 逐件下标记录 + uniform 落笔。 */
  function patchRenderer() {
    const L = window.PIXI && PIXI.live2d;
    if (!L || !L.CubismShader_WebGL || !L.CubismRenderer_WebGL) return false;
    const shaderProto = L.CubismShader_WebGL.prototype;
    const rendererProto = L.CubismRenderer_WebGL.prototype;
    if (shaderProto.__l2ColorPatched) return true;

    // ---- 复刻 doDrawModel，循环体记下标 ----
    rendererProto.doDrawModel = function () {
      const model = this.getModel && this.getModel();
      if (!model) return;
      this.preDraw();
      const cm = this._clippingManager;
      if (cm != null) cm.setupClippingContext(model, this);
      const cnt = model.getDrawableCount();
      const order = model.getDrawableRenderOrders();
      for (let i = 0; i < cnt; ++i) this._sortedDrawableIndexList[order[i]] = i;
      for (let i = 0; i < cnt; ++i) {
        const di = this._sortedDrawableIndexList[i];
        if (!model.getDrawableDynamicFlagIsVisible(di)) continue;
        this.setClippingContextBufferForDraw(
          cm != null ? cm.getClippingContextListForDraw()[di] : null
        );
        this.setIsCulling(model.getDrawableCulling(di));
        this.__l2DrawableIndex = di;                 // ★ 补的一行
        this.drawMesh(
          model.getDrawableTextureIndices(di),
          model.getDrawableVertexIndexCount(di),
          model.getDrawableVertexCount(di),
          model.getDrawableVertexIndices(di),
          model.getDrawableVertices(di),
          model.getDrawableVertexUvs(di),
          model.getDrawableOpacity(di),
          model.getDrawableBlendMode(di),
          model.getDrawableInvertedMaskBit(di)
        );
      }
    };

    // ---- setupShaderProgram 收尾补写 uniform ----
    const locCache = new WeakMap();
    const origSetup = shaderProto.setupShaderProgram;
    shaderProto.setupShaderProgram = function (renderer) {
      const r = origSetup.apply(this, arguments);
      if (window.__l2NoColorPatch) return r;
      const idx = renderer && renderer.__l2DrawableIndex;
      if (idx == null) { window.__l2CpNoIdx = (window.__l2CpNoIdx || 0) + 1; return r; }
      const gl = this.gl;
      if (!gl) return r;
      const prog = gl.getParameter(gl.CURRENT_PROGRAM);
      if (!prog) return r;
      let locs = locCache.get(prog);
      if (locs === undefined) {
        locs = {
          mul: gl.getUniformLocation(prog, 'u_multiplyColor'),
          scr: gl.getUniformLocation(prog, 'u_screenColor'),
        };
        locCache.set(prog, locs);
      }
      if (!locs.mul && !locs.scr) {
        window.__l2CpNoLoc = (window.__l2CpNoLoc || 0) + 1;
        return r;
      }
      const raw = renderer.getModel() && renderer.getModel()._model;
      const dr = raw && raw.drawables;
      if (!dr || !dr.multiplyColors || !dr.screenColors) return r;
      const mc = dr.multiplyColors, sc = dr.screenColors;
      let m0 = mc[idx * 4], m1 = mc[idx * 4 + 1], m2 = mc[idx * 4 + 2];
      let s0 = sc[idx * 4], s1 = sc[idx * 4 + 1], s2 = sc[idx * 4 + 2];
      // 无效色规则：两边全 0 = 编辑器未设置残留 ⇒ 回退默认色
      if (m0 === 0 && m1 === 0 && m2 === 0 && s0 === 0 && s1 === 0 && s2 === 0) {
        m0 = m1 = m2 = 1; s0 = s1 = s2 = 0;
      }
      if (locs.mul) gl.uniform4f(locs.mul, m0, m1, m2, 1);
      if (locs.scr) gl.uniform4f(locs.scr, s0, s1, s2, 1);
      window.__l2ColorPatchWrites = (window.__l2ColorPatchWrites || 0) + 1;
      return r;
    };

    shaderProto.__l2ColorPatched = true;
    return true;
  }

  /* ═══ 真正生效的一招：拦截 gl.shaderSource（照抄 SIREN 的思路）═══
     实测结论（2026-12-08，三次踩坑后确认）：
     ```
     generateShaders(){
       for(let t=0;t<10;t++) this._shaderSets.push({});
       this._shaderSets[0].shaderProgram = this.loadShaderProgram(Ut, Nt),
       this._shaderSets[1].shaderProgram = this.loadShaderProgram(Vt, Gt),   ← 普通件
       this._shaderSets[2].shaderProgram = this.loadShaderProgram(jt, Xt),   ← 遮罩件
       ...
     }
     ```
     `Ut/Vt/jt`（顶点）、`Nt/Gt/Xt/zt`（片段）都是 **vendor 内部闭包变量**。
     导出语句 `t.fragmentShaderSrcPremultipliedAlpha=Gt` 只是把它们**再挂一份到导出对象**，
     改导出对象的属性**不会**影响 `generateShaders` 实际读的 `Gt`。
     ⇒ 改导出常量无效（exportN=3 但 program 里仍无 uniform，noLoc 47051/47051）。

     ⇒ 唯一可靠的切入点：**`gl.shaderSource`**。它在编译前被调用，
        按源码文本做替换，与变量来自哪里无关。 */
  function patchGlShaderSource() {
    if (window.__l2CpGlPatched) return true;
    const L = window.PIXI && PIXI.live2d;
    if (!L || !L.CubismShader_WebGL) return false;
    const proto = L.CubismShader_WebGL.prototype;
    const origSetGl = proto.setGl;
    if (typeof origSetGl !== 'function' || origSetGl.__l2Wrapped) return false;

    proto.setGl = function (gl) {
      const r = origSetGl.apply(this, arguments);
      if (gl && !gl.__l2CpGl) {
        gl.__l2CpGl = true;
        const orig = gl.shaderSource.bind(gl);
        gl.shaderSource = function (shader, source) {
          try {
            if (!window.__l2NoColorPatch && typeof source === 'string'
                && source.indexOf('u_baseColor') >= 0) {
              const nv = patchFrag(source);
              if (nv !== source) {
                source = nv;
                window.__l2ColorPatchSrcN = (window.__l2ColorPatchSrcN || 0) + 1;
              }
            }
          } catch (e) {
            window.__l2ColorPatchErr = 'gl:' + String(e).slice(0, 120);
          }
          return orig(shader, source);
        };
        window.__l2CpGlPatched = true;
      }
      return r;
    };
    return true;
  }

  function install() {
    if (window.__l2NoColorPatch) { window.__l2ColorPatchState = 'disabled'; return false; }
    if (!window.PIXI || !PIXI.live2d) { window.__l2ColorPatchState = 'no-pixi'; return false; }
    const a = patchExports();                 // 对已挂到导出对象的源也改一份（无害）
    const b = patchRenderer();                 // 记 drawable 下标 + 写 uniform
    const g = patchGlShaderSource();           // ★ 真正的源码注入点
    if (a > 0) window.__l2ColorPatchExportN = a;
    const r = rebuildShaders();                // 对已编译的旧 program 就地重编译
    if (r > 0) window.__l2ColorPatchRebuilt = (window.__l2ColorPatchRebuilt || 0) + r;
    window.__l2ColorPatchState = (b && g) ? 'installed' : ('renderer=' + b + ',gl=' + g);
    return b && g;
  }

  /* 页面里 vendor 是 `loadScriptOnce()` **运行时动态加载**的（index.html:2773-2775），
     本文件加载时 PIXI 可能还不存在 ⇒ 暴露显式安装入口，由加载完 vendor 处调用；
     另留轮询兜底。 */
  window.__l2InstallColorPatch = function () { return install(); };

  install();
  let tries = 0;
  const timer = setInterval(function () {
    if (window.__l2ColorPatchState === 'installed' && (window.__l2ColorPatchExportN || 0) > 0) {
      clearInterval(timer);
      return;
    }
    if (++tries > 120) { clearInterval(timer); return; }
    install();
  }, 100);

  /** 诊断出口（探针判据用） */
  window.__l2ColorPatchInfo = function () {
    const L = window.PIXI && PIXI.live2d;
    const src = L && L.fragmentShaderSrcPremultipliedAlpha;
    return {
      state: window.__l2ColorPatchState,
      exportN: window.__l2ColorPatchExportN || 0,
      srcN: window.__l2ColorPatchSrcN || 0,
      glPatched: !!window.__l2CpGlPatched,
      rebuilt: window.__l2ColorPatchRebuilt || 0,
      writes: window.__l2ColorPatchWrites || 0,
      noIdx: window.__l2CpNoIdx || 0,
      noLoc: window.__l2CpNoLoc || 0,
      err: window.__l2ColorPatchErr || null,
      disabled: !!window.__l2NoColorPatch,
      shaderHasMul: typeof src === 'string' && src.indexOf('u_multiplyColor') >= 0,
      shaderHasScr: typeof src === 'string' && src.indexOf('u_screenColor') >= 0,
    };
  };
})();
