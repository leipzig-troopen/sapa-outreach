# Halaman "Perlu saya follow-up"

Disetujui pengguna di percakapan, 25 Desember 2026.

**Tujuan:** pemilik tahu sekolah mana yang harus ia tangani sendiri, baik yang membalas maupun yang tidak.

## Pendekatan
- **Dipilih: Sellbird sebagai mesin + penyesuaian Indonesia.** Paling cepat sampai uji nyata; perlu mengikuti pembaruan upstream (AGPL-3.0).
- Bangun sendiri: bebas dan multi-produk, tetapi pengiriman dan balasan harus dibuat ulang.

## Perilaku
- **Dijawab:** percakapan terbuka yang pesan terakhirnya dari mereka, atau yang diserahkan Sellbird. Terlama menunggu di atas.
- **Tidak dijawab:** semua email otomatis selesai dan 3 hari tetap sepi. Yang punya telepon dulu, lalu skor tertinggi. Maksimal 10 per hari.
- Yang minta berhenti, bounce, atau ada di daftar jangan-kirim tidak pernah muncul.
- **Ambil alih** (juga saat menekan Tulis email / WA / Telepon) menghentikan email otomatis ke orang itu dan rekan satu sekolahnya, dan balasan berikutnya tidak dijawab AI. "Kembalikan ke Sellbird" mencabutnya; email yang sudah dibatalkan tidak dihidupkan lagi.
- Ingatkan nanti, Catatan, Selesai, dan Kembalikan. Balasan baru memunculkan kembali orang yang sudah selesai atau ditunda.
- WA dan email hanya dibuka; pengguna yang mengirim.
- Angka 3 hari, 10 per hari, dan kode negara 62 diatur di `follow_up` pada `sellbird.yaml`.

## Bukan bagian ini
WhatsApp otomatis, pencarian sekolah, konektor API AI, import kolom sekolah.
