@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
title 智审云筑 - 建筑文档RAG智能审查系统
cd /d %~dp0

echo ============================================
echo   智审云筑 一键启动 (Flask + Streamlit)
echo ============================================
echo.

REM 设置 Python 路径：优先使用项目自带 venv，回退到系统 Python
set "PY_EXE=%~dp0venv\Scripts\python.exe"
if not exist "%PY_EXE%" (
    echo [警告] 未找到项目 venv，尝试使用系统 Python...
    where python >nul 2>&1
    if errorlevel 1 (
        echo [错误] 系统中也未找到 Python，请先安装 Python 3.10+ 或创建虚拟环境。
        echo        可运行: python -m venv venv
        pause
        exit /b 1
    )
    set "PY_EXE=python"
)
echo 使用 Python: %PY_EXE%
echo.

REM 0) 清理可能残留的旧进程，防止端口占用
echo [0/4] 检查并清理可能占用的 Flask/Streamlit 端口...
call :kill_port 5000
call :kill_port 18501
timeout /t 1 /nobreak >nul

REM 1) 初始化知识库（仅首次运行或缺失时）
echo [1/4] 检查知识库状态...
if not exist "db\zhiyun.db" (
    echo       数据库不存在，初始化并构建知识库...
    "%PY_EXE%" build_kb.py
    if errorlevel 1 (
        echo [警告] 知识库构建出现问题，请检查 data\knowledge_base 目录。
    )
) else (
    echo       数据库已存在，跳过知识库构建（如需重建: %PY_EXE% build_kb.py）
)
echo.

REM 2) 启动 Flask 后端
echo [2/4] 启动 Flask 后端 (端口 5000)...
start "智审云筑-Flask后端" cmd /k "cd /d %~dp0 && "%PY_EXE%" -m app.server"

REM 3) 等待后端就绪
echo [3/4] 等待后端就绪 (最长 60 秒)...
set waited=0
:wait_flask
timeout /t 1 /nobreak >nul
"%PY_EXE%" -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/api/health', timeout=2)" >nul 2>&1
if errorlevel 1 (
    set /a waited=waited+1
    if !waited! GEQ 60 goto flask_timeout
    goto wait_flask
)
echo       后端已就绪 (耗时 !waited! 秒)
echo.

REM 4) 启动 Streamlit 前端
echo [4/4] 启动 Streamlit 前端 (端口 18501)...
start "智审云筑-Streamlit前端" cmd /k "cd /d %~dp0 && "%PY_EXE%" -m streamlit run app/ui.py --server.port 18501 --server.headless true"

echo.
echo ============================================
echo   启动完成! 请访问以下地址:
echo.
echo   前端界面:  http://127.0.0.1:18501  (账号 admin / admin123)
echo   后端接口:  http://127.0.0.1:5000
echo.
echo   关闭服务: 直接关闭弹出的两个命令行窗口即可
echo   重建知识库: %PY_EXE% build_kb.py
echo ============================================
echo.
pause
exit /b 0

:flask_timeout
echo [错误] Flask 后端 60 秒内未就绪，请检查 app/server.py 日志或端口 5000 占用情况。
pause
exit /b 1

:kill_port
for /f "tokens=5" %%p in ('netstat -ano ^| findstr "%~1"') do (
    echo       发现端口 %~1 被 PID %%p 占用，正在结束...
    taskkill /F /PID %%p >nul 2>&1
)
exit /b 0
