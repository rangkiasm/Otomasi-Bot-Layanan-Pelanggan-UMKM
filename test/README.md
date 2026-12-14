# Asisten Layanan Pelanggan Amir Khan (`prototype.py`)

Prototipe CLI berbasis Python untuk asisten layanan pelanggan toko **Amir Khan** menggunakan **Groq API** (`openai/gpt-oss-20b`). Skrip ini dirancang sebagai *integration testbed* sebelum dihubungkan penuh ke *handler* bot Telegram (`telebot`), dengan fokus pada *grounding* berbasis fakta toko, *tool calling* ke SQLite, *rate limiting*, *dual logging*, serta simulasi skenario kegagalan kritis.

## Fitur Utama

1. **Grounding Berbasis Informasi Toko (`store_info.txt`)**
   - Memuat aturan dan informasi resmi toko (layanan cetak dokumen/gambar, estimasi harga cetak PDF, aturan format & ukuran file, status layanan, serta alur status pesanan) dalam bahasa Indonesia.
   - Mengarahkan model agar menjawab hanya berdasarkan data toko dan hasil *tool*, serta tidak mengarang informasi yang tidak tersedia.

2. **Integrasi Database SQLite Nyata (`get_user_orders`)**
   - Terhubung ke tabel `pesanan` pada database SQLite (`../src/amirkhan.db` secara *default*).
   - Mengaktifkan mode `PRAGMA journal_mode=WAL;` dan `timeout=10.0` untuk membantu ketahanan akses baca/tulis.
   - Mengambil kolom `queue_id`, `layanan`, `status`, `created_at`, `pickup_date`, `pickup_location`, dan `reject_reason`.

3. **Keamanan Akses Data & Penanganan Argumen Tool**
   - Memaksa penggunaan `CURRENT_USER_ID` terautentikasi di sisi Python sehingga pengguna tidak dapat mengakses pesanan milik `user_id` lain meskipun diminta melalui *prompt*.
   - Menangani kesalahan *parsing* JSON (`json.JSONDecodeError`) saat membaca argumen *tool* serta mencatat upaya akses lintas pengguna atau pemanggilan *tool* yang tidak dikenal.

4. **Rate Limiting per Pengguna (`SlidingWindowRateLimiter`)**
   - Membatasi jumlah permintaan per pengguna dalam rentang waktu tertentu (secara *default* `5` permintaan per `30` detik) menggunakan `collections.deque` dan `time.monotonic()`.
   - Mengembalikan estimasi waktu tunggu (`retry_after`) apabila batas terlampaui sebelum memanggil API Groq.

5. **Manajemen Riwayat Percakapan & Rollback Error**
   - Memangkas riwayat `messages` agar tetap menyimpan *system prompt* dan 12 pesan terakhir sehingga ukuran konteks tetap terkendali.
   - Melakukan *rollback* (`messages.pop()`) jika panggilan ke Groq API gagal agar riwayat percakapan tidak rusak.

6. **Dual Logging (`Console` + `critical.log`)**
   - **Console Handler (`INFO` ke atas):** Menampilkan log operasional seperti inisialisasi, peringatan *rate limit*, latensi respons, dan jumlah *turns* ke terminal tanpa mencampur keluaran balasan utama.
   - **File Handler (`ERROR` ke atas):** Mencatat kesalahan serius (`ERROR` dan `CRITICAL`) ke berkas `critical.log` dengan *encoding* UTF-8.

7. **Simulasi Error Kritis Bawaan CLI**
   - `/sim_tg_error`: Mensimulasikan kegagalan Telegram API (`ApiTelegramException`, seperti pesan admin yang ditolak atau format Markdown rusak) dan mencatatnya ke `critical.log`.
   - `/sim_db_error`: Mensimulasikan berkas database SQLite yang hilang/tidak ditemukan dan mencatat *error* ke `critical.log`.

## System Prompt & Aturan Grounding

Pada `prototype.py`, `SYSTEM_PROMPT` dirakit secara dinamis dengan menyisipkan isi `store_data` dari `store_info.txt` serta nilai `CURRENT_USER_ID` aktif. Aturan utama di dalam *system prompt* meliputi:

- **Batasan sumber fakta:** Menjawab hanya berdasarkan `INFORMASI TOKO` dan hasil *tool* database yang diberikan.
- **Pemanggilan *tool* pesanan:** Menggunakan *tool* `get_user_orders` dengan `user_id` sesuai pengguna aktif (`CURRENT_USER_ID`) ketika pengguna menanyakan pesanan atau status pesanan.
- **Anti-halusinasi data kosong/error:** Melarang mengarang data pesanan apabila hasil *tool* kosong atau mengalami *error*.
- **Gaya bahasa:** Menjawab secara singkat, sopan, dan menggunakan bahasa Indonesia.

## Struktur Berkas Proyek

Pastikan berkas pendukung tersedia sesuai jalur yang diharapkan oleh `prototype.py`:

```text
.
├── prototype.py
├── store_info.txt
├── requirements.txt
├── .env
├── critical.log          # Dibuat otomatis saat terjadi ERROR / CRITICAL
└── ../src/amirkhan.db    # Database SQLite dengan tabel `pesanan`