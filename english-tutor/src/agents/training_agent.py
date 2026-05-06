"""
训练 Agent - 生成定制化微练习
"""

import json
import httpx
from typing import List, Dict, Optional, Any
from datetime import datetime

from config import config
from database import db

EXERCISE_TYPES = {
    "sentence_building": "造句练习",
    "replacement": "替换练习", 
    "retelling": "场景复述"
}

class TrainingAgent:
    """训练 Agent"""
    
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
            raise Exception(f"API Error: {response.status_code}")
        
        result = response.json()
        return result["content"][0]["text"]
    
    def generate_daily_exercises(self, user_id: int) -> List[Dict[str, Any]]:
        """生成每日训练计划"""
        # 获取用户薄弱点
        weak_points = db.get_user_weak_points(user_id, limit=10)
        
        # 获取今日已完成练习
        today_exercises = db.get_daily_exercises(user_id, limit=5)
        completed_ids = [e.id for e in today_exercises if e.completed]
        
        # 如果已完成足够练习
        if len(completed_ids) >= config.daily_exercises_limit:
            return []
        
        # 生成新练习
        exercises = []
        for wp in weak_points[:config.daily_exercises_limit]:
            if wp.mastery_level >= 0.8:
                continue  # 已掌握，跳过
            
            # 根据薄弱点类型生成练习
            exercise_type = self._determine_exercise_type(wp.category)
            content = self._generate_exercise_content(wp, exercise_type)
            
            if content:
                exercise_id = db.create_exercise(
                    user_id=user_id,
                    weak_point_id=wp.id,
                    exercise_type=exercise_type,
                    content=content
                )
                exercises.append({
                    "id": exercise_id,
                    "type": exercise_type,
                    "type_name": EXERCISE_TYPES.get(exercise_type, exercise_type),
                    "content": content,
                    "category": wp.category,
                    "point_type": wp.point_type
                })
        
        return exercises
    
    def _determine_exercise_type(self, category: str) -> str:
        """根据薄弱点类别确定练习类型"""
        type_map = {
            "grammar": "sentence_building",
            "vocabulary": "replacement",
            "expression": "retelling",
            "coherence": "retelling"
        }
        return type_map.get(category, "sentence_building")
    
    def _generate_exercise_content(self, weak_point, exercise_type: str) -> str:
        """生成练习内容"""
        prompt_templates = {
            "sentence_building": f"""Create a grammar exercise based on this weak point: {weak_point.point_type}
Focus on helping the user practice the correct grammar structure.
Return in format:
Instruction: [What to do]
Sentence: [The sentence to practice]
Answer: [The correct answer]
Tips: [Grammar tips]""",
            
            "replacement": f"""Create a vocabulary exercise based on: {weak_point.point_type}
Help the user practice more appropriate word choices.
Return in format:
Instruction: [What to do]
Original: [A sentence with the issue]
Options: [A, B, C, D] - four word choices
Correct: [The best choice and why]
Note: [Usage notes]""",
            
            "retelling": f"""Create a retelling exercise based on: {weak_point.point_type}
Help the user practice expressing ideas more naturally.
Return in format:
Scenario: [A situation description]
Context: [Background info]
Task: [What to say/reply]
Key points: [2-3 key elements to include]
Example response: [A good answer]"""
        }
        
        prompt = prompt_templates.get(exercise_type, prompt_templates["sentence_building"])
        
        messages = [
            {"role": "user", "content": prompt}
        ]
        
        try:
            response = self._call_claude(messages)
            return response.strip()
        except Exception as e:
            return f"Exercise for {weak_point.point_type}\n[Auto-generated basic exercise]"
    
    def check_answer(self, exercise_id: int, user_answer: str) -> Dict[str, Any]:
        """检查练习答案"""
        exercise = db.get_exercise_by_id(exercise_id)
        if not exercise:
            return {"correct": False, "feedback": "Exercise not found"}
        
        # 调用 Claude 判断答案
        evaluation_prompt = f"""Evaluate this exercise answer:

Exercise: {exercise.content}

User's Answer: {user_answer}

Determine if the answer is correct and provide feedback.
Return JSON:
{{"correct": true/false, "feedback": "explanation", "score": 0-100}}"""
        
        messages = [{"role": "user", "content": evaluation_prompt}]
        
        try:
            response = self._call_claude(messages)
            
            # 解析结果
            import re
            json_match = re.search(r'\{[^{}]*"[^{}]*\}', response, re.DOTALL)
            if json_match:
                start = response.find('{')
                end = response.rfind('}') + 1
                result = json.loads(response[start:end])
                
                correct = result.get("correct", False)
                feedback = result.get("feedback", "")
                
                # 更新练习状态
                db.complete_exercise(exercise_id, correct)
                
                return {
                    "correct": correct,
                    "feedback": feedback,
                    "score": result.get("score", 80 if correct else 60)
                }
        except Exception as e:
            pass
        
        # 简单判断（如果解析失败）
        is_correct = len(user_answer) > 10  # 简单启发式
        db.complete_exercise(exercise_id, is_correct)
        
        return {
            "correct": is_correct,
            "feedback": "Good job!" if is_correct else "Please try again",
            "score": 80 if is_correct else 60
        }
    
    def get_recommended_scenario(self, user_id: int) -> Optional[str]:
        """获取推荐场景（基于薄弱点）"""
        weak_points = db.get_user_weak_points(user_id, limit=3)
        
        if not weak_points:
            return None
        
        # 根据薄弱点推荐场景
        category_scenarios = {
            "grammar": ["job_interview", "business_negotiation"],
            "vocabulary": ["daily_shopping", "social_networking"],
            "expression": ["business_negotiation", "travel_service"],
            "coherence": ["job_interview", "social_networking"]
        }
        
        # 找最弱的类别
        weakest = min(weak_points, key=lambda x: x.mastery_level)
        scenarios = category_scenarios.get(weakest.category, ["job_interview"])
        
        import random
        return random.choice(scenarios)
    
    def get_daily_summary(self, user_id: int) -> Dict[str, Any]:
        """获取每日训练总结"""
        today_exercises = db.get_daily_exercises(user_id, limit=10)
        weak_points = db.get_user_weak_points(user_id, limit=5)
        
        completed = [e for e in today_exercises if e.completed]
        correct = [e for e in completed if e.correct]
        
        return {
            "date": datetime.now().strftime("%Y-%m-%d"),
            "total_exercises": len(today_exercises),
            "completed": len(completed),
            "correct": len(correct),
            "accuracy": round(len(correct) / len(completed) * 100, 1) if completed else 0,
            "remaining": config.daily_exercises_limit - len(completed),
            "focus_points": [
                {"type": wp.point_type, "mastery": round(wp.mastery_level * 100)}
                for wp in weak_points[:3]
            ]
        }

    def get_exercise_by_id(self, exercise_id: int):
        """获取练习详情"""
        from database import Exercise
        conn = db.get_connection()
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute('SELECT * FROM exercises WHERE id = ?', (exercise_id,))
        row = c.fetchone()
        conn.close()
        if row:
            return Exercise(**dict(row))
        return None

# 全局实例
training_agent = TrainingAgent()