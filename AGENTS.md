# AGENTS.md — Orange (Sales & Order Core Rumman · Rust + PostgreSQL)

Dokumen ini **sumber kebenaran** orange. Baca utuh sebelum menulis kode.
Stack lama (Python/FastAPI) diarsipkan utuh di branch `totem` — hanya
referensi, jangan jadi dasar keputusan baru.

---

## 1. Apa yang dibangun

Orange = kertas order Rumman: satu sumber kebenaran soal **sales order** —
order masuk dari channel (Kelapa/POS/B2B), reservasi stok lewat salak,
invoice, dan lifecycle pembayaran. Ditulis ulang di Rust di atas kit
[pomace](https://github.com/wandyirawan/pomace) mengikuti pola salak: axum +
sqlx + tokio, auth sanca, telemetry, health — semua wiring non-DB datang dari
pomace, bukan ditulis ulang di sini.

- **Reservasi stok bukan urusan sendiri.** Orange tidak menyimpan stok;
  yang berhak memindahkan stok hanya salak (buku kas). Order orange memicu
  reservasi via event salak (`rumman.inventory.*`) / API salak — sub-tiket
  domain.
- **Event: `rumman.sales.order.*`** — orange producer untuk domain `sales`,
  konsumen event `rumman.inventory.*` dari salak. Kontrak envelope v0:
  `pomace/AGENTS.md §3` (topik `rumman.<domain>.<event>`, envelope
  `{event_id, occurred_at, producer, data}`, SKU immutable sebagai join key).
  Implementasi masuk sub-tiket.
- **Product master bukan urusan orange.** Sku, nama, harga jual = katalog
  granate; COGS/stock = salak. Stack lama memanggil `GET /products/{id}/cogs`
  di salak totem — endpoint itu tidak ada di salak-rs (product master pindah
  granate), jadi sub-tiket domain WAJIB memutuskan ulang sumber COGS, bukan
  menyalin blind dari totem.

### Status saat ini (fase 1 — scaffold)

Crate Rust (edition 2024) di atas pomace `boot()`: config fail-fast
(`DATABASE_URL` wajib; `IAM_*` opsional — setengah terisi = error; `NATS_URL`
opsional — dibaca tapi belum dikonsumsi), pool sqlx (eager runtime, lazy
test), CLI `serve|migrate` (migrasi tertanam di binary), compose dev DB
postgres 18 (5437), CI (fmt + clippy + test, postgres service). Route api
masih kosong — hanya `/healthz` + `/readyz` dari pomace. **Belum ada:
skema DB, domain order, auth sanca middleware, event, registry.**

## 2. Invariant yang tidak boleh dilanggar

1. **Fail-closed.** Env wajib kosong = mati di boot (`config.rs` fail-fast).
   Route yang tidak punya izin jelas = tertutup. Auth middleware tidak
   dipasang setengah-setengah.
2. **Stok hanya lewat salak.** Orange tidak pernah menulis stok; reservasi
   lewat event/API salak, konfirmasi balik lewat event. Tidak ada tabel
   stok di DB orange.
3. **Order idempotent lintas service.** Reservasi stok & invoice ke accounting
   wajib punya kunci idempotensi (`Nats-Msg-Id` / id baris lokal) — at-least-once
   adalah asumsi bus (lihat salak AGENTS.md §7).
4. **SQL ditulis tangan, dicek saat compile** lewat macro sqlx (`query!`/
   `query_as!`) — pola salak. Tidak ada ORM. Cache `.sqlx/` di-commit supaya
   build tetap hijau tanpa DB.
5. **Migrasi hanya lewat `sqlx migrate`** (`make migrate` atau subcommand
   `orange migrate`). Tidak ada DDL manual di psql.
6. **Business logic tidak masuk pomace.** Apa pun tentang order/invoice/promo
   hidup di orange, di `domain/`.

## 3. Struktur direktori + aturan dependency

Aturan arah dependency (tidak boleh ada siklus):

```
api/        transport: parse request, validasi bentuk, encode JSON
    ↓
domain/     use-case: aturan order, reservasi salak, invoice
    ↓
db/         primitif: SQL bertipe (query!), pool
    ↓
config.rs  state.rs  startup.rs  infrastruktur
```

- `api/` tidak merender HTML — orange service-to-service + channel JSON,
  satu muka (pola salak, bukan sanca).
- `db/` tidak boleh `use crate::api` atau `crate::domain`. Hanya SQL + tipe.
- `domain/` boleh memanggil `db/`, tidak merender HTML.
- `api/` hanya memanggil `domain/`.
- `events.rs` (sub-tiket) = infrastruktur: tipe envelope + worker NATS +
  transactional outbox — pola salak #8 (outbox di tx yang sama dengan
  perubahan order; `NATS_URL` tidak diset = worker mati + warning).
- Tanpa `mod.rs` — gaya Rust 2018+: `api.rs` + `api/`, `db.rs` + `db/`.

```
~/Sandbox/orange/
├── AGENTS.md                  # dokumen ini
├── Cargo.toml                 # pomace (git, rev pin) + axum 0.8 + sqlx 0.9
├── Cargo.lock                 # di-commit (ini aplikasi, bukan library)
├── rust-toolchain.toml        # pin 1.100.1 + clippy + rustfmt
├── .env.example               # nama variabel, tanpa nilai
├── compose.yaml               # postgres 18 dev (5437)
├── Makefile                   # db, dev, migrate, prepare, test, clippy
├── migrations/                # kosong — skema masuk sub-tiket domain
├── src/
│   ├── main.rs                # parse CLI → serve | migrate
│   ├── lib.rs                 # deklarasi modul (crate lib, untuk tests/)
│   ├── cli.rs                 # clap derive: serve | migrate (pola salak)
│   ├── config.rs              # env → Config, fail-fast, lewat pomace::config
│   ├── state.rs               # AppState { cfg, pool, auth? }
│   ├── startup.rs             # build_app() → Router; run() → serve
│   ├── api.rs                 # router: kosong — route domain sub-tiket
│   └── db.rs                  # pool init (eager + lazy)
├── tests/
│   ├── config.rs              # fail-fast config (reader tiruan, no env race)
│   └── boot_smoke.rs          # build_app: healthz 200, readyz 503 sebelum ready
└── .github/workflows/ci.yml   # fmt + clippy -D warnings + test (postgres 18)
```

### Resep menambah satu fitur (sub-tiket domain ke depan)

1. `migrations/000N_*.sql` → `make migrate`
2. `src/db/<area>.rs` — query bertipe `query_as!`
3. `src/domain/<area>.rs` — use-case + validasi bisnis
4. `src/api/<area>.rs` — handler tipis + daftarkan route
5. Registry pomace: daftarkan route + permission sebelum bisa di-hit
6. `make prepare` (refresh `.sqlx`) → `make fmt clippy test` → commit

## 4. Stack

| Layer | Pilihan | Versi |
|---|---|---|
| Rust | edition 2024, rustc | 1.100.1 (pinned di rust-toolchain.toml) |
| Kit | pomace (git, rev pin) | `1515934c97ef52a500ea7a25b59a8ca99e02349f` |
| HTTP | axum | 0.8.9 |
| Async | tokio | 1.54.1 |
| DB | sqlx (postgres, macros, migrate, uuid, time, tls-rustls) | 0.9.0 |
| Serialisasi | serde + serde_json | 1.0.229 |
| Log | tracing + tracing-subscriber | 0.1.44 / 0.3.23 (via pomace) |
| CLI | clap (derive) | 4.6.7 |
| Error di lapisan bootstrap | anyhow | 1 |
| ID | uuid v7 | 1.29.0 |
| DB | PostgreSQL | 18 |

Versi mengikuti salak/pomace — jangan menebak versi baru sebelum salak
bergeser. **Dependency pomace di-pin ke rev** (bukan `branch = "main"`)
supaya build orange tidak ikut bergerak saat kit masih pre-1.0; naikkan rev
secara sadar per commit, bukan pasif. Pin `1515934` = origin-main hijau
salak (redact engine + tracing layer otomatis di `boot()`) — salak #7/#8
sudah diverifikasi di rev ini.

**Belum masuk Cargo.toml (ditambah saat sub-tiketnya):** `async-nats`
(worker event), `reqwest` (client salak/accounting + proxy login),
`futures-util`/`jsonwebtoken`/`rsa` (dev-deps test auth).

## 5. Konfigurasi env

Fail-fast: env wajib kosong = proses mati di boot, bukan 500 di request
pertama. Semua bacaan lewat helper `pomace::config` (`required_env` /
`optional_env`; nilai kosong `FOO=` dianggap tidak diset).

| Env | Wajib | Default | Isi |
|---|---|---|---|
| `DATABASE_URL` | ✅ | — | `postgres://orange:orange@localhost:5437/orange_dev` |
| `ORANGE_BIND` | — | `127.0.0.1:4003` | alamat listen (4003 = port warisan orange) |
| `LOG_FORMAT` | — | `pretty` | `pretty` di dev, `json` di prod (dibaca pomace telemetry) |
| `RUST_LOG` | — | `info` | filter tracing, mis. `info,orange::db=debug` |
| `IAM_URL` | — | — | base URL IAM sanca; dengan `IAM_JWKS_URL` → auth siap dipasang |
| `IAM_JWKS_URL` | — | — | `IAM_URL + /.well-known/jwks.json`; fetch sekali di boot |
| `IAM_JWT_ISSUER` | — | — | opsional, dicek hanya kalau diset |
| `IAM_JWT_AUDIENCE` | — | — | app slug `orange`; aud tetap wajib ada di token walau tidak diset |
| `IAM_APP_SLUG` | — | `orange` | slug app yang disuntikkan body `/auth/login` |
| `MUTATING_ROLES` | — | `admin,superadmin` | role yang boleh mutasi; `["*"]` = semua role |
| `NATS_URL` | — | — | server NATS; **dibaca tapi belum dikonsumsi** — worker event masuk sub-tiket |

Aturan IAM_*: **keduanya kosong atau keduanya terisi** — setengah config
lebih berbahaya daripada tidak ada. `REDACTION_LEVEL`/`REDACTION_CONFIG`
dibaca pomace `boot()` — default `strict`, jangan diset `none` di prod.

**Belum dibaca di config (dipasang saat sub-tiket terkait):**

- `S3_*` — order core tidak menyentuh object store; kontrak media milik
  granate. Jangan tambah pembacaan env S3 sebelum ada tiket yang butuh.
- `SALAK_URL`/`ACCOUNTING_URL` — arah baru: komunikasi ke salak & lime lewat
  event (NATS), bukan HTTP client langsung; kalau sub-tiket domain memutuskan
  butuh panggilan HTTP sinkron (mis. query balasan), keputusan dicatat dulu
  di sini sebelum env ditambah.

## 6. Alur kerja dev

```bash
make db        # postgres 18 di 5437 (compose.yaml)
make migrate   # sqlx migrate run (belum ada file migrasi)
make dev       # cargo watch, restart saat src/ atau migrations/ berubah
make test      # cargo test
make clippy    # cargo clippy --all-targets -- -D warnings
```

- Test config pakai **reader tiruan** (map), bukan `std::env` — mengutak-atik
  env proses racy antar test. Semantik `optional_env` (kosong = unset)
  ditiru di reader, jadi test mendekripsikan perilaku env nyata.
- `build_app()` dipisah dari `run()` supaya test smoke menyusun router yang
  sama persis dengan yang diserve (pola `startup.rs` salak).
- `connect_lazy` untuk test wiring: pool tidak membuka koneksi sampai query
  pertama, jadi smoke test hijau tanpa DB nyata.
- Setelah migrasi/query baru: `make prepare` → commit `.sqlx/`.

## 7. Keputusan terbuka (untuk sub-tiket domain)

1. **Order → reservasi stok via salak**: event `rumman.inventory.*`
   (konsumen) vs panggilan HTTP ke salak-rs — bentuk reservasi salak-rs saat
   ini baru in/out movement, belum ada "reservasi" eksplisit; keputusan bentuk
   kontrak = sub-tiket sendiri, koordinasi dengan salak.
2. **Sumber COGS**: totem memanggil `GET /products/{id}/cogs` di salak —
   endpoint itu hilang di salak-rs (product master pindah granate). COGS
   sendiri = urusan biaya; kemungkinan sumbernya lime (accounting) atau
   granate — wajib diputuskan, JANGAN disalin dari totem.
3. **Promo/flash sale** (tabel `promos` di totem): pertahankan sebagai fitur
   orange (stok promo + jendela waktu + validasi harga vs COGS) atau
   dipindah katalog granate — sub-tiket memutuskan.
4. **Emit `rumman.sales.order.*`**: topik + isi `data` v0
   (`order.created`/`order.paid`/...) mengikuti envelope pomace §3, outbox
   pola salak #8.
5. **Auth sanca**: middleware `pomace::auth` di route mutasi (aud `orange`),
   proxy `/auth/login` untuk channel, `who` = klaim `sub` — pola salak #7.
6. **Registry pomace**: masih skeleton di pomace; enforcement menyusul tiket
   pomace, sementara gate role `MUTATING_ROLES`.

Diperiksa: 2026-12-02 — fase 1 scaffold (totem + crate di atas pomace).
