"""
英语口语陪练系统 - 核心配置文件
"""

import os
from dataclasses import dataclass, field
from typing import List, Optional

@dataclass
class Config:
    """系统配置"""
    # API配置
    anthropic_api_key: str = os.getenv("ANTHROPIC_AUTH_TOKEN", "")
    anthropic_base_url: str = os.getenv("ANTHROPIC_BASE_URL", "https://api.minimaxi.com/anthropic")
    model: str = "MiniMax-M2.7"
    
    # 数据库配置
    db_path: str = "english_tutor.db"
    
    # 对话场景配置
    conversation_scenarios: List[str] = field(default_factory=lambda: [
        "job_interview",
        "business_negotiation", 
        "travel_service",
        "daily_shopping",
        "social_networking"
    ])
    
    # 诊断维度权重
    diagnosis_weights: dict = field(default_factory=lambda: {
        "grammar": 0.3,
        "vocabulary": 0.25,
        "expression": 0.25,
        "coherence": 0.2
    })
    
    # 训练配置
    daily_exercises_limit: int = 5
    weak_point_trigger_probability: float = 0.7
    
    # 用户数据保留天数
    data_retention_days: int = 365

config = Config()