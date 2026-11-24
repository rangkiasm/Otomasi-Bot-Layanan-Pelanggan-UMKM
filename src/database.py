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
            pickup_date TEXT,
            pickup_location TEXT,
            reject_reason TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    # Proteksi migrasi otomatis jika tabel sudah terlanjur dibuat sebelumnya
    for column_def in [
        'ALTER TABLE pesanan ADD COLUMN pickup_date TEXT',
        'ALTER TABLE pesanan ADD COLUMN pickup_location TEXT',
        'ALTER TABLE pesanan ADD COLUMN reject_reason TEXT'
    ]:
        try:
            cursor.execute(column_def)
        except sqlite3.OperationalError:
            pass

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
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('SELECT user_id, username, layanan FROM pesanan WHERE queue_id = ?', (queue_id,))
    row = cursor.fetchone()
    conn.close()
    return row

def set_order_unpaid(queue_id):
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

def set_order_done(queue_id, pickup_date, pickup_location):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE pesanan 
        SET status = 'done', pickup_date = ?, pickup_location = ? 
        WHERE queue_id = ?
    ''', (pickup_date, pickup_location, queue_id))
    success = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return success

def set_order_rejected(queue_id, reject_reason):
    """Mengubah status pesanan menjadi rejected beserta alasan penolakannya"""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE pesanan 
        SET status = 'rejected', reject_reason = ? 
        WHERE queue_id = ?
    ''', (reject_reason, queue_id))
    success = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return success

def get_order_details_for_user(queue_id):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('''
        SELECT layanan, status, pickup_date, pickup_location, reject_reason, created_at 
        FROM pesanan WHERE queue_id = ?
    ''', (queue_id,))
    row = cursor.fetchone()
    conn.close()
    return row

def get_orders_by_user(user_id, limit=5):
    """Mengambil daftar pesanan terbaru milik user tertentu"""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('''
        SELECT queue_id, layanan, status, created_at
        FROM pesanan
        WHERE user_id = ?
        ORDER BY created_at DESC
        LIMIT ?
    ''', (user_id, limit))
    rows = cursor.fetchall()
    conn.close()
    return rows