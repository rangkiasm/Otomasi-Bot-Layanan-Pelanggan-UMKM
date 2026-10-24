import sqlite3
import uuid

DB_NAME = "amirkhan.db"

def init_db():
    """Membuat tabel pesanan jika belum ada"""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS pesanan (
            queue_id TEXT PRIMARY KEY,
            user_id INTEGER,
            username TEXT,
            layanan TEXT,
            file_path TEXT,
            status TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()

def create_order(user_id, username, layanan, file_path):
    """Membuat pesanan baru dengan status awal 'queue'"""
    queue_id = str(uuid.uuid4())
    status = "queue"
    
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO pesanan (queue_id, user_id, username, layanan, file_path, status)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', (queue_id, user_id, username, layanan, file_path, status))
    conn.commit()
    conn.close()
    
    return queue_id

def get_orders_by_status(status):
    """Mengambil daftar pesanan berdasarkan status tertentu (queue, working, done)"""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('''
        SELECT queue_id, username, layanan, created_at 
        FROM pesanan 
        WHERE status = ?
    ''', (status,))
    rows = cursor.fetchall()
    conn.close()
    return rows