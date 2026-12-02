//! Orange — sales & order core Rumman.
//!
//! Kertas order: satu sumber kebenaran **sales order** — order masuk dari
//! channel (Kelapa/POS/B2B), reservasi stok lewat salak, invoice, dan
//! lifecycle pembayaran. Dibangun di atas kit
//! [pomace](https://github.com/wandyirawan/pomace) mengikuti pola salak:
//! `api/` → `domain/` → `db/`, config fail-fast, migrasi lewat `sqlx migrate`.
//!
//! Kontrak ekosistem (JWT, event, registry) ada di `AGENTS.md`.

pub mod api;
pub mod cli;
pub mod config;
pub mod db;
pub mod startup;
pub mod state;
