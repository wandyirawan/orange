# Orange — Sales & Order Core Rumman

[![Powered by Rust](https://img.shields.io/badge/powered%20by-Rust-000000?logo=rust&logoColor=white)](https://www.rust-lang.org/)

Orange itu kertas order Rumman: satu sumber kebenaran soal **sales order** —
order masuk dari channel (Kelapa/POS/B2B), reservasi stok lewat salak,
invoice, dan lifecycle pembayaran. Di-rewrite ke **Rust** di atas kit
[pomace](https://github.com/wandyirawan/pomace) supaya lahir dengan fondasi
yang sama dengan service saudara: axum + sqlx + tokio, auth sanca, telemetry,
health — semua wiring non-DB datang dari pomace, bukan ditulis ulang di sini.

> 🗄️ Stack lama (Python/FastAPI + Granian) diarsipkan utuh di branch
> [`totem`](../../tree/totem) (tag `totem-v0`). Riwayat commit utuh — no
> rewrite, no orphan. Aktif: `main`.

## Status

Fase 1 — scaffold: crate Rust edition 2024 di atas pomace `boot()`, config
fail-fast (`DATABASE_URL` wajib), pool sqlx, CLI `serve|migrate`, compose dev
DB postgres 18 (5437), CI. Belum ada domain: order → reservasi stok via
event/API salak + emit `rumman.sales.order.*` masuk sub-tiket. Kontrak
ekosistem dan struktur: lihat [AGENTS.md](AGENTS.md) (sumber kebenaran).

## Cara jalanin

```bash
make db         # postgres 18 dev di localhost:5437 (compose.yaml)
make migrate    # terapkan migrasi (belum ada — skema masuk sub-tiket)
make dev        # server + auto-reload, listen 127.0.0.1:4003
```

Butuh env `DATABASE_URL` (wajib, fail-fast) — salin `.env.example` ke `.env`
atau biarkan Makefile yang mengeksportnya.

Cek kesehatan:

```bash
curl localhost:4003/healthz   # 200 {"status":"ok"}
curl localhost:4003/readyz    # 503 sampai set_ready dipanggil
```

## Test

```bash
make test       # cargo test — config fail-fast + smoke boot
make clippy     # cargo clippy --all-targets -- -D warnings
make fmt        # cargo fmt --all
```
