# sapa-outreach

Sistem outreach email dengan AI dan follow-up manual untuk pasar Indonesia.

> **Status: dalam pengembangan.** Belum siap untuk mengirim email ke calon klien sungguhan.

Proyek ini adalah **versi modifikasi dari [Sellbird](https://github.com/ethanplusai/sellbird)**
dan bukan produk resmi Sellbird. Daftar perubahannya ada di
[`engine/MODIFICATIONS.md`](engine/MODIFICATIONS.md).

## Yang ditambahkan

Halaman **Follow-up**: siapa saja yang perlu Anda tangani sendiri.

- **Dijawab:** balasan yang menunggu Anda, yang terlama di atas.
- **Tidak dijawab:** yang tetap sepi 3 hari setelah semua email otomatis terkirim, maksimal 10 per hari.
- Mengambil alih satu orang menghentikan email otomatis ke orang itu dan rekan di instansi yang sama.

## Menjalankan (Windows, Python 3.11+)

```powershell
cd engine
python -m venv .venv
.venv\Scripts\python -m pip install -e .
.venv\Scripts\sellbird dashboard
```

Buka link yang muncul, lalu pilih **Outbound → Follow-up**. Link itu berisi kunci masuk, jadi jangan dibagikan.

## Rencana

- [ ] Konektor API AI
- [ ] Gaya email bahasa Indonesia
- [ ] Deteksi permintaan berhenti dalam bahasa Indonesia
- [ ] Import data sekolah

## Lisensi

[AGPL-3.0-only](LICENSE). Hak cipta Sellbird ada pada pemegang aslinya, lihat
[`engine/NOTICE`](engine/NOTICE).
