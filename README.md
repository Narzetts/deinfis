<p align="center">
  <img src="docs/logo.png" alt="Logo DeInfis" width="480">
</p>

# DeInfis

Skill untuk Claude yang mengubah dokumen atau materi ketikan menjadi infografis siap unduh, dengan opsi website penjelasannya.

## Contoh hasil

Dibuat dengan template dan skrip DeInfis. Semua materinya fiktif. Klik gambar untuk memperbesar.

<table>
<tr>
<td align="center" width="33%"><a href="examples/proses/hasil.png"><img src="examples/proses/hasil.png" alt="Contoh Proses" width="260"></a><br><b>Proses</b></td>
<td align="center" width="33%"><a href="examples/garis-waktu/hasil.png"><img src="examples/garis-waktu/hasil.png" alt="Contoh Garis waktu" width="260"></a><br><b>Garis waktu</b></td>
<td align="center" width="33%"><a href="examples/perbandingan/hasil.png"><img src="examples/perbandingan/hasil.png" alt="Contoh Perbandingan" width="260"></a><br><b>Perbandingan</b></td>
</tr>
</table>

### Carousel Instagram

<p>
  <img src="examples/carousel/hasil-1.png" alt="Slide 1" width="160">
  <img src="examples/carousel/hasil-2.png" alt="Slide 2" width="160">
  <img src="examples/carousel/hasil-3.png" alt="Slide 3" width="160">
  <img src="examples/carousel/hasil-4.png" alt="Slide 4" width="160">
  <img src="examples/carousel/hasil-5.png" alt="Slide 5" width="160">
</p>

## Fitur

- **Banyak sumber materi:** DOCX, PDF, PPTX, XLSX, CSV, TSV, TXT, MD, JSON, gambar, atau teks yang diketik di chat.
- **Ekspor:** PNG, JPG, JPEG, atau PDF.
- **Ukuran bebas:** preset atau ukuran sendiri (px, mm, cm, in), portrait maupun landscape.
- **Desain fleksibel:** dibuatkan Claude, sesuai gaya yang diminta, atau mengikuti referensi.
- **Website penjelasan** (opsional).
- **Template:** proses, garis waktu, perbandingan, carousel, dan poster padat.
- **Font bawaan:** Poppins dan Source Serif 4.
- **Identitas warna:** warna sendiri lewat `brand.json`.
- **Persetujuan ringkasan** sebelum desain dibuat (dilewati jika kamu minta langsung dibuatkan).
- **Pemeriksaan otomatis:** ekspor infografis ditolak jika ada teks keluar kanvas atau bertumpuk, isi terpotong, kontras rendah, isian template tersisa, atau unsur desain yang dilarang. Angka yang tidak ada di materi sumber diperingatkan.

## Pemasangan

### Claude (web atau aplikasi)

1. Unduh `deinfis.skill` dari repo ini, atau kompres folder `deinfis/` menjadi ZIP.
2. Unggah di pengaturan Skills pada Claude.
3. Aktifkan skill. Fitur eksekusi kode juga harus aktif.

### Claude Code

```bash
git clone https://github.com/Narzetts/deinfis.git
mkdir -p ~/.claude/skills
cp -r deinfis/deinfis ~/.claude/skills/
```

## Kebutuhan

Diperlukan Python 3. Jika paket berikut belum tersedia, pasang dari folder utama repo:

```bash
pip install -r requirements.txt
playwright install chromium
```

Tambahan opsional:

- **LibreOffice** (`soffice`) untuk DOC, PPT, XLS, ODT, ODP, ODS, RTF, dan HTML.
- **Poppler** (`pdftoppm`) untuk melihat PDF hasil scan sebagai gambar.

## Cara pakai

Lampirkan file atau tulis materi, lalu minta, misalnya:

- "Buatkan infografis dari file ini, ukuran A4 portrait."
- "Jadikan materi ini visual untuk Instagram story."
- "Rangkum jadi satu gambar dan buatkan juga website penjelasannya."

Pilihan yang belum disebut akan ditanyakan. Default-nya PNG, portrait, A4, desain dibuatkan Claude, tanpa website.

## Ukuran preset

`a5`, `a4`, `a3`, `letter`, `ig-post`, `ig-portrait`, `story`, `slide-hd`, `banner`

Contoh ukuran sendiri: `1080x1920px`, `21x29.7cm`, `210x297mm`, `8x10in`

## Aturan desain bawaan

Unsur berikut tidak dipakai kecuali diminta secara jelas: gradient, emoji/emoticon, warna neon, efek glow, dan tab samping warna-warni pada blok konten.

## Menjalankan skrip secara manual

Jalankan dari dalam folder `deinfis/`:

```bash
# Ekstrak teks dari dokumen
python scripts/extract.py materi.docx -o materi.md

# Ekspor HTML menjadi gambar dan PDF
python scripts/render.py infografis.html --size a4 --orientation portrait --formats png,pdf --source materi.md --brand brand.json --out hasil/nama

# Periksa website penjelasan di lebar HP dan laptop
python scripts/render.py situs.html --web --out hasil/cek-situs
```

HTML untuk infografis harus memakai satu elemen `<div class="canvas">` per halaman. `--source` dan `--brand` bersifat opsional. Contoh `brand.json`:

```json
{"utama": "#16294d", "aksen": "#0f7f80", "aksen2": "#a55509", "latar": "#eaf0f7", "teks": "#14213d"}
```

Pemeriksaan kontras, teks bertumpuk, isian tersisa, dan angka hanya berlaku untuk infografis, bukan website. Teks di SVG atau di atas gambar perlu dicek manual.

Tambahkan `--scale 3.125` untuk PNG/JPG 300 DPI.

## Struktur
```
deinfis/
|-- SKILL.md                  # Instruksi utama
|-- LICENSE.txt
|-- requirements.txt
|-- assets/
|   |-- carousel.html
|   |-- garis-waktu.html
|   |-- perbandingan.html
|   |-- poster-padat.html
|   |-- proses.html
|   `-- fonts/                # Font bawaan dan lisensinya
|-- references/
|   |-- contoh-gaya.md
|   |-- desain.md
|   `-- website.md
`-- scripts/
    |-- extract.py            # Dokumen ke Markdown
    `-- render.py             # Pemeriksaan dan ekspor
```

## Lisensi

Kode dan template memakai lisensi MIT, Copyright (c) 2026 Narzetts (lihat `LICENSE`). Font di `deinfis/assets/fonts/` memakai SIL Open Font License, teksnya ada di folder yang sama.
