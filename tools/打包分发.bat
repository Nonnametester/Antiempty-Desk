@echo off
chcp 65001 >nul
cd /d "%~dp0\.."
set "APP_DIR=%CD%\"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0run_release.ps1"
if errorlevel 1 (
    echo [错误] 打包失败，请检查上方报错信息。
    pause
    exit /b 1
)
echo.
echo [完成] 纯净分发包、热更新包与 GitHub 源码发布包已生成在 "%APP_DIR%release" 目录：
echo   - github_repo\ （可直接推送到 GitHub 仓库的纯净源码 + AGPL-3.0 LICENSE）
echo   - AntiemptyDesk_vX.Y.Z.zip （发给用户的完整绿色纯净版 / Releases 安装包）
echo   - AntiemptyDesk_vX.Y.Z_source.zip （Releases 源码压缩包）
echo   - update_vX.Y.Z.zip + version.json （在线/本地热更新包与清单）
echo   - SHA256SUMS.txt （Releases 文件校验值）
start "" explorer.exe "%APP_DIR%release"
pause
