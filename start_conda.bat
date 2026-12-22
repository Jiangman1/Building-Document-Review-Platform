@echo off
chcp 936 >nul
setlocal enabledelayedexpansion
title 智审云筑 - 建筑文档RAG智能审查系统 (Conda: torch_cpu)
cd /d %~dp0

echo ============================================
echo   智审云筑 一键启动 (Conda torch_cpu 环境)
echo ============================================
echo.

REM ============ 0) 激活 conda torch_cpu 环境 ============
echo [0/5] 激活 Conda 环境: torch_cpu ...
call E:\soft\anaconda3\Scripts\activate.bat torch_cpu
if errorlevel 1 (
    echo [错误] 无法激活 torch_cpu 环境，请检查 Conda 安装路径
    pause
    exit /b 1
)
echo       Conda 环境已激活: torch_cpu
echo.

REM ============ 1) 检查并安装缺失依赖 ============
echo [1/5] 检查项目依赖...
python -c "import streamlit, pymupdf, docx, pypdf, faiss, openai, requests; print('deps_ok')" 2>nul
if errorlevel 1 (
    echo       检测到缺失依赖，正在安装...
    pip install streamlit pymupdf python-docx pypdf faiss-cpu openai requests pytest -i https://pypi.tuna.tsinghua.edu.cn/simple
    if errorlevel 1 (
        echo [错误] 依赖安装失败，请手动执行:
        echo   pip install streamlit pymupdf python-docx pypdf faiss-cpu openai requests pytest
        pause
        exit /b 1
    )
    echo       依赖安装完成
) else (
    echo       依赖完整，无需安装
)
echo.

REM ============ 2) 创建 .env 配置文件 ============
echo [2/5] 检查环境配置...
if not exist ".env" (
    if exist ".env.example" (
        copy ".env.example" ".env" >nul
        echo       已从 .env.example 创建 .env 配置文件
        echo       请按需编辑 .env 修改大模型/嵌入等配置
    ) else (
        echo       [警告] 未找到 .env.example，将使用默认配置
    )
) else (
    echo       .env 配置文件已存在
)
echo.

REM ============ 3) 初始化知识库（仅首次或语料更新时）============
echo [3/5] 检查知识库...
if not exist "db\zhiyun.db" (
    echo       数据库不存在，开始构建知识库索引...
    python build_kb.py
    if errorlevel 1 (
        echo       [警告] 知识库构建出错，请检查 data\knowledge_base 目录
    )
) else (
    echo       数据库已存在，跳过知识库构建
    echo       如需重建: python build_kb.py
)
echo.

REM ============ 清理残留进程，防止端口占用误报 ============
echo       清理可能残留的 Flask/Streamlit 进程...
call :kill_port 5000
call :kill_port 18501
timeout /t 1 /nobreak >nul

REM ============ 4) 启动 Flask 后端 ============
echo [4/5] 启动 Flask 后端 (端口 5000)...
start "智审云筑-Flask后端" cmd /k "call E:\soft\anaconda3\Scripts\activate.bat torch_cpu && cd /d %~dp0 && python -m app.server"

REM ============ 5) 等待后端就绪并启动 Streamlit 前端 ============
echo [5/5] 等待后端就绪 (最长 60 秒)...
set waited=0
:wait_flask
timeout /t 1 /nobreak >nul
python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/api/health', timeout=2)" >nul 2>&1
if errorlevel 1 (
    set /a waited=waited+1
    if !waited! GEQ 60 goto flask_timeout
    goto wait_flask
)
echo       后端已就绪 (用时 !waited! 秒)
echo       启动 Streamlit 前端 (端口 18501)...
start "智审云筑-Streamlit前端" cmd /k "call E:\soft\anaconda3\Scripts\activate.bat torch_cpu && cd /d %~dp0 && python -m streamlit run app\ui.py --server.port 18501 --server.headless true"

echo.
echo ============================================
echo   启动完成! 请在浏览器访问:
echo.
echo   前端界面:  http://127.0.0.1:18501
echo   后端接口:  http://127.0.0.1:5000
echo   默认账号:  admin / admin123
echo.
echo   关闭服务: 直接关闭弹出的两个命令行窗口
echo   重建知识库: python build_kb.py
echo   修改配置:  编辑 .env 文件
echo ============================================
echo.
pause
exit /b 0

:flask_timeout
echo [错误] Flask 后端 60 秒内未就绪，请检查 app/server.py 日志或端口 5000 占用情况
pause
exit /b 1

:kill_port
for /f "tokens=5" %%p in ('netstat -ano ^| findstr "%~1"') do (
    echo       发现端口 %~1 被 PID %%p 占用，正在结束...
    taskkill /F /PID %%p >nul 2>&1
)
exit /b 0
