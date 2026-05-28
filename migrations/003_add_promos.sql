-- Promos & Flash Sales
CREATE TABLE IF NOT EXISTS promos (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    product_id INT NOT NULL,
    promo_price NUMERIC(12,2) NOT NULL,
    start_date TIMESTAMP NOT NULL,
    end_date TIMESTAMP NOT NULL,
    max_qty INT NOT NULL DEFAULT 0,
    used_qty INT NOT NULL DEFAULT 0,
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Index for fast lookup: active promos by product_id within date range
CREATE INDEX IF NOT EXISTS idx_promos_product_active
    ON promos (product_id, is_active, start_date, end_date);
