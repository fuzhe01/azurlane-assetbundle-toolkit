# D18 语音点击路径边界澄清（2026-12-10）

## 新发现：L2869 语音点击不在 Live2D 路径上

```
mountSkinVoice(barEl, clickEl, keyOf) 的三个调用点：
  L1577  静态立绘视图：clickEl = imgStage   ✅ 有语音点击
  L20806 Spine 视图：  clickEl = cv         ✅ 有语音点击
  L1582  Live2D 视图： renderLive2D(curShip, sk) —— **没有调用 mountSkinVoice**
```

⇒ 我修的 L2869（mountSkinVoice 里的 clickEl 判定）影响的是
   **静态立绘 + Spine**，不是 Live2D。
⇒ D18 主路径（__l2ClickRule，L19475）才是 Live2D 的点击判定，已验证 PASS。

## 这对验证的影响

```
音频点击判据必须在**静态立绘视图**测（imgStage），
不能在 Live2D 视图测 —— 那里没有语音点击 handler。

判据载荷（非状态标签）：
  阳性：imgStage 上短按（dx=0, held=100ms）→ 出现新字幕 / 音频请求
  阴性A：拖 30px → 无新字幕
  阴性B：长按 600ms → 无新字幕
  边界：29px 触发 / 30px 不触发
```

## 当前 D18 验证状态（诚实）

```
✅ 主路径（Live2D __l2ClickRule）：6/6 PASS，CDP 真实事件，载荷判据
❌ 语音路径（静态立绘/Spine L2869）：尚未做运行时判据
   —— 且要在正确的视图（静态立绘）验证，不是 Live2D
```

技能: 无新增（边界澄清写入本文件）