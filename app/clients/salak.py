import requests
from ..config import settings

def reserve_stock(items):
    """
    items: list of {'product_id': int, 'quantity': int}
    Returns Salak response JSON.
    Uses Salak's /stock-out endpoint to deduct/reserve stock.
    """
    url = f"{settings.SALAK_URL}/stock-out"
    payload = {"product_id": None, "warehouse_id": 1}  # placeholder; refactor after Salak endpoint defined
    # For now, mock or adjust when actual Salak reserve endpoint exists
    # TODO: Replace with actual Salak reservation endpoint
    raise NotImplementedError("Salak reservation endpoint not yet implemented")
