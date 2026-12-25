# Follow-up Manual Implementation Plan

**Goal:** Halaman Follow-up di dasbor Sellbird. **Spec:** `../specs/2026-12-25-follow-up-manual-design.md`
**Eksekusi:** langsung di sesi ini, test-first. Commit menunggu permintaan pengguna.

- [x] `engine/sellbird/follow_up.py`: `listing(state, settings, now)`, `act(state, prospect_id, action, days, note)`; tabel `follow_ups` (migrasi v24)
- [x] `StateManager.taken_over(prospect_id) -> bool`, `take_over(prospect_id) -> int`, dipakai `Sender._blocked` dan `Handler`
- [x] `GET /api/follow-ups`, `POST /api/follow-ups/{id}` (hanya pemilik, bukan agent)
- [x] Layar "Follow-up" di Outbound, badge, dan item di Today
- [x] Tes: `engine/tests/test_follow_up.py`

**Review focus:** balasan baru setelah Selesai; email yang masih antre; opt-out; rekan satu sekolah dengan email gmail; nomor 08/kantor/rusak.
