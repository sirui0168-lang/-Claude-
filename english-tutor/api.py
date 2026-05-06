"""
英语口语陪练系统 - REST API 服务
"""

from flask import Flask, jsonify, request
from flask_cors import CORS
import os

from config import config
from database import db, User, Conversation, Diagnosis, WeakPoint, Exercise
from src.agents.conversation_agent import conversation_agent, SCENARIOS
from src.agents.diagnosis_agent import diagnosis_agent
from src.agents.training_agent import training_agent

app = Flask(__name__)
CORS(app)

# ============ 健康检查 ============

@app.route('/health', methods=['GET'])
def health_check():
    """健康检查"""
    return jsonify({
        "status": "ok",
        "timestamp": __import__('datetime').datetime.now().isoformat(),
        "service": "English Tutor API"
    })

# ============ 用户相关 ============

@app.route('/api/users', methods=['POST'])
def create_user():
    """创建用户"""
    data = request.json
    name = data.get('name', f'User_{os.urandom(4).hex()}')
    level = data.get('level', 'beginner')
    
    user_id = db.create_user(name=name, level=level)
    
    return jsonify({
        "success": True,
        "user_id": user_id,
        "message": "User created successfully"
    })

@app.route('/api/users/<int:user_id>', methods=['GET'])
def get_user(user_id):
    """获取用户信息"""
    user = db.get_user(user_id)
    if not user:
        return jsonify({"error": "User not found"}), 404
    
    stats = db.get_user_stats(user_id)
    profile = diagnosis_agent.get_user_profile(user_id)
    
    return jsonify({
        "user": {
            "id": user.id,
            "name": user.name,
            "level": user.level,
            "total_sessions": stats.get("total_sessions", 0),
            "total_tokens": user.total_tokens
        },
        "profile": profile
    })

# ============ 对话相关 ============

@app.route('/api/scenarios', methods=['GET'])
def list_scenarios():
    """列出可用场景"""
    scenarios = conversation_agent.list_scenarios()
    return jsonify({"scenarios": scenarios})

@app.route('/api/conversations', methods=['POST'])
def create_conversation():
    """创建对话会话"""
    data = request.json
    user_id = data.get('user_id')
    scenario = data.get('scenario', 'job_interview')
    
    if not user_id:
        return jsonify({"error": "user_id is required"}), 400
    
    try:
        session_id = conversation_agent.create_session(user_id, scenario)
        
        # 获取开场白
        history = conversation_agent.get_conversation_history(session_id)
        first_response = history[-1]["content"] if history else "Hello!"
        
        return jsonify({
            "success": True,
            "session_id": session_id,
            "scenario": scenario,
            "first_message": first_response
        })
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    except Exception as e:
        return jsonify({"error": f"Failed to create session: {str(e)}"}), 500

@app.route('/api/conversations/<int:session_id>/message', methods=['POST'])
def send_message(session_id):
    """发送消息"""
    data = request.json
    message = data.get('message')
    
    if not message:
        return jsonify({"error": "message is required"}), 400
    
    try:
        response = conversation_agent.send_message(session_id, message)
        history = conversation_agent.get_conversation_history(session_id)
        
        return jsonify({
            "success": True,
            "response": response,
            "message_count": len([m for m in history if m.get('role') in ['user', 'assistant']])
        })
    except ValueError as e:
        return jsonify({"error": str(e)}), 404
    except Exception as e:
        return jsonify({"error": f"Failed to send message: {str(e)}"}), 500

@app.route('/api/conversations/<int:session_id>/end', methods=['POST'])
def end_conversation(session_id):
    """结束对话"""
    try:
        result = conversation_agent.end_session(session_id)
        
        # 自动进行诊断
        diagnosis_result = diagnosis_agent.diagnose_conversation(session_id)
        
        return jsonify({
            "success": True,
            "session_summary": result,
            "diagnosis": {
                "total_score": diagnosis_result.total_score,
                "grammar": diagnosis_result.grammar_score,
                "vocabulary": diagnosis_result.vocabulary_score,
                "expression": diagnosis_result.expression_score,
                "coherence": diagnosis_result.coherence_score,
                "errors": diagnosis_result.errors,
                "suggestions": diagnosis_result.suggestions
            }
        })
    except ValueError as e:
        return jsonify({"error": str(e)}), 404
    except Exception as e:
        return jsonify({"error": f"Failed to end session: {str(e)}"}), 500

@app.route('/api/conversations/<int:session_id>/history', methods=['GET'])
def get_history(session_id):
    """获取对话历史"""
    history = conversation_agent.get_conversation_history(session_id)
    return jsonify({
        "session_id": session_id,
        "messages": [
            {"role": m.get("role"), "content": m.get("content")}
            for m in history if m.get("role") in ["user", "assistant"]
        ]
    })

@app.route('/api/conversations', methods=['GET'])
def list_conversations():
    """列出用户对话"""
    user_id = request.args.get('user_id', type=int)
    limit = request.args.get('limit', 10, type=int)
    
    if not user_id:
        return jsonify({"error": "user_id is required"}), 400
    
    conversations = db.get_user_conversations(user_id, limit)
    
    return jsonify({
        "conversations": [
            {
                "id": c.id,
                "scenario": c.scenario,
                "created_at": c.created_at,
                "message_count": len(eval(c.messages)) if c.messages else 0
            }
            for c in conversations
        ]
    })

# ============ 诊断相关 ============

@app.route('/api/diagnoses', methods=['GET'])
def list_diagnoses():
    """获取用户诊断历史"""
    user_id = request.args.get('user_id', type=int)
    limit = request.args.get('limit', 10, type=int)
    
    if not user_id:
        return jsonify({"error": "user_id is required"}), 400
    
    diagnoses = db.get_user_diagnoses(user_id, limit)
    
    return jsonify({
        "diagnoses": [
            {
                "id": d.id,
                "session_id": d.session_id,
                "created_at": d.created_at,
                "total_score": d.total_score,
                "grammar": d.grammar_score,
                "vocabulary": d.vocabulary_score,
                "expression": d.expression_score,
                "coherence": d.coherence_score
            }
            for d in diagnoses
        ]
    })

@app.route('/api/profile/<int:user_id>', methods=['GET'])
def get_profile(user_id):
    """获取用户能力图谱"""
    profile = diagnosis_agent.get_user_profile(user_id)
    return jsonify(profile)

# ============ 训练相关 ============

@app.route('/api/exercises/daily', methods=['GET'])
def get_daily_exercises():
    """获取每日练习"""
    user_id = request.args.get('user_id', type=int)
    
    if not user_id:
        return jsonify({"error": "user_id is required"}), 400
    
    exercises = training_agent.generate_daily_exercises(user_id)
    
    return jsonify({
        "exercises": exercises,
        "total": len(exercises)
    })

@app.route('/api/exercises/<int:exercise_id>/check', methods=['POST'])
def check_exercise(exercise_id):
    """检查练习答案"""
    data = request.json
    user_answer = data.get('answer', '')
    
    result = training_agent.check_answer(exercise_id, user_answer)
    
    return jsonify(result)

@app.route('/api/exercises/today', methods=['GET'])
def get_today_exercises():
    """获取今日练习状态"""
    user_id = request.args.get('user_id', type=int)
    
    if not user_id:
        return jsonify({"error": "user_id is required"}), 400
    
    exercises = db.get_daily_exercises(user_id, limit=10)
    summary = training_agent.get_daily_summary(user_id)
    
    return jsonify({
        "exercises": [
            {
                "id": e.id,
                "type": e.exercise_type,
                "completed": bool(e.completed),
                "correct": bool(e.correct) if e.completed else None
            }
            for e in exercises
        ],
        "summary": summary
    })

@app.route('/api/exercises/recommend-scenario', methods=['GET'])
def recommend_scenario():
    """获取推荐场景"""
    user_id = request.args.get('user_id', type=int)
    
    if not user_id:
        return jsonify({"error": "user_id is required"}), 400
    
    scenario = training_agent.get_recommended_scenario(user_id)
    
    return jsonify({
        "recommended_scenario": scenario,
        "reason": "Based on your weak points"
    })

# ============ 统计相关 ============

@app.route('/api/stats/<int:user_id>', methods=['GET'])
def get_stats(user_id):
    """获取用户统计"""
    stats = db.get_user_stats(user_id)
    profile = diagnosis_agent.get_user_profile(user_id)
    
    return jsonify({
        "sessions": stats.get("total_sessions", 0),
        "avg_score": stats.get("avg_score", 0),
        "weak_points_count": stats.get("weak_points_count", 0),
        "weekly_exercises": stats.get("weekly_exercises", 0),
        "capabilities": profile.get("capabilities", {}),
        "top_weak_points": profile.get("weak_points", [])[:5]
    })

# ============ 启动 ============

def run_server(port=5000, debug=False):
    """启动服务器"""
    print(f"Starting English Tutor API server on port {port}...")
    app.run(host='0.0.0.0', port=port, debug=debug)

if __name__ == '__main__':
    run_server(debug=True)