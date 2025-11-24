# ASCII TikTok — README (Bahasa Indonesia)

## Deskripsi singkat
Aplikasi sederhana untuk mengubah gambar/teks menjadi output ASCII (teks, HTML berwarna, dan ANSI).

## Prasyarat
1. Windows (panduan ini khusus Windows).
2. Python 3.8 atau lebih baru terinstal.
3. Terminal: Command Prompt atau PowerShell.
4. (Opsional) Visual Studio Code untuk membuka proyek.

## 1. Siapkan lingkungan (direkomendasikan)
1. Buka Command Prompt di folder proyek: `f:\Python\ASCII_tiktok`
2. Buat virtual environment:
   ```bash
   python -m venv .venv
   ```
3. Aktifkan virtual environment (Command Prompt):
   ```bash
   .venv\Scripts\activate
   ```
   (PowerShell: `.venv\Scripts\Activate.ps1`)

## 2. Instal dependensi
1. Pastikan file `requirements.txt` ada di root proyek.
2. Instal:
   ```bash
   pip install -r requirements.txt
   ```

## 3. Struktur direktori (singkat)
```
- script/                 — script konversi gambar & viewer
  - img2ascii.py
  - view_ansi.py          — menampilkan file ANSI di terminal
  - ascii_viewer.py
  - utils.py
- ascii_tiktok/src/       — modul TikTok sederhana
  - main.py
  - tiktok_ascii.py
  - utils.py
- tests/                  — unit tests (jika ada)
- requirements.txt
- README.md
```

## 4. Mengonversi gambar ke ASCII (langkah demi langkah)
1. Siapkan file gambar (misal `gambar.jpg`) di suatu folder.
2. Jalankan perintah contoh:
   ```bash
   python script\img2ascii.py path\ke\gambar.jpg -w 120 -c
   ```
   Penjelasan opsi penting:
   - `path\ke\gambar.jpg` : lokasi file input
   - `-w` / `--width` : lebar output dalam karakter (mis. 120)
   - `-c` / `--color` : sertakan warna (HTML/ANSI)
   - `--no-dither` : nonaktifkan dithering (opsional)
3. Hasil akan disimpan otomatis di folder `output\` (cek .txt, .html, .ansi).

## 5. Membuka hasil HTML
- Buka file `output\*.html` langsung dengan browser (klik dua kali).
- Atau jalankan viewer (jika dependencies GUI terinstal):
  ```bash
  python script\ascii_viewer.py
  ```

## 5.1. Menampilkan file ANSI di Windows Terminal
File `.ansi` yang dihasilkan berisi kode warna ANSI 24-bit (RGB) dan bisa ditampilkan di Windows Terminal modern.

### Cara 1: Menggunakan script Python (Direkomendasikan)
```bash
python script\view_ansi.py output\sample.ansi
python script\view_ansi.py output\sample.ansi --clear    # Bersihkan layar dulu
```

### Cara 2: Menggunakan PowerShell
```powershell
Get-Content output\sample.ansi -Raw
# atau
type output\sample.ansi
```

### Cara 3: Menggunakan Command Prompt (cmd)
```cmd
type output\sample.ansi
```

### Catatan Penting:
- **Gunakan Windows Terminal** (bukan cmd.exe atau PowerShell lama) untuk dukungan ANSI penuh
- Windows Terminal otomatis mendukung ANSI escape codes (Windows 10 1903+ atau Windows 11)
- Script `view_ansi.py` secara otomatis mengaktifkan virtual terminal processing jika diperlukan
- File `.ansi` hanya berisi warna jika dihasilkan dengan flag `-c` / `--color`

### Troubleshooting:
- **Warna tidak muncul**: Pastikan menggunakan Windows Terminal modern (bukan cmd.exe lama)
- **Karakter aneh muncul**: Pastikan terminal menggunakan font monospace (seperti Consolas, Cascadia Code)
- **File tidak ditemukan**: Pastikan path file benar, atau gunakan path lengkap

## 6. Menjalankan modul TikTok sederhana
1. Periksa `ascii_tiktok\src\main.py`. Jika ada impor yang rusak (mis. `load_tiktok_data`), ganti dengan util yang ada (`load_from_file`) atau ikuti pesan error.
2. Contoh menjalankan:
   ```bash
   python ascii_tiktok\src\main.py path\ke\file_tiktok.txt
   ```
3. Pastikan file input berformat teks sesuai yang diharapkan modul.

## 7. Menjalankan unit test
- Jalankan semua test:
  ```bash
  python -m unittest discover -s ascii_tiktok\tests
  ```

## 8. Troubleshooting cepat
- Error: "Pillow is required" => `pip install pillow`
- Error: "NumPy is required" => `pip install numpy`
- Jika script tidak menemukan modul lokal, jalankan dari root proyek (`f:\Python\ASCII_tiktok`) agar import relatif bekerja.
- Jika hasil HTML kosong atau tak berwarna, coba buka file .html di browser modern (Chrome/Edge/Firefox).

## 9. Tips
- Jalankan perintah satu-per-satu dan baca pesan error; itu membantu menemukan modul yang hilang.
- Gunakan ukuran lebar yang lebih kecil (mis. 80–120) untuk tampilan ASCII yang rapi.
- Simpan backup file input sebelum eksperimen.

Butuh bantuan menulis README versi lain (lebih singkat/dengan gambar/contoh hasil)? Saya bisa buatkan.