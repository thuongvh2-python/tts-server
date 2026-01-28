"""
Database module for managing model state and history
"""
import sqlite3
from datetime import datetime
from typing import Optional, List, Dict
import json

DB_PATH = "models_state.db"

def init_db():
    """Initialize the database with required tables"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Create models table to track loaded models
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS models (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            model_key TEXT NOT NULL,
            repo_id TEXT NOT NULL,
            model_name TEXT,
            model_desc TEXT,
            status TEXT NOT NULL,
            loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            error_message TEXT,
            metadata TEXT
        )
    """)
    
    # Create current_model table to track active model
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS current_model (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            model_key TEXT NOT NULL,
            repo_id TEXT NOT NULL,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Create index for faster queries
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_models_loaded_at 
        ON models(loaded_at DESC)
    """)
    
    conn.commit()
    conn.close()
    print("✅ Database initialized successfully")

def save_model_load(
    model_key: str,
    repo_id: str,
    status: str,
    model_name: Optional[str] = None,
    model_desc: Optional[str] = None,
    error_message: Optional[str] = None,
    metadata: Optional[Dict] = None
) -> int:
    """
    Save a model load event to the database
    
    Args:
        model_key: The model key (e.g., 'q4', 'q8', or custom key)
        repo_id: Hugging Face repo ID
        status: 'success', 'error', or 'loading'
        model_name: Human-readable model name
        model_desc: Model description
        error_message: Error message if status is 'error'
        metadata: Additional metadata as dict
    
    Returns:
        The ID of the inserted record
    """
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    metadata_json = json.dumps(metadata) if metadata else None
    
    cursor.execute("""
        INSERT INTO models 
        (model_key, repo_id, model_name, model_desc, status, error_message, metadata)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (model_key, repo_id, model_name, model_desc, status, error_message, metadata_json))
    
    record_id = cursor.lastrowid
    conn.commit()
    conn.close()
    
    return record_id

def set_current_model(model_key: str, repo_id: str):
    """Update the current active model"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Use INSERT OR REPLACE to ensure only one row exists
    cursor.execute("""
        INSERT OR REPLACE INTO current_model (id, model_key, repo_id, updated_at)
        VALUES (1, ?, ?, CURRENT_TIMESTAMP)
    """, (model_key, repo_id))
    
    conn.commit()
    conn.close()

def get_current_model() -> Optional[Dict]:
    """Get the current active model"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT model_key, repo_id, updated_at
        FROM current_model
        WHERE id = 1
    """)
    
    row = cursor.fetchone()
    conn.close()
    
    if row:
        return {
            "model_key": row[0],
            "repo_id": row[1],
            "updated_at": row[2]
        }
    return None

def get_model_history(limit: int = 50) -> List[Dict]:
    """
    Get model load history
    
    Args:
        limit: Maximum number of records to return
    
    Returns:
        List of model load records
    """
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT 
            id, model_key, repo_id, model_name, model_desc, 
            status, loaded_at, error_message, metadata
        FROM models
        ORDER BY loaded_at DESC
        LIMIT ?
    """, (limit,))
    
    rows = cursor.fetchall()
    conn.close()
    
    history = []
    for row in rows:
        metadata = json.loads(row[8]) if row[8] else None
        history.append({
            "id": row[0],
            "model_key": row[1],
            "repo_id": row[2],
            "model_name": row[3],
            "model_desc": row[4],
            "status": row[5],
            "loaded_at": row[6],
            "error_message": row[7],
            "metadata": metadata
        })
    
    return history

def get_successful_loads() -> List[Dict]:
    """Get all successful model loads"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT DISTINCT model_key, repo_id, model_name, MAX(loaded_at) as last_loaded
        FROM models
        WHERE status = 'success'
        GROUP BY model_key, repo_id
        ORDER BY last_loaded DESC
    """)
    
    rows = cursor.fetchall()
    conn.close()
    
    models = []
    for row in rows:
        models.append({
            "model_key": row[0],
            "repo_id": row[1],
            "model_name": row[2],
            "last_loaded": row[3]
        })
    
    return models

def cleanup_old_records(days: int = 30):
    """Delete records older than specified days"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute("""
        DELETE FROM models
        WHERE loaded_at < datetime('now', '-' || ? || ' days')
    """, (days,))
    
    deleted = cursor.rowcount
    conn.commit()
    conn.close()
    
    return deleted

# Initialize database on module import
init_db()
