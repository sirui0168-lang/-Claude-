#!/bin/bash
# 启动英语口语陪练系统

cd "$(dirname "$0")"

# 设置环境变量（如果没有设置）
if [ -z "$ANTHROPIC_AUTH_TOKEN" ]; then
    echo "请先设置 ANTHROPIC_AUTH_TOKEN 环境变量"
    echo "export ANTHROPIC_AUTH_TOKEN=\"your_api_key\""
    exit 1
fi

# 安装依赖
if [ ! -d "venv" ]; then
    echo "创建虚拟环境..."
    python3 -m venv venv
fi

source venv/bin/activate

pip install -r requirements.txt --quiet

echo "启动服务器..."
python main.py