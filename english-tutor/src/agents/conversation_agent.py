"""
对话 Agent - 扮演不同场景角色与学习者进行英语对话
"""

import json
import httpx
from typing import List, Dict, Optional, Any
from datetime import datetime

from config import config
from database import db

# 场景角色定义
SCENARIOS = {
    "job_interview": {
        "name": "Interviewer",
        "role_prompt": """You are a professional HR interviewer conducting a job interview. 
Ask relevant questions about the candidate's experience, skills, and career goals.
Keep the conversation natural and professional. Respond in English only.""",
        "initial_greeting": "Hello, thank you for coming in today. Please have a seat. I'm [Name], and I'll be conducting your interview. Could you start by telling me a little about yourself?"
    },
    "business_negotiation": {
        "name": "Business Partner",
        "role_prompt": """You are a professional business partner discussing a potential partnership or contract.
Be polite but firm in negotiations. Ask about terms, timelines, and expectations.
Keep the conversation professional. Respond in English only.""",
        "initial_greeting": "Good morning, thank you for meeting with me today. I hope you had a good trip. Let's discuss the partnership proposal you sent over."
    },
    "travel_service": {
        "name": "Service Staff",
        "role_prompt": """You are a helpful service staff member at an airport, hotel, or tourist destination.
Be friendly and accommodating. Help with directions, bookings, or recommendations.
Keep the conversation helpful and clear. Respond in English only.""",
        "initial_greeting": "Welcome! How may I assist you today? Are you looking for directions, reservations, or general information?"
    },
    "daily_shopping": {
        "name": "Shop Assistant",
        "role_prompt": """You are a friendly shop assistant helping a customer.
Ask about preferences, suggest products, and help with sizing or options.
Be patient and helpful. Respond in English only.""",
        "initial_greeting": "Hello! Welcome to our store. Is there anything I can help you find today?"
    },
    "social_networking": {
        "name": "New Acquaintance",
        "role_prompt": """You are a friendly person at a social event or gathering.
Make casual conversation, ask about interests, work, and hobbies.
Keep it light and natural. Respond in English only.""",
        "initial_greeting": "Hi there! I don't think we've met before. I'm [Name]. What brings you to this event?"
    }
}

class ConversationAgent:
    """对话 Agent"""
    
    def __init__(self):
        self.api_key = config.anthropic_api_key
        self.base_url = config.anthropic_base_url
        self.model = config.model
        self.client = httpx.Client(timeout=60.0)
    
    def _call_claude(self, messages: List[Dict]) -> str:
        """调用 Claude API"""
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json"
        }
        
        data = {
            "model": self.model,
            "max_tokens": 1024,
            "messages": messages
        }
        
        response = self.client.post(
            f"{self.base_url}/messages",
            headers=headers,
            json=data
        )
        
        if response.status_code != 200:
            raise Exception(f"API Error: {response.status_code} - {response.text}")
        
        result = response.json()
        return result["content"][0]["text"]
    
    def create_session(self, user_id: int, scenario: str) -> int:
        """创建新的对话会话"""
        # 验证场景
        if scenario not in SCENARIOS:
            raise ValueError(f"Unknown scenario: {scenario}")
        
        # 创建数据库记录
        session_id = db.create_conversation(user_id, scenario)
        
        # 初始化对话
        scenario_info = SCENARIOS[scenario]
        initial_message = {
            "role": "system",
            "content": scenario_info["role_prompt"]
        }
        
        # 保存初始消息
        db.add_message(session_id, "system", scenario_info["role_prompt"])
        
        # 生成开场白
        messages = [
            {"role": "system", "content": scenario_info["role_prompt"]},
            {"role": "user", "content": scenario_info["initial_greeting"]}
        ]
        
        response = self._call_claude(messages)
        
        # 保存 AI 响应
        db.add_message(session_id, "assistant", response)
        
        return session_id
    
    def send_message(self, session_id: int, user_message: str) -> str:
        """发送用户消息并获取 AI 回复"""
        session = db.get_conversation(session_id)
        if not session:
            raise ValueError(f"Session not found: {session_id}")
        
        # 获取场景信息
        scenario_info = SCENARIOS.get(session.scenario, SCENARIOS["job_interview"])
        
        # 构建消息历史
        messages = json.loads(session.messages) if session.messages else []
        
        # 添加用户消息
        db.add_message(session_id, "user", user_message)
        messages.append({"role": "user", "content": user_message})
        
        # 如果有薄弱点，可以在这里注入触发语境
        weak_points = db.get_user_weak_points(session.user_id, limit=3)
        if weak_points and len(messages) > 3:
            # 在系统提示中加入薄弱点触发提示
            trigger_prompt = self._build_trigger_prompt(weak_points)
            if trigger_prompt:
                messages[0] = {
                    "role": "system", 
                    "content": scenario_info["role_prompt"] + trigger_prompt
                }
        
        # 调用 Claude
        response = self._call_claude(messages)
        
        # 保存 AI 响应
        db.add_message(session_id, "assistant", response)
        
        return response
    
    def _build_trigger_prompt(self, weak_points: List) -> str:
        """构建触发薄弱点的提示"""
        if not weak_points:
            return ""
        
        trigger_parts = []
        for wp in weak_points[:2]:  # 最多触发2个薄弱点
            if wp.mastery_level < 0.5:
                trigger_parts.append(f"- Focus on '{wp.point_type}' errors")
        
        if trigger_parts:
            return "\n\n[Dialects Focus]: " + "\n".join(trigger_parts)
        return ""
    
    def end_session(self, session_id: int) -> Dict[str, Any]:
        """结束对话会话"""
        session = db.get_conversation(session_id)
        if not session:
            raise ValueError(f"Session not found: {session_id}")
        
        # 统计消息数量
        messages = json.loads(session.messages) if session.messages else []
        message_count = len([m for m in messages if m.get("role") in ["user", "assistant"]])
        
        # 更新用户统计
        db.update_user_stats(session.user_id, tokens_used=message_count * 2000)  # 估算
        
        return {
            "session_id": session_id,
            "scenario": session.scenario,
            "message_count": message_count,
            "duration": (datetime.now() - datetime.fromisoformat(session.created_at)).seconds
        }
    
    def get_conversation_history(self, session_id: int) -> List[Dict]:
        """获取对话历史"""
        session = db.get_conversation(session_id)
        if not session:
            return []
        return json.loads(session.messages) if session.messages else []
    
    def list_scenarios(self) -> List[Dict[str, str]]:
        """列出可用场景"""
        return [
            {"id": key, "name": info["name"]} 
            for key, info in SCENARIOS.items()
        ]

# 全局实例
conversation_agent = ConversationAgent()