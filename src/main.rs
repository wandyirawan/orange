use clap::Parser;

use orange::cli::{Cli, Command};

#[tokio::main]
async fn main() -> anyhow::Result<()> {
    let cli = Cli::parse();

    match &cli.command {
        // Tanpa subcommand = serve, pola sanca/salak: binary utama adalah server.
        Some(Command::Migrate) => orange::cli::run_migrate().await,
        Some(Command::Serve) | None => orange::startup::run().await,
    }
}
