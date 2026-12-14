# Bot Layanan Pelanggan Percetakan Amir Khan

Bot Telegram otomatis untuk layanan pelanggan dan manajemen pesanan toko percetakan **Amir Khan**, dilengkapi antarmuka tombol interaktif, estimasi harga & jumlah halaman PDF otomatis, integrasi *webhook* pembayaran, serta asisten layanan pelanggan berbasis AI (Groq LLM) dengan pemantauan error kritis ke admin.

---

## Fitur Utama

### 1. Pengalaman Pengguna (`user_handlers.py`)
* **Navigasi Berbasis Tombol:** Menggunakan `ReplyKeyboardMarkup` dan `InlineKeyboardMarkup` agar pelanggan mudah memilih layanan dan alur pemesanan.
* **Unggah File & Batas Ukuran:** Mendukung unggah file pesanan hingga ukuran maksimal **1 GB**, dengan penyesuaian *timeout* koneksi agar file besar tetap stabil diproses.
* **Perhitungan Halaman & Estimasi Harga Otomatis:** Menghitung jumlah halaman file PDF menggunakan `pypdf` dan memperkirakan biaya pesanan secara otomatis.

### 2. Siklus Hidup Pesanan & Manajemen Admin (`admin_handlers.py`)
* **Alur Status Pesanan:** Mengelola status pesanan dari `queue` $\rightarrow$ `unpaid` $\rightarrow$ `working` $\rightarrow$ `done` atau `rejected`.
* **Perintah Admin:**
  * `/list` — Menampilkan daftar pesanan.
  * `/accept <id>` — Menerima pesanan.
  * `/finish <id>` — Menandai pesanan selesai dan memberi tahu pelanggan.
  * `/reject <id> <reason>` — Menolak pesanan beserta alasan untuk dikirimkan ke pelanggan.

### 3. Asisten AI Layanan Pelanggan (`/ai`) (`ai_handlers.py` & `ai_logger.py`)
* **Tanya Jawab Berbasis Data Toko:** Menjawab pertanyaan pelanggan menggunakan **Groq API** (`openai/gpt-oss-20b`) dengan *system prompt* yang mengacu pada `store_info.txt`.
* **Riwayat Percakapan per Pengguna:** Menyimpan konteks percakapan per pengguna selama sesi berjalan.
* **Rate Limiting:** Membatasi jumlah permintaan per pengguna menggunakan `SlidingWindowRateLimiter` (bawaan: maksimal 4 permintaan per 30 detik).
* **Alert Error `CRITICAL` ke Admin:** `TelegramAdminAlertHandler` memantau log berlevel `CRITICAL` (dengan jeda *cooldown* anti-spam) dan mengirim notifikasi otomatis ke `ADMIN_CHAT_ID`.

### 4. Infrastruktur & Database (`main.py`, `database.py`, `webhook_server.py`)
* **Penyimpanan Data:** Menggunakan **SQLite** (`amirkhan.db`) untuk menyimpan data pesanan dan status.
* **Server Webhook:** Menjalankan server **Flask** di *background thread* terpisah (`webhook_server.py`) untuk menerima notifikasi *webhook*.

---

## Struktur Proyek

```text
.
├── .env                  # Variabel lingkungan (BOT_TOKEN, ADMIN_CHAT_ID, GROQ_API_KEY, dll.)
├── store_info.txt        # Basis pengetahuan informasi toko untuk asisten AI
└── src/
    ├── main.py           # Entry point bot Telegram, inisialisasi DB, dan thread Flask
    ├── database.py       # Inisialisasi dan operasi database SQLite
    ├── user_handlers.py  # Handler alur pemesanan, tombol, dan unggah file pengguna
    ├── admin_handlers.py # Handler perintah manajemen pesanan admin
    ├── ai_handlers.py    # Handler perintah /ai, rate limiter, dan integrasi Groq
    ├── ai_logger.py      # Konfigurasi logger AI dan alert CRITICAL ke admin
    ├── webhook_server.py # Server Flask untuk menangani webhook
    └── downloads/        # Folder penyimpanan file yang diunggah pengguna