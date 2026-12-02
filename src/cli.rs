use anyhow::Context;
use clap::{Parser, Subcommand};

use crate::config::Config;

/// Orange — sales & order core Rumman (kertas order, reservasi stok salak).
#[derive(Parser, Debug)]
#[command(name = "orange", version, about)]
pub struct Cli {
    #[command(subcommand)]
    pub command: Option<Command>,
}

#[derive(Subcommand, Debug)]
pub enum Command {
    /// Jalankan server HTTP (axum di atas pomace boot).
    Serve,
    /// Terapkan migrasi database yang tertanam di binary (`sqlx::migrate!`).
    Migrate,
}

/// Subcommand `migrate`: buka pool, jalankan migrasi tertanam, tutup.
///
/// Migrasi di-embed saat compile (`sqlx::migrate!("./migrations")`), jadi
/// binary tidak butuh folder migrations saat deploy — keputusan yang sama
/// dengan salak di AGENTS.md-nya.
pub async fn run_migrate() -> anyhow::Result<()> {
    let cfg = Config::from_env()?;
    let pool = crate::db::connect(&cfg.database_url).await?;

    let migrator = sqlx::migrate!("./migrations");
    tracing::info!(jumlah = migrator.migrations.len(), "menjalankan migrasi");
    migrator
        .run(&pool)
        .await
        .context("migrasi database gagal")?;

    pool.close().await;
    tracing::info!("migrasi selesai");
    Ok(())
}
