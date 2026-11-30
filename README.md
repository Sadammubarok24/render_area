# render_area

Repository khusus untuk kebutuhan **render video** (lokal maupun otomatis di cloud menggunakan **GitHub Actions + FFmpeg**).

## Struktur Folder

```text
render_area/
├── .github/workflows/
│   └── render-video.yml   # Workflow GitHub Actions untuk render video di cloud
├── input/                 # Simpan file sumber (video, gambar, audio) di sini
├── output/                # Hasil render (.mp4) akan tersimpan di sini (di-gitignore)
├── scripts/
│   └── render.sh          # Script render utama berbasis FFmpeg
└── README.md
```

## Cara Penggunaan

### 1. Render via GitHub Actions (Cloud)
1. Buka tab **Actions** di repository GitHub ini.
2. Pilih workflow **Render Video**.
3. Klik **Run workflow** dan isi parameter (nama file input di `input/`, nama file output, resolusi, FPS, durasi test).
4. Setelah selesai, unduh hasil render pada bagian **Artifacts**.

> Jika `input_file` dikosongkan, workflow otomatis membuat video test-card (`testsrc2`) berdurasi sesuai parameter agar pipeline bisa langsung diuji.

### 2. Render Lokal (Membutuhkan `ffmpeg`)
Pastikan `ffmpeg` sudah terpasang, lalu jalankan:

```bash
chmod +x scripts/render.sh
./scripts/render.sh
```

Atau dengan parameter khusus:

```bash
INPUT_FILE="input/contoh.mp4" OUTPUT_FILE="output/hasil.mp4" RESOLUTION="1920x1080" FPS="30" ./scripts/render.sh
```
