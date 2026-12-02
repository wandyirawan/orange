//! Transport JSON — parse request, validasi bentuk, encode respons.
//!
//! Belum ada route domain: order/reservasi stok salak + emit
//! `rumman.sales.order.*` masuk sub-tiket. Router yang di-merge lewat pomace
//! `boot()` tetap membawa `/healthz` + `/readyz`. Aturan dependency: `api`
//! tidak merender HTML dan hanya memanggil `domain/` (yang belum ada) —
//! lihat AGENTS.md §3.

use axum::Router;

use crate::state::AppState;

/// Router api orange. Kosong sekarang; tiap area baru (order, invoice, promo)
/// tinggal `.route(...)` di sini.
pub fn routes() -> Router<AppState> {
    Router::new()
}
