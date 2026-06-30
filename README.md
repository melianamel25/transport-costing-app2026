# Streamlit Transportation Costing App

Mini app ini memindahkan logika dari workbook `Transportation_Costing_Calculator` ke Streamlit.
Data master disimpan di SQLite lokal: `transport_costing.db`.

## Cara Menjalankan

```powershell
cd "C:\Users\melia\Documents\Codex\2026-06-30\bag\outputs\streamlit_transport_costing_app"
python -m pip install -r requirements.txt
streamlit run app.py
```

## Rumus Utama

```text
Konsumsi BBM = Jarak / Konsumsi km per liter
Biaya BBM = Konsumsi BBM * Harga BBM/liter
Biaya Tol = Total Tarif Tol * Multiplier kendaraan
Biaya Ferry + Lain = Tarif Ferry + Biaya Pendukung Lain
Handling Pelabuhan = Biaya handling jika tipe tujuan Pelabuhan
Driver Allowance = CEIL(Estimasi jam / 10) * Driver allowance per hari
Total Cost = BBM + Tol + Ferry/Lain + Handling + Driver Allowance
Rate Jual = Total Cost / (1 - Margin Target)
Margin = Rate Jual - Total Cost
```

## Isi App

- Tab `Costing`: hitung biaya operasional, rate jual, margin, dan breakdown biaya.
- Tab `Quotation`: buat ringkasan quotation sederhana termasuk PPN 11% dan download PDF.
- Tab `Master Data`: tambah, edit, hapus, simpan, dan reset data rute/kendaraan/tarif.

## Deploy ke GitHub + Streamlit Cloud

GitHub Pages tidak bisa menjalankan Streamlit karena app ini butuh server Python. Cara termudah adalah:

1. Buat repository baru di GitHub, misalnya `transport-costing-app`.
2. Upload semua file dalam folder ini ke root repository:
   - `app.py`
   - `requirements.txt`
   - `README.md`
3. Buka Streamlit Community Cloud.
4. Pilih `Create app`.
5. Pilih repository GitHub, branch `main`, dan main file path `app.py`.
6. Klik `Deploy`.

Catatan database:

- SQLite lokal (`transport_costing.db`) praktis untuk demo dan pemakaian lokal.
- Untuk deployment cloud yang datanya harus permanen walau app restart/redeploy, gunakan database eksternal seperti Supabase/PostgreSQL atau Google Sheets.

## Cara Edit Database

1. Buka tab `Master Data`.
2. Edit langsung tabel yang diperlukan.
3. Tambahkan baris baru lewat baris kosong di bagian bawah tabel.
4. Klik `Simpan Database`.
5. Kembali ke tab `Costing`; kalkulator otomatis memakai data terbaru.

Validasi dasar sudah ditambahkan:

- ID rute dan kendaraan wajib terisi dan unik.
- Nama kendaraan wajib unik.
- Setiap rute harus punya tarif.
- Tarif tidak boleh menunjuk ke rute yang belum ada.
- Jarak, estimasi jam, dan konsumsi BBM harus lebih dari 0.
