@echo off
chcp 936 >nul
title 智审云筑 - 部署初始化
cd /d %~dp0

echo ============================================
echo   智审云筑 部署脚本（首次部署用）
echo ============================================

echo [1/5] 创建虚拟环境...
if not exist venv (
    python -m venv venv
)

echo [2/5] 安装依赖（清华镜像）...
E:\soft\anaconda3\envs\torch_cpu\python.exe -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple

echo [3/5] 复制环境配置模板...
if not exist .env (
    copy .env.example .env >nul
    echo   已生成 .env，请按需修改 DEEPSEEK_API_KEY 等配置
)

echo [4/5] 构建知识库索引...
E:\soft\anaconda3\envs\torch_cpu\python.exe build_kb.py

echo [5/5] 部署完成！
echo.
echo 后续启动请运行 start_all.bat
echo.
pause
