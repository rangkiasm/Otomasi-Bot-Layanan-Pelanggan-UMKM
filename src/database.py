import sqlite3
import uuid

DB_NAME = "amirkhan.db"

def init_db():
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
            payment_token TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()

def create_order(user_id, username, layanan, file_path):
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

def get_order_by_queue_id(queue_id):
    """Mengambil data user_id, username, dan layanan berdasarkan queue_id"""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('SELECT user_id, username, layanan FROM pesanan WHERE queue_id = ?', (queue_id,))
    row = cursor.fetchone()
    conn.close()
    return row

def set_order_unpaid(queue_id):
    """Mengubah status ke unpaid dan menghasilkan token pembayaran unik"""
    payment_token = str(uuid.uuid4())
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE pesanan 
        SET status = 'unpaid', payment_token = ? 
        WHERE queue_id = ?
    ''', (payment_token, queue_id))
    success = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return success, payment_token

def set_order_working_by_token(payment_token):
    """Mengubah status ke working saat webhook/url pembayaran diakses"""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE pesanan 
        SET status = 'working' 
        WHERE payment_token = ? AND status = 'unpaid'
    ''', (payment_token,))
    success = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return success