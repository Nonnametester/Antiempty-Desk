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
echo   - AntiemptyDesk_v1.0.0.zip （发给用户的完整绿色纯净版 / Releases 安装包）
echo   - AntiemptyDesk_v1.0.0_source.zip （Releases 源码压缩包）
echo   - update_v1.0.0.zip + version.json （后续热更新用）
echo   - SHA256SUMS.txt （Releases 文件校验值）
start "" explorer.exe "%APP_DIR%release"
pause
