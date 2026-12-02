# ⚠️ Arsip — stack lama sebelum rewrite Rust. Aktif: main.

# Orange — Sales Microservice

Sales microservice (Python/FastAPI + Granian) for Pomegranate ecosystem.
Single source of truth for orders, sales order lifecycle, invoicing, and delivery coordination.

## Overview

Orange handles sales orders from all channels: Kelapa (e-commerce), POS, B2B.
It manages Sales Order creation, stock reservation via Salak, invoice generation, and delivery order creation.

### Integration with Pomegranate Ecosystem

```
[Channels: Kelapa / POS / B2B]
     ↓ (call POST /sales-orders with JWT)
[Orange Sales] ←→ [Salak (inventory reserve)]
[Orange Sales] → [Accounting (invoice forwarding)]
[Granate] ← read-only order data
```

### Key Features

- **Multi-channel order intake** — unified Sales Order regardless of channel
- **Order lifecycle** — pending → confirmed → invoiced → paid → delivered
- **Stock reservation** — delegates to Salak inventory service
- **Invoice generation** — creates invoice records, notifies Accounting
- **Delivery order** — creates delivery notes with tracking for 3rd party couriers

## Architecture

Small single-file routers (mirrors Salak pattern):

```
orange/
├── app/
│   ├── main.py           # FastAPI app, includes routers, startup migrations
│   ├── config.py         # Settings (dotenv)
│   ├── db.py             # Raw psycopg2 helper (RealDictCursor)
│   ├── auth.py           # JWT verification (Mangosteen)
│   ├── utils.py          # Number generators
│   ├── schemas/          # Pydantic models per domain
│   ├── services/         # Pure business logic (order_service)
│   ├── clients/          # External API clients (Salak, Accounting)
│   └── routers/          # Route groups: health, auth, sales_orders
├── migrations/           # SQL migrations (mirrors Salak)
├── migrate.py            # Custom migration runner
├── Makefile              # Dev commands (mirrors Salak)
├── pyproject.toml        # Dependencies
└── .env.example          # Env template
```

**Tech Stack (identical to Salak):**

| Component | Technology |
|-----------|------------|
| Framework | FastAPI (sync routes) |
| Server | Granian (ASGI) |
| Database | PostgreSQL (raw psycopg2) |
| Auth | JWT via Mangosteen (JWKS/RSA) |
| HTTP client | `requests` for external calls |
| Configuration | `python-dotenv` |
| Validation | `pydantic` models |

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Service health check (no auth) |
| POST | `/auth/login` | Proxy login to Mangosteen, returns JWT |
| POST | `/sales-orders` | Create sales order (requires JWT) |

All commerce endpoints require JWT from Mangosteen. Use `/auth/login` to obtain token.

## Prerequisites

- Python >= 3.12
- [uv](https://github.com/astral-sh/uv) (package manager)
- Docker & Docker Compose (for Postgres infra)
- [Salak service](https://github.com/wandyirawan/salak) running on port 4002 (for inventory)
- [Mangosteen service](https://github.com/wandyirawan/mangosteen) running on port 4001 (for auth)

## Quick Start

### 1. Clone & Install

```bash
git clone https://github.com/your-org/orange.git
cd orange
uv sync
```

### 2. Start Infra (Postgres + run migrations)

```bash
make infra
make migrate
```

Or with one command:

```bash
make dev
```

### 3. Verify Health

```bash
curl http://localhost:4003/health
# {"status": "ok", "service": "orange"}
```

### 4. Get JWT (via Mangosteen)

```bash
curl -X POST http://localhost:4001/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@example.com","password":"secret"}'
```

### 5. Create Sales Order

```bash
curl -X POST http://localhost:4003/sales-orders \
  -H "Authorization: Bearer <JWT>" \
  -H "Content-Type: application/json" \
  -d '{ ... order payload ... }'
```

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `PORT` | `4003` | Listen port |
| `DATABASE_URL` | `postgresql://postgres:postgres@localhost:5433/orange` | PostgreSQL connection |
| `SALAK_URL` | `http://localhost:4002` | Salak inventory service URL |
| `ACCOUNTING_URL` | `http://localhost:4005` | Accounting service URL (future) |
| `MANGOSTEEN_URL` | `http://localhost:4001` | Mangosteen auth URL |
| `MANGOSTEEN_JWKS_URL` | `http://localhost:4001/api/.well-known/jwks.json` | JWKS endpoint |

## Database Migrations

SQL migration files in `migrations/` are applied automatically on service startup (see `app/main.py`).
Manual migration: `uv run python migrate.py`.

**Current migration:** `migrations/001_init.sql` creates:
- `sales_orders` — main order table
- `order_items` — line items per order
- `delivery_orders` — delivery instructions (one-to-one with SO)
- `invoices` — invoice records (linked to Accounting service)

## Project Status

- [x] Project skeleton
- [x] Config, DB, utils
- [x] Auth (JWT via Mangosteen)
- [x] Order service (core flow: create → reserve → invoice → notify)
- [x] Routers: health, auth, sales_orders
- [ ] Delivery orders router (POST /delivery-orders)
- [ ] Invoices router (GET, mark-paid)
- [ ] Integration tests with live Postgres + Salak mock

## License

MIT

---

Part of **Pomegranate ecosystem** — Modular ERP, pick the fruits you need. Skip the rest.
