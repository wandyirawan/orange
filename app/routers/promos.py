from fastapi import APIRouter, Depends, HTTPException, Query
from typing import Optional
import psycopg2
from psycopg2.extras import RealDictCursor
import logging
from ..config import settings
from ..schemas.promos import (
    PromoCreate,
    PromoUpdate,
    PromoResponse,
    PromoListResponse,
    PromoDisableResponse,
)
from ..schemas.common import ErrorResponse
from ..clients.salak import get_product_cogs
from ..auth import verify_token

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post(
    "",
    response_model=PromoResponse,
    status_code=201,
    responses={400: {"model": ErrorResponse}, 500: {"model": ErrorResponse}},
)
def create_promo(promo_data: PromoCreate, user: dict = Depends(verify_token)):
    """
    Create a new promo/flash sale.
    Validates promo_price >= COGS from Salak. Rejects with 400 if below.
    """
    # Validate promo_price >= COGS
    try:
        cogs = get_product_cogs(promo_data.product_id)
        if promo_data.promo_price < cogs:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"promo_price {promo_data.promo_price} is below COGS {cogs} "
                    f"for product {promo_data.product_id}"
                ),
            )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"COGS fetch failed for product {promo_data.product_id}: {e}")
        raise HTTPException(
            status_code=502,
            detail=f"Failed to validate COGS for product {promo_data.product_id}: {e}",
        )

    conn = None
    try:
        conn = psycopg2.connect(settings.DATABASE_URL, cursor_factory=RealDictCursor)
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO promos (name, product_id, promo_price, start_date, end_date, max_qty)
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING id, name, product_id, promo_price, start_date, end_date,
                          max_qty, used_qty, is_active, created_at, updated_at
                """,
                (
                    promo_data.name,
                    promo_data.product_id,
                    promo_data.promo_price,
                    promo_data.start_date,
                    promo_data.end_date,
                    promo_data.max_qty,
                ),
            )
            row = cur.fetchone()
            conn.commit()

        return PromoResponse(
            id=row["id"],
            name=row["name"],
            product_id=row["product_id"],
            promo_price=float(row["promo_price"]),
            start_date=str(row["start_date"]),
            end_date=str(row["end_date"]),
            max_qty=row["max_qty"],
            used_qty=row["used_qty"],
            is_active=row["is_active"],
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
        )
    except HTTPException:
        raise
    except psycopg2.Error as e:
        logger.exception("Database error creating promo")
        if conn:
            conn.rollback()
        raise HTTPException(status_code=500, detail=f"Database error: {e}")
    except Exception as e:
        logger.exception("Failed to create promo")
        if conn:
            conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if conn:
            conn.close()


@router.get(
    "",
    response_model=PromoListResponse,
    responses={500: {"model": ErrorResponse}},
)
def list_promos(user: dict = Depends(verify_token)):
    """List all promos, newest first."""
    conn = None
    try:
        conn = psycopg2.connect(settings.DATABASE_URL, cursor_factory=RealDictCursor)
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, name, product_id, promo_price, start_date, end_date,
                       max_qty, used_qty, is_active, created_at, updated_at
                FROM promos
                ORDER BY created_at DESC
                """
            )
            rows = cur.fetchall()
            promos = [
                PromoResponse(
                    id=row["id"],
                    name=row["name"],
                    product_id=row["product_id"],
                    promo_price=float(row["promo_price"]),
                    start_date=str(row["start_date"]),
                    end_date=str(row["end_date"]),
                    max_qty=row["max_qty"],
                    used_qty=row["used_qty"],
                    is_active=row["is_active"],
                    created_at=str(row["created_at"]),
                    updated_at=str(row["updated_at"]),
                )
                for row in rows
            ]
            return PromoListResponse(promos=promos, total=len(promos))
    except psycopg2.Error as e:
        logger.exception("Database error listing promos")
        raise HTTPException(status_code=500, detail=f"Database error: {e}")
    except Exception as e:
        logger.exception("Failed to list promos")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if conn:
            conn.close()


@router.get(
    "/active",
    response_model=PromoListResponse,
    responses={500: {"model": ErrorResponse}},
)
def list_active_promos(user: dict = Depends(verify_token)):
    """
    List currently active promos:
    - is_active = true
    - NOW() between start_date and end_date
    - used_qty < max_qty
    """
    conn = None
    try:
        conn = psycopg2.connect(settings.DATABASE_URL, cursor_factory=RealDictCursor)
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, name, product_id, promo_price, start_date, end_date,
                       max_qty, used_qty, is_active, created_at, updated_at
                FROM promos
                WHERE is_active = true
                  AND NOW() >= start_date
                  AND NOW() <= end_date
                  AND used_qty < max_qty
                ORDER BY created_at DESC
                """
            )
            rows = cur.fetchall()
            promos = [
                PromoResponse(
                    id=row["id"],
                    name=row["name"],
                    product_id=row["product_id"],
                    promo_price=float(row["promo_price"]),
                    start_date=str(row["start_date"]),
                    end_date=str(row["end_date"]),
                    max_qty=row["max_qty"],
                    used_qty=row["used_qty"],
                    is_active=row["is_active"],
                    created_at=str(row["created_at"]),
                    updated_at=str(row["updated_at"]),
                )
                for row in rows
            ]
            return PromoListResponse(promos=promos, total=len(promos))
    except psycopg2.Error as e:
        logger.exception("Database error listing active promos")
        raise HTTPException(status_code=500, detail=f"Database error: {e}")
    except Exception as e:
        logger.exception("Failed to list active promos")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if conn:
            conn.close()


@router.put(
    "/{id}",
    response_model=PromoResponse,
    responses={404: {"model": ErrorResponse}, 400: {"model": ErrorResponse}, 500: {"model": ErrorResponse}},
)
def update_promo(id: int, promo_data: PromoUpdate, user: dict = Depends(verify_token)):
    """
    Update an existing promo. Only provided fields are updated.
    If promo_price is updated, validates >= COGS.
    """
    conn = None
    try:
        conn = psycopg2.connect(settings.DATABASE_URL, cursor_factory=RealDictCursor)
        with conn.cursor() as cur:
            # Fetch existing promo
            cur.execute("SELECT * FROM promos WHERE id = %s", (id,))
            existing = cur.fetchone()
            if not existing:
                raise HTTPException(status_code=404, detail=f"Promo {id} not found")

            # Build update fields
            updates = []
            values = []

            if promo_data.name is not None:
                updates.append("name = %s")
                values.append(promo_data.name)

            if promo_data.product_id is not None:
                updates.append("product_id = %s")
                values.append(promo_data.product_id)

            if promo_data.promo_price is not None:
                # Validate COGS
                product_id = promo_data.product_id or existing["product_id"]
                try:
                    cogs = get_product_cogs(product_id)
                    if promo_data.promo_price < cogs:
                        raise HTTPException(
                            status_code=400,
                            detail=(
                                f"promo_price {promo_data.promo_price} is below COGS {cogs} "
                                f"for product {product_id}"
                            ),
                        )
                except HTTPException:
                    raise
                except Exception as e:
                    logger.error(f"COGS fetch failed for product {product_id}: {e}")
                    raise HTTPException(
                        status_code=502,
                        detail=f"Failed to validate COGS: {e}",
                    )
                updates.append("promo_price = %s")
                values.append(promo_data.promo_price)

            if promo_data.start_date is not None:
                updates.append("start_date = %s")
                values.append(promo_data.start_date)

            if promo_data.end_date is not None:
                updates.append("end_date = %s")
                values.append(promo_data.end_date)

            if promo_data.max_qty is not None:
                updates.append("max_qty = %s")
                values.append(promo_data.max_qty)

            if promo_data.is_active is not None:
                updates.append("is_active = %s")
                values.append(promo_data.is_active)

            if not updates:
                # Nothing to update, return existing
                return PromoResponse(
                    id=existing["id"],
                    name=existing["name"],
                    product_id=existing["product_id"],
                    promo_price=float(existing["promo_price"]),
                    start_date=str(existing["start_date"]),
                    end_date=str(existing["end_date"]),
                    max_qty=existing["max_qty"],
                    used_qty=existing["used_qty"],
                    is_active=existing["is_active"],
                    created_at=str(existing["created_at"]),
                    updated_at=str(existing["updated_at"]),
                )

            updates.append("updated_at = NOW()")
            values.append(id)

            cur.execute(
                f"""
                UPDATE promos
                SET {', '.join(updates)}
                WHERE id = %s
                RETURNING id, name, product_id, promo_price, start_date, end_date,
                          max_qty, used_qty, is_active, created_at, updated_at
                """,
                values,
            )
            row = cur.fetchone()
            conn.commit()

        return PromoResponse(
            id=row["id"],
            name=row["name"],
            product_id=row["product_id"],
            promo_price=float(row["promo_price"]),
            start_date=str(row["start_date"]),
            end_date=str(row["end_date"]),
            max_qty=row["max_qty"],
            used_qty=row["used_qty"],
            is_active=row["is_active"],
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
        )
    except HTTPException:
        raise
    except psycopg2.Error as e:
        logger.exception("Database error updating promo")
        if conn:
            conn.rollback()
        raise HTTPException(status_code=500, detail=f"Database error: {e}")
    except Exception as e:
        logger.exception("Failed to update promo")
        if conn:
            conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if conn:
            conn.close()


@router.post(
    "/{id}/disable",
    response_model=PromoDisableResponse,
    responses={404: {"model": ErrorResponse}, 500: {"model": ErrorResponse}},
)
def disable_promo(id: int, user: dict = Depends(verify_token)):
    """Deactivate a promo by setting is_active = false."""
    conn = None
    try:
        conn = psycopg2.connect(settings.DATABASE_URL, cursor_factory=RealDictCursor)
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE promos
                SET is_active = false, updated_at = NOW()
                WHERE id = %s
                RETURNING id, is_active
                """,
                (id,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail=f"Promo {id} not found")
            conn.commit()

        return PromoDisableResponse(
            message=f"Promo {id} disabled",
            promo_id=id,
            is_active=False,
        )
    except HTTPException:
        raise
    except psycopg2.Error as e:
        logger.exception("Database error disabling promo")
        if conn:
            conn.rollback()
        raise HTTPException(status_code=500, detail=f"Database error: {e}")
    except Exception as e:
        logger.exception("Failed to disable promo")
        if conn:
            conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if conn:
            conn.close()
