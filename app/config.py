from dotenv import load_dotenv
import os
load_dotenv()

class Settings:
    PORT = int(os.getenv("PORT", 8001))
    DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5433/orange")
    SALAK_URL = os.getenv("SALAK_URL", "http://localhost:8000")
    ACCOUNTING_URL = os.getenv("ACCOUNTING_URL", "http://localhost:8003")
    MANGOSTEEN_URL = os.getenv("MANGOSTEEN_URL", "http://localhost:4000")
    MANGOSTEEN_JWKS_URL = os.getenv("MANGOSTEEN_JWKS_URL", "http://localhost:4000/api/.well-known/jwks.json")
    ENV = os.getenv("ENV", "development")

settings = Settings()
