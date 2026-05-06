"""
诊断 Agent - 分析对话并生成语言能力诊断
"""

import json
import httpx
from typing import List, Dict, Optional, Any
from dataclasses import dataclass

from config import config
from database import db

@dataclass
class DiagnosisResult:
    """诊断结果"""
    grammar_score: float
    vocabulary_score: float
    expression_score: float
    coherence_score: float
    total_score: float
    errors: List[Dict]
    suggestions: List[str]

class DiagnosisAgent:
    """诊断 Agent"""
    
    def __init__(self):
        self.api_key = config.anthropic_api_key
        self.base_url = config.anthropic_base_url
        self.model = config.model
        self.weights = config.diagnosis_weights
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
            "max_tokens": 2048,
            "messages": messages
        }
        
        response = self.client.post(
            f"{self.base_url}/messages",
            headers=headers,
            json=data
        )
        
        if response.status_code != 200:
            raise Exception(f"API Error: {response.status_code}")
        
        result = response.json()
        return result["content"][0]["text"]
    
    def diagnose_conversation(self, session_id: int) -> DiagnosisResult:
        """对会话进行诊断分析"""
        session = db.get_conversation(session_id)
        if not session:
            raise ValueError(f"Session not found: {session_id}")
        
        messages = json.loads(session.messages) if session.messages else []
        
        # 构建诊断提示
        diagnosis_prompt = self._build_diagnosis_prompt(messages)
        
        messages.append({
            "role": "user",
            "content": diagnosis_prompt
        })
        
        # 调用 Claude 进行诊断
        response = self._call_claude(messages)
        
        # 解析诊断结果
        result = self._parse_diagnosis_response(response)
        
        # 保存诊断结果
        db.save_diagnosis(
            user_id=session.user_id,
            session_id=session_id,
            grammar=result.grammar_score,
            vocabulary=result.vocabulary_score,
            expression=result.expression_score,
            coherence=result.coherence_score,
            errors=result.errors,
            suggestions=result.suggestions
        )
        
        # 更新薄弱点
        self._update_weak_points(session.user_id, result.errors)
        
        return result
    
    def _build_diagnosis_prompt(self, messages: List[Dict]) -> str:
        """构建诊断提示"""
        # 提取对话内容
        dialogue = []
        for m in messages:
            if m.get("role") in ["user", "assistant"]:
                role = "Learner" if m.get("role") == "user" else "AI Partner"
                dialogue.append(f"{role}: {m.get('content', '')}")
        
        dialogue_text = "\n".join(dialogue)
        
        return f"""Please analyze this English conversation from four dimensions and provide detailed feedback in JSON format:

DIALOGUE:
{dialogue_text}

Please analyze and return a JSON object with these fields:
- grammar_score (0-100): Grammar accuracy
- vocabulary_score (0-100): Word choice and word power
- expression_score (0-100): How natural and idiomatic the expressions are
- coherence_score (0-100): Logical flow and connection of ideas
- errors: Array of error objects with {{"type": "grammar/vocabulary/expression/coherence", "original": "...", "corrected": "...", "explanation": "..."}}
- suggestions: Array of improvement suggestions

Return ONLY valid JSON."""
    
    def _parse_diagnosis_response(self, response: str) -> DiagnosisResult:
        """解析诊断响应"""
        try:
            # 提取 JSON
            json_str = self._extract_json(response)
            data = json.loads(json_str)
            
            grammar = float(data.get("grammar_score", 70))
            vocabulary = float(data.get("vocabulary_score", 70))
            expression = float(data.get("expression_score", 70))
            coherence = float(data.get("coherence_score", 70))
            
            total = (grammar * self.weights["grammar"] + 
                    vocabulary * self.weights["vocabulary"] +
                    expression * self.weights["expression"] + 
                    coherence * self.weights["coherence"])
            
            return DiagnosisResult(
                grammar_score=grammar,
                vocabulary_score=vocabulary,
                expression_score=expression,
                coherence_score=coherence,
                total_score=round(total, 1),
                errors=data.get("errors", []),
                suggestions=data.get("suggestions", [])
            )
        except Exception as e:
            # 如果解析失败，返回默认值
            return DiagnosisResult(
                grammar_score=75,
                vocabulary_score=75,
                expression_score=75,
                coherence_score=75,
                total_score=75.0,
                errors=[],
                suggestions=["Keep practicing to improve your English!"]
            )
    
    def _extract_json(self, text: str) -> str:
        """从文本中提取 JSON"""
        # 尝试找到 JSON 块
        import re
        json_match = re.search(r'\{[^{}]*"[^{}]*\}', text, re.DOTALL)
        if json_match:
            # 找到完整 JSON 对象
            start = text.find('{')
            end = text.rfind('}') + 1
            return text[start:end]
        return text
    
    def _update_weak_points(self, user_id: int, errors: List[Dict]):
        """更新用户薄弱点"""
        for error in errors:
            error_type = error.get("type", "")
            original = error.get("original", "")
            
            if error_type and original:
                # 简化为错误类型描述
                point_type = self._simplify_error(original, error_type)
                db.update_weak_point(user_id, error_type, point_type)
    
    def _simplify_error(self, original: str, error_type: str) -> str:
        """简化错误描述"""
        # 取前50个字符作为错误标识
        return f"{error_type}: {original[:50]}..."
    
    def get_user_profile(self, user_id: int) -> Dict[str, Any]:
        """获取用户语言能力图谱"""
        diagnoses = db.get_user_diagnoses(user_id, limit=20)
        weak_points = db.get_user_weak_points(user_id, limit=10)
        stats = db.get_user_stats(user_id)
        
        # 计算平均分
        if diagnoses:
            avg_grammar = sum(d.grammar_score for d in diagnoses) / len(diagnoses)
            avg_vocabulary = sum(d.vocabulary_score for d in diagnoses) / len(diagnoses)
            avg_expression = sum(d.expression_score for d in diagnoses) / len(diagnoses)
            avg_coherence = sum(d.coherence_score for d in diagnoses) / len(diagnoses)
        else:
            avg_grammar = avg_vocabulary = avg_expression = avg_coherence = 0
        
        return {
            "user_id": user_id,
            "total_sessions": stats.get("total_sessions", 0),
            "avg_score": stats.get("avg_score", 0),
            "capabilities": {
                "grammar": round(avg_grammar, 1),
                "vocabulary": round(avg_vocabulary, 1),
                "expression": round(avg_expression,1),
                "coherence": round(avg_coherence, 1)
            },
            "weak_points": [
                {
                    "id": wp.id,
                    "category": wp.category,
                    "type": wp.point_type,
                    "mastery": round(wp.mastery_level * 100, 1),
                    "occurrences": wp.occurrence_count
                }
                for wp in weak_points
            ],
            "weekly_exercises": stats.get("weekly_exercises", 0)
        }

# 全局实例
diagnosis_agent = DiagnosisAgent()