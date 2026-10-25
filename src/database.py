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

def update_order_status(queue_id, new_status):
    """Memperbarui status pesanan (misal: dari 'queue' ke 'working' atau 'done')"""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE pesanan 
        SET status = ? 
        WHERE queue_id = ?
    ''', (new_status, queue_id))
    
    # Cek apakah ada baris yang berubah (artinya queue_id ditemukan)
    row_count = cursor.rowcount
    conn.commit()
    conn.close()
    
    return row_count > 0