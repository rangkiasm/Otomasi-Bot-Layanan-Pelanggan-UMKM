from flask import Flask
from database import set_order_working_by_token
import os

app = Flask(__name__)

@app.route('/pay/<token>')
def process_payment(token):
    # Ubah status dari 'unpaid' menjadi 'working'
    success = set_order_working_by_token(token)
    
    if success:
        return """
        <html>
            <head><title>Pembayaran Berhasil - Amir Khan</title></head>
            <body style="font-family: Arial; text-align: center; margin-top: 50px; background-color: #f4f4f9;">
                <div style="background: white; padding: 40px; display: inline-block; border-radius: 10px; box-shadow: 0px 0px 10px rgba(0,0,0,0.1);">
                    <h1 style="color: #28a745;">✅ Pembayaran Berhasil!</h1>
                    <p>Terima kasih. Sistem telah mendeteksi pembayaran Anda.</p>
                    <p>Status pesanan Anda sekarang telah berubah menjadi <b>WORKING</b> (Sedang Dikerjakan).</p>
                    <p style="color: #666; font-size: 14px; margin-top: 20px;">Silakan tutup halaman ini dan kembali ke Telegram.</p>
                </div>
            </body>
        </html>
        """
    else:
        return """
        <html>
            <head><title>Pembayaran Gagal</title></head>
            <body style="font-family: Arial; text-align: center; margin-top: 50px; background-color: #f4f4f9;">
                <div style="background: white; padding: 40px; display: inline-block; border-radius: 10px; box-shadow: 0px 0px 10px rgba(0,0,0,0.1);">
                    <h1 style="color: #dc3545;">❌ Tautan Tidak Valid atau Sudah Dibayar</h1>
                    <p>Tautan pembayaran ini sudah kedaluwarsa atau pesanan sudah diproses sebelumnya.</p>
                </div>
            </body>
        </html>
        """

def run_webhook_server():
    # Menjalankan server Flask di port 5000 secara lokal
    port = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=port, debug=False, use_reloader=False)