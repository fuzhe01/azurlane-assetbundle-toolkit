@echo off
chcp 65001 >nul
REM ============================================================
REM 打开一个带 CDP 的独立 Edge 窗口，供 lead 读取 SIREN 差分面板
REM 你现有的 Edge 窗口不受影响
REM ============================================================
set EDGE="C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
set PROFILE=%USERPROFILE%\.dsh-siren-cdp
start "" %EDGE% ^
  --remote-debugging-port=9222 ^
  --user-data-dir="%PROFILE%" ^
  --no-first-run ^
  --new-window ^
  "http://127.0.0.1:5180/"
echo.
echo 已打开带调试端口的 Edge 窗口（端口 9222）。
echo 请在这个新窗口里操作 SIREN：选 ougen_8、切到 idle8、打开差分面板。
echo 然后告诉 lead 开始采样。
pause
