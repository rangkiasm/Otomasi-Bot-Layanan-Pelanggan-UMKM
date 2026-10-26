import sqlite3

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
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    # Proteksi migrasi otomatis jika tabel sudah terlanjur dibuat sebelumnya
    try:
        cursor.execute('ALTER TABLE pesanan ADD COLUMN pickup_date TEXT')
    except sqlite3.OperationalError:
        pass
    try:
        cursor.execute('ALTER TABLE pesanan ADD COLUMN pickup_location TEXT')
    except sqlite3.OperationalError:
        pass
        
    conn.commit()
    conn.close()

def create_order(user_id, username, layanan, file_path):
    import uuid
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
    import uuid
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
    """Mengubah status menjadi done beserta jadwal dan tempat pengambilan"""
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

def get_order_details_for_user(queue_id):
    """Mengambil detail lengkap pesanan untuk pengecekan status oleh user"""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('''
        SELECT layanan, status, pickup_date, pickup_location, created_at 
        FROM pesanan WHERE queue_id = ?
    ''', (queue_id,))
    row = cursor.fetchone()
    conn.close()
    return row