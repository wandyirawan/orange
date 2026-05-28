from .health import router as health_router
from .auth import router as auth_router
from .sales_orders import router as sales_orders_router
from .invoices import router as invoices_router

__all__ = ["health_router", "auth_router", "sales_orders_router", "invoices_router"]
