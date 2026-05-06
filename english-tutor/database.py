"""
英语口语陪练系统 - 数据库模型
"""

import sqlite3
import json
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
import os

class User:
    def __init__(self, id=None, created_at="", updated_at="", name="", level="beginner", total_sessions=0, total_tokens=0):
        self.id = id
        self.created_at = created_at
        self.updated_at = updated_at
        self.name = name
        self.level = level
        self.total_sessions = total_sessions
        self.total_tokens = total_tokens

class Conversation:
    def __init__(self, id=None, user_id=0, scenario="", created_at="", messages="[]", duration=0):
        self.id = id
        self.user_id = user_id
        self.scenario = scenario
        self.created_at = created_at
        self.messages = messages
        self.duration = duration

class Diagnosis:
    def __init__(self, id=None, user_id=0, session_id=0, created_at="", grammar_score=0.0,
                 vocabulary_score=0.0, expression_score=0.0, coherence_score=0.0,
                 total_score=0.0, errors="[]", suggestions="[]"):
        self.id = id
        self.user_id = user_id
        self.session_id = session_id
        self.created_at = created_at
        self.grammar_score = grammar_score
        self.vocabulary_score = vocabulary_score
        self.expression_score = expression_score
        self.coherence_score = coherence_score
        self.total_score = total_score
        self.errors = errors
        self.suggestions = suggestions

class WeakPoint:
    def __init__(self, id=None, user_id=0, category="", point_type="", occurrence_count=0,
                 last_reviewed="", mastery_level=0.0):
        self.id = id
        self.user_id = user_id
        self.category = category
        self.point_type = point_type
        self.occurrence_count = occurrence_count
        self.last_reviewed = last_reviewed
        self.mastery_level = mastery_level

class Exercise:
    def __init__(self, id=None, user_id=0, weak_point_id=0, created_at="", exercise_type="",
                 content="", completed=False, correct=False):
        self.id = id
        self.user_id = user_id
        self.weak_point_id = weak_point_id
        self.created_at = created_at
        self.exercise_type = exercise_type
        self.content = content
        self.completed = completed
        self.correct = correct

class Database:
    def __init__(self, db_path="english_tutor.db"):
        self.db_path = db_path
        self.init_db()
    
    def get_connection(self):
        return sqlite3.connect(self.db_path)
    
    def init_db(self):
        conn = self.get_connection()
        c = conn.cursor()
        
        c.execute('''CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            name TEXT NOT NULL,
            level TEXT DEFAULT 'beginner',
            total_sessions INTEGER DEFAULT 0,
            total_tokens INTEGER DEFAULT 0
        )''')
        
        c.execute('''CREATE TABLE IF NOT EXISTS conversations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            scenario TEXT NOT NULL,
            created_at TEXT NOT NULL,
            messages TEXT DEFAULT '[]',
            duration INTEGER DEFAULT 0,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )''')
        
        c.execute('''CREATE TABLE IF NOT EXISTS diagnoses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            session_id INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            grammar_score REAL DEFAULT 0.0,
            vocabulary_score REAL DEFAULT 0.0,
            expression_score REAL DEFAULT 0.0,
            coherence_score REAL DEFAULT 0.0,
            total_score REAL DEFAULT 0.0,
            errors TEXT DEFAULT '[]',
            suggestions TEXT DEFAULT '[]',
            FOREIGN KEY (user_id) REFERENCES users (id),
            FOREIGN KEY (session_id) REFERENCES conversations (id)
        )''')
        
        c.execute('''CREATE TABLE IF NOT EXISTS weak_points (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            category TEXT NOT NULL,
            point_type TEXT NOT NULL,
            occurrence_count INTEGER DEFAULT 0,
            last_reviewed TEXT,
            mastery_level REAL DEFAULT 0.0,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )''')
        
        c.execute('''CREATE TABLE IF NOT EXISTS exercises (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            weak_point_id INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            exercise_type TEXT NOT NULL,
            content TEXT NOT NULL,
            completed INTEGER DEFAULT 0,
            correct INTEGER DEFAULT 0,
            FOREIGN KEY (user_id) REFERENCES users (id),
            FOREIGN KEY (weak_point_id) REFERENCES weak_points (id)
        )''')
        
        conn.commit()
        conn.close()
    
    def create_user(self, name: str, level: str = "beginner") -> int:
        now = datetime.now().isoformat()
        conn = self.get_connection()
        c = conn.cursor()
        c.execute('''INSERT INTO users (name, level, created_at, updated_at) VALUES (?, ?, ?, ?)''',
                  (name, level, now, now))
        user_id = c.lastrowid
        conn.commit()
        conn.close()
        return user_id
    
    def get_user(self, user_id: int) -> Optional[User]:
        conn = self.get_connection()
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute('SELECT * FROM users WHERE id = ?', (user_id,))
        row = c.fetchone()
        conn.close()
        return User(**dict(row)) if row else None
    
    def update_user_stats(self, user_id: int, tokens_used: int = 0):
        now = datetime.now().isoformat()
        conn = self.get_connection()
        c = conn.cursor()
        c.execute('''UPDATE users SET total_sessions = total_sessions + 1,
            total_tokens = total_tokens + ?, updated_at = ? WHERE id = ?''',
                  (tokens_used, now, user_id))
        conn.commit()
        conn.close()
    
    def create_conversation(self, user_id: int, scenario: str) -> int:
        now = datetime.now().isoformat()
        conn = self.get_connection()
        c = conn.cursor()
        c.execute('''INSERT INTO conversations (user_id, scenario, created_at, messages) VALUES (?, ?, ?, '[]')''',
                  (user_id, scenario, now))
        session_id = c.lastrowid
        conn.commit()
        conn.close()
        return session_id
    
    def add_message(self, session_id: int, role: str, content: str):
        conn = self.get_connection()
        c = conn.cursor()
        c.execute('SELECT messages FROM conversations WHERE id = ?', (session_id,))
        row = c.fetchone()
        if row:
            messages = json.loads(row[0])
            messages.append({"role": role, "content": content, "timestamp": datetime.now().isoformat()})
            c.execute('UPDATE conversations SET messages = ? WHERE id = ?',
                     (json.dumps(messages, ensure_ascii=False), session_id))
        conn.commit()
        conn.close()
    
    def get_conversation(self, session_id: int) -> Optional[Conversation]:
        conn = self.get_connection()
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute('SELECT * FROM conversations WHERE id = ?', (session_id,))
        row = c.fetchone()
        conn.close()
        return Conversation(**dict(row)) if row else None
    
    def get_user_conversations(self, user_id: int, limit: int = 10) -> List[Conversation]:
        conn = self.get_connection()
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute('''SELECT * FROM conversations WHERE user_id = ? ORDER BY created_at DESC LIMIT ?''',
                  (user_id, limit))
        rows = c.fetchall()
        conn.close()
        return [Conversation(**dict(row)) for row in rows]
    
    def save_diagnosis(self, user_id: int, session_id: int,
                       grammar: float, vocabulary: float,
                       expression: float, coherence: float,
                       errors: List[Dict], suggestions: List[str]) -> int:
        now = datetime.now().isoformat()
        total = grammar * 0.3 + vocabulary * 0.25 + expression * 0.25 + coherence * 0.2
        conn = self.get_connection()
        c = conn.cursor()
        c.execute('''INSERT INTO diagnoses 
            (user_id, session_id, created_at, grammar_score, vocabulary_score,
             expression_score, coherence_score, total_score, errors, suggestions)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                  (user_id, session_id, now, grammar, vocabulary, expression,
                   coherence, total, json.dumps(errors, ensure_ascii=False),
                   json.dumps(suggestions, ensure_ascii=False)))
        diagnosis_id = c.lastrowid
        conn.commit()
        conn.close()
        return diagnosis_id
    
    def get_user_diagnoses(self, user_id: int, limit: int = 10) -> List[Diagnosis]:
        conn = self.get_connection()
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute('''SELECT * FROM diagnoses WHERE user_id = ? ORDER BY created_at DESC LIMIT ?''',
                  (user_id, limit))
        rows = c.fetchall()
        conn.close()
        return [Diagnosis(**dict(row)) for row in rows]
    
    def update_weak_point(self, user_id: int, category: str, point_type: str):
        now = datetime.now().isoformat()
        conn = self.get_connection()
        c = conn.cursor()
        
        c.execute('''SELECT id, occurrence_count FROM weak_points 
            WHERE user_id = ? AND category = ? AND point_type = ?''',
                  (user_id, category, point_type))
        row = c.fetchone()
        
        if row:
            new_count = row[1] + 1
            mastery = min(1.0, new_count / 10)
            c.execute('''UPDATE weak_points SET occurrence_count = ?, last_reviewed = ?, mastery_level = ?
                WHERE id = ?''', (new_count, now, mastery, row[0]))
        else:
            c.execute('''INSERT INTO weak_points 
                (user_id, category, point_type, occurrence_count, last_reviewed, mastery_level)
                VALUES (?, ?, ?, 1, ?, 0.0)''',
                      (user_id, category, point_type, now))
        
        conn.commit()
        conn.close()
    
    def get_user_weak_points(self, user_id: int, limit: int = 10) -> List[WeakPoint]:
        conn = self.get_connection()
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute('''SELECT * FROM weak_points WHERE user_id = ? 
            ORDER BY mastery_level ASC, occurrence_count DESC LIMIT ?''',
                  (user_id, limit))
        rows = c.fetchall()
        conn.close()
        return [WeakPoint(**dict(row)) for row in rows]
    
    def get_daily_exercises(self, user_id: int, limit: int = 5) -> List[Exercise]:
        today = datetime.now().strftime('%Y-%m-%d')
        conn = self.get_connection()
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute('''SELECT * FROM exercises WHERE user_id = ? AND date(created_at) = ?
            ORDER BY created_at DESC LIMIT ?''', (user_id, today, limit))
        rows = c.fetchall()
        conn.close()
        return [Exercise(**row) for row in rows]
    
    def create_exercise(self, user_id: int, weak_point_id: int,
                       exercise_type: str, content: str) -> int:
        now = datetime.now().isoformat()
        conn = self.get_connection()
        c = conn.cursor()
        c.execute('''INSERT INTO exercises (user_id, weak_point_id, created_at, exercise_type, content)
            VALUES (?, ?, ?, ?, ?)''', (user_id, weak_point_id, now, exercise_type, content))
        exercise_id = c.lastrowid
        conn.commit()
        conn.close()
        return exercise_id
    
    def complete_exercise(self, exercise_id: int, correct: bool):
        conn = self.get_connection()
        c = conn.cursor()
        c.execute('''UPDATE exercises SET completed = 1, correct = ? WHERE id = ?''',
                  (1 if correct else 0, exercise_id))
        
        if correct:
            c.execute('SELECT weak_point_id FROM exercises WHERE id = ?', (exercise_id,))
            row = c.fetchone()
            if row:
                c.execute('''UPDATE weak_points SET mastery_level = MIN(1.0, mastery_level + 0.1)
                    WHERE id = ?''', (row[0],))
        
        conn.commit()
        conn.close()
    
    def get_user_stats(self, user_id: int) -> Dict[str, Any]:
        conn = self.get_connection()
        c = conn.cursor()
        
        stats = {}
        c.execute('SELECT COUNT(*) FROM conversations WHERE user_id = ?', (user_id,))
        stats['total_sessions'] = c.fetchone()[0]
        
        c.execute('SELECT AVG(total_score) FROM diagnoses WHERE user_id = ?', (user_id,))
        avg = c.fetchone()[0]
        stats['avg_score'] = round(avg, 1) if avg else 0.0
        
        c.execute('SELECT COUNT(*) FROM weak_points WHERE user_id = ? AND mastery_level < 0.7', (user_id,))
        stats['weak_points_count'] = c.fetchone()[0]
        
        week_ago = (datetime.now() - timedelta(days=7)).isoformat()
        c.execute('SELECT COUNT(*) FROM exercises WHERE user_id = ? AND created_at > ?',
                 (user_id, week_ago))
        stats['weekly_exercises'] = c.fetchone()[0]
        
        conn.close()
        return stats

db = Database()