## Panduan Pengembangan Proyek Binance Signal Prompt Generator

1.  **Backend (app.py):**
    *   Gunakan library `python-binance` untuk koneksi ke API Binance. Pastikan semua *endpoint* yang digunakan adalah untuk **USDⓈ-M Futures**.
    *   Gunakan `pandas` dan `pandas-ta` untuk analisis data dan kalkulasi indikator teknikal. `pandas-ta` sangat efisien dan memiliki lebih dari 60 indikator yang siap pakai.
    *   Terapkan `concurrent.futures.ThreadPoolExecutor` untuk melakukan analisis pada semua pasangan mata uang secara paralel guna mempercepat proses.
    *   Lakukan *error handling* yang robust, terutama untuk panggilan API (rate limit, koneksi, pair tidak valid).
    *   Rute `/analyze` harus mengembalikan 10 sinyal teratas dalam format JSON.
    *   Rute `/generate_prompt` akan menerima nama pasangan, lalu mengumpulkan semua data relevan (indikator, S/R, dll.), memformatnya menjadi prompt, mengirimkannya ke Gemini, dan mengembalikan respons dari AI.
    *   Implementasikan fungsi untuk identifikasi Support/Resistance, Pola Chart sederhana (misal: Double Top/Bottom), dan Order Block berdasarkan logika yang telah ditentukan.

2.  **Frontend (HTML, CSS, JS):**
    *   Desain harus **mobile-first**, lalu ditingkatkan untuk desktop.
    *   Gunakan **warna pastel** yang lembut, font modern (seperti San Francisco/system-ui untuk nuansa iOS), dan ikon minimalis.
    *   Gunakan **Flexbox** atau **Grid** untuk layout yang responsif.
    *   Implementasikan **animasi** menggunakan CSS Transitions dan Keyframes untuk memberikan kesan futuristik dan mulus.
    *   Gunakan **JavaScript (fetch API)** untuk berkomunikasi dengan backend Flask secara asinkron. Tampilkan status loading saat analisis berjalan.
    *   Hasil sinyal ditampilkan dalam bentuk **kartu (cards)**. Setiap kartu harus memiliki tombol untuk memperkecil/memperbesar (minimize/maximize) untuk menampilkan detail lebih lanjut.
    *   Gunakan library **Chart.js** atau **TradingView Lightweight Charts** untuk menampilkan grafik harga. Grafik harus mampu menampilkan data candlestick dan garis overlay untuk entri, SL, dan TP dari hasil analisis AI.

3.  **Pengujian:**
    *   Sebelum *commit* final, pastikan semua fungsi berjalan sesuai alur:
        1.  Tombol "Analisa" memicu *spinner* dan memanggil backend.
        2.  Backend berhasil mengambil dan menganalisis data, lalu mengembalikan 10 sinyal.
        3.  Frontend berhasil menampilkan 10 kartu sinyal.
        4.  Memilih satu sinyal berhasil memicu pembuatan prompt dan analisis AI.
        5.  Hasil AI dan grafik ditampilkan dengan benar.
        6.  Tombol "Cek" untuk API Key Gemini berfungsi.
