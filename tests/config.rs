//! Config fail-fast: env wajib kosong = error di boot. Test memakai reader
//! tiruan (map), bukan env proses — mengutak-atik `std::env` akan racy
//! antar test.

use orange::config::Config;

/// Map sederhana sebagai sumber env tiruan.
fn env_of<'a>(pairs: &'a [(&'a str, &'a str)]) -> impl Fn(&str) -> Option<String> + 'a {
    let owned: Vec<(String, Option<String>)> = pairs
        .iter()
        // Tiruan `optional_env`: nilai kosong dianggap tidak diset.
        .map(|(k, v)| {
            (
                k.to_string(),
                if v.is_empty() {
                    None
                } else {
                    Some(v.to_string())
                },
            )
        })
        .collect();
    move |key| {
        owned
            .iter()
            .find(|(k, _)| k == key)
            .and_then(|(_, v)| v.clone())
    }
}

#[test]
fn database_url_wajib() {
    let err = Config::from_reader(env_of(&[])).expect_err("harus gagal tanpa DATABASE_URL");
    assert_eq!(err.key, "DATABASE_URL");
}

#[test]
fn database_url_kosong_dianggap_tidak_diset() {
    let err = Config::from_reader(env_of(&[("DATABASE_URL", "")])).expect_err("harus gagal");
    assert_eq!(err.key, "DATABASE_URL");
}

#[test]
fn config_minimal_memakai_default_bind() {
    let cfg = Config::from_reader(env_of(&[("DATABASE_URL", "postgres://x/y")]))
        .expect("config minimal harus sah");
    assert_eq!(cfg.database_url, "postgres://x/y");
    assert_eq!(cfg.bind, "127.0.0.1:4003");
    assert!(cfg.iam.is_none(), "IAM_* tidak diset = auth tidak dipasang");
}

#[test]
fn orange_bind_override() {
    let cfg = Config::from_reader(env_of(&[
        ("DATABASE_URL", "postgres://x/y"),
        ("ORANGE_BIND", "0.0.0.0:4003"),
    ]))
    .expect("config harus sah");
    assert_eq!(cfg.bind, "0.0.0.0:4003");
}

// NATS_URL — opsional: scaffold hanya membaca, worker event masuk sub-tiket.
#[test]
fn nats_url_default_none() {
    let cfg = Config::from_reader(env_of(&[("DATABASE_URL", "postgres://x/y")]))
        .expect("config minimal harus sah");
    assert!(
        cfg.nats_url.is_none(),
        "NATS_URL tidak diset = worker event tidak menyala"
    );
}

#[test]
fn nats_url_kosong_dianggap_tidak_diset() {
    let cfg = Config::from_reader(env_of(&[
        ("DATABASE_URL", "postgres://x/y"),
        ("NATS_URL", ""),
    ]))
    .expect("config harus sah");
    assert!(cfg.nats_url.is_none(), "NATS_URL= kosong = tidak diset");
}

#[test]
fn nats_url_dibaca_dari_env() {
    let cfg = Config::from_reader(env_of(&[
        ("DATABASE_URL", "postgres://x/y"),
        ("NATS_URL", "nats://localhost:4225"),
    ]))
    .expect("config harus sah");
    assert_eq!(cfg.nats_url.as_deref(), Some("nats://localhost:4225"));
}

#[test]
fn iam_lengkap_dibaca() {
    let cfg = Config::from_reader(env_of(&[
        ("DATABASE_URL", "postgres://x/y"),
        ("IAM_URL", "http://iam:8080"),
        ("IAM_JWKS_URL", "http://iam:8080/.well-known/jwks.json"),
        ("IAM_JWT_AUDIENCE", "orange"),
    ]))
    .expect("config harus sah");

    let iam = cfg.iam.expect("IAM_* lengkap = Some");
    assert_eq!(iam.iam_url, "http://iam:8080");
    assert_eq!(iam.iam_jwks_url, "http://iam:8080/.well-known/jwks.json");
    assert_eq!(iam.jwt_audience.as_deref(), Some("orange"));
    assert!(iam.jwt_issuer.is_none());
}

#[test]
fn iam_setengah_terisi_itu_error() {
    // IAM_URL ada, JWKS kosong → gagal sekarang, bukan 500 di request pertama.
    let err = Config::from_reader(env_of(&[
        ("DATABASE_URL", "postgres://x/y"),
        ("IAM_URL", "http://iam:8080"),
    ]))
    .expect_err("harus gagal");
    assert_eq!(err.key, "IAM_URL/IAM_JWKS_URL");
}

#[test]
fn iam_app_slug_default_orange_dan_bisa_ditimpa() {
    let minimal = Config::from_reader(env_of(&[
        ("DATABASE_URL", "postgres://x/y"),
        ("IAM_URL", "http://iam:8080"),
        ("IAM_JWKS_URL", "http://iam:8080/.well-known/jwks.json"),
    ]))
    .expect("config harus sah");
    let iam = minimal.iam.expect("Some");
    assert_eq!(iam.app_slug, "orange", "default = slug app orange");

    let override_ = Config::from_reader(env_of(&[
        ("DATABASE_URL", "postgres://x/y"),
        ("IAM_URL", "http://iam:8080"),
        ("IAM_JWKS_URL", "http://iam:8080/.well-known/jwks.json"),
        ("IAM_APP_SLUG", "orange-staging"),
    ]))
    .expect("config harus sah");
    assert_eq!(override_.iam.unwrap().app_slug, "orange-staging");
}

#[test]
fn mutating_roles_default_dan_override() {
    let minimal = Config::from_reader(env_of(&[
        ("DATABASE_URL", "postgres://x/y"),
        ("IAM_URL", "http://iam:8080"),
        ("IAM_JWKS_URL", "http://iam:8080/.well-known/jwks.json"),
    ]))
    .expect("config harus sah");
    let iam = minimal.iam.expect("Some");
    assert_eq!(iam.mutating_roles, vec!["admin", "superadmin"]);

    let wildcard = Config::from_reader(env_of(&[
        ("DATABASE_URL", "postgres://x/y"),
        ("IAM_URL", "http://iam:8080"),
        ("IAM_JWKS_URL", "http://iam:8080/.well-known/jwks.json"),
        ("MUTATING_ROLES", "sales,kepala-toko"),
    ]))
    .expect("config harus sah");
    assert_eq!(
        wildcard.iam.unwrap().mutating_roles,
        vec!["sales", "kepala-toko"]
    );
}

#[test]
fn auth_config_murni_dari_reader() {
    let cfg = Config::from_reader(env_of(&[
        ("DATABASE_URL", "postgres://x/y"),
        ("IAM_URL", "http://iam:8080"),
        ("IAM_JWKS_URL", "http://iam:8080/.well-known/jwks.json"),
        ("IAM_JWT_AUDIENCE", "orange"),
        ("MUTATING_ROLES", "sales"),
    ]))
    .expect("config harus sah");
    let auth = orange::config::auth_config(cfg.iam.as_ref().unwrap());
    assert_eq!(auth.iam_url, "http://iam:8080");
    assert_eq!(auth.mutating_roles, vec!["sales"]);
    assert_eq!(auth.jwt_audience.as_deref(), Some("orange"));
}
