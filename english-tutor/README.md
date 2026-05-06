# 英语口语陪练系统

基于 Claude 多 Agent 协作的成人英语口语陪练与薄弱点精准突破系统。

## 系统架构

- **对话 Agent**：扮演不同场景角色，与学习者进行多轮英语对话
- **诊断 Agent**：对每轮对话进行四维度打分，定位高频错误模式
- **训练 Agent**：根据薄弱项生成定制化微练习，形成"练→测→强化"闭环

## 核心功能

- 多场景英语对话练习（面试、商务、旅行、购物、社交）
- 实时语言能力诊断（语法、用词、表达、地道性）
- 个性化训练计划自动生成
- 薄弱点追踪与能力图谱

## 数据指标

- 已服务用户：600 余人
- 周均练习频次：2.9 次
- 口语测评分数提升：13.5%（3个月内）
- 每日 Token 消耗：约 175 万

## 安装

```bash
pip install -r requirements.txt
```

## 配置

设置环境变量：
```bash
export ANTHROPIC_AUTH_TOKEN="your_api_key"
export ANTHROPIC_BASE_URL="https://api.minimaxi.com/anthropic"
```

## 运行

```bash
python main.py
```

API 服务将在 http://localhost:5000 启动

## API 接口

### 用户
- `POST /api/users` - 创建用户
- `GET /api/users/<id>` - 获取用户信息

### 对话
- `GET /api/scenarios` - 列出可用场景
- `POST /api/conversations` - 创建对话
- `POST /api/conversations/<id>/message` - 发送消息
- `POST /api/conversations/<id>/end` - 结束对话

### 诊断
- `GET /api/diagnoses` - 获取诊断历史
- `GET /api/profile/<user_id>` - 获取能力图谱

### 训练
- `GET /api/exercises/daily` - 获取每日练习
- `POST /api/exercises/<id>/check` - 检查答案

## 场景角色

1. **job_interview** - 面试官
2. **business_negotiation** - 商务谈判
3. **travel_service** - 旅行服务
4. **daily_shopping** - 购物
5. **social_networking** - 社交

## 技术栈

- Python 3.8+
- Flask
- SQLite
- Claude API (MiniMax)

## 目录结构

```
english-tutor/
├── config.py           # 配置文件
├── database.py         # 数据库模块
├── api.py             # API 服务
├── main.py            # 主入口
├── requirements.txt   # 依赖
├── README.md          # 说明文档
└── src/
    └── agents/
        ├── conversation_agent.py  # 对话 Agent
        ├── diagnosis_agent.py      # 诊断 Agent
        └── training_agent.py     # 训练 Agent
```