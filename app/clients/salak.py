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

def get_product_cogs(product_id: int) -> float:
    """
    Fetch product cost of goods sold (COGS) from Salak.
    GET /products/{id}/cogs
    Returns the COGS value as a float.
    Raises HTTPException on error.
    """
    url = f"{settings.SALAK_URL}/products/{product_id}/cogs"
    try:
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        return float(data.get("cogs", 0.0))
    except requests.exceptions.RequestException as e:
        raise RuntimeError(f"Failed to fetch COGS from Salak for product {product_id}: {e}")
