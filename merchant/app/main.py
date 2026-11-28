import json
import re
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .db import get_conn, init_db

init_db()

app = FastAPI(title="Mock Merchant API", version="0.1.0")

STATIC_DIR = Path(__file__).resolve().parent / "static"
STATIC_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

SORTS = {
    "price_asc": "p.price ASC",
    "price_desc": "p.price DESC",
    "rating_desc": "avg_rating DESC, p.price ASC",
    "name": "p.name ASC",
}


def product_dict(row) -> dict:
    return {
        "id": row["id"],
        "sku": row["sku"],
        "name": row["name"],
        "category": row["category"],
        "price": row["price"],
        "currency": row["currency"],
        "stock": row["stock"],
        "in_stock": row["stock"] > 0,
        "description": row["description"],
        "attributes": json.loads(row["attributes"]),
        "image_url": row["image_url"],
        "avg_rating": row["avg_rating"],
        "review_count": row["review_count"],
    }


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/categories")
def categories():
    conn = get_conn()
    rows = conn.execute(
        "SELECT category, COUNT(*) AS product_count FROM products GROUP BY category ORDER BY category"
    ).fetchall()
    conn.close()
    return {"categories": [dict(r) for r in rows]}


@app.get("/products/search")
def search_products(
    q: str | None = Query(default=None),
    category: str | None = Query(default=None),
    min_price: float | None = Query(default=None, ge=0),
    max_price: float | None = Query(default=None, ge=0),
    min_rating: float | None = Query(default=None, ge=0, le=5),
    in_stock: bool = Query(default=False),
    sort: str = Query(default="rating_desc"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    where, params = [], []
    if q:
        for raw_token in q.split():
            token = re.sub(r"[^0-9a-zA-Z]", "", raw_token)
            if not token:
                continue
            where.append("(p.name LIKE ? OR p.description LIKE ? OR p.category LIKE ?)")
            like = f"%{token}%"
            params += [like, like, like]
    if category:
        where.append("p.category = ?")
        params.append(category)
    if min_price is not None:
        where.append("p.price >= ?")
        params.append(min_price)
    if max_price is not None:
        where.append("p.price <= ?")
        params.append(max_price)
    if in_stock:
        where.append("p.stock > 0")
    where_sql = ("WHERE " + " AND ".join(where)) if where else ""
    if min_rating is not None:
        where_sql += (" AND " if where_sql else "WHERE ") + "COALESCE(r.avg_rating, 0) >= ?"
        params.append(min_rating)
    sort_sql = SORTS.get(sort, SORTS["rating_desc"])
    base = (
        "FROM products p LEFT JOIN (SELECT product_id, AVG(rating) AS avg_rating, COUNT(*) AS review_count "
        "FROM reviews GROUP BY product_id) r ON r.product_id = p.id "
    )
    conn = get_conn()
    total = conn.execute(f"SELECT COUNT(*) AS c {base} {where_sql}", params).fetchone()["c"]
    rows = conn.execute(
        f"SELECT p.*, r.avg_rating, r.review_count {base} {where_sql} ORDER BY {sort_sql} LIMIT ? OFFSET ?",
        params + [limit, offset],
    ).fetchall()
    conn.close()
    return {
        "items": [product_dict(r) for r in rows],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@app.get("/products/{product_id}")
def product_details(product_id: int):
    conn = get_conn()
    row = conn.execute(
        "SELECT p.*, r.avg_rating, r.review_count FROM products p "
        "LEFT JOIN (SELECT product_id, AVG(rating) AS avg_rating, COUNT(*) AS review_count "
        "FROM reviews GROUP BY product_id) r ON r.product_id = p.id WHERE p.id = ?",
        (product_id,),
    ).fetchone()
    conn.close()
    if row is None:
        raise HTTPException(status_code=404, detail="product not found")
    return product_dict(row)


@app.get("/products/{product_id}/reviews")
def product_reviews(product_id: int, limit: int = Query(default=20, ge=1, le=100)):
    conn = get_conn()
    exists = conn.execute("SELECT 1 FROM products WHERE id = ?", (product_id,)).fetchone()
    if not exists:
        conn.close()
        raise HTTPException(status_code=404, detail="product not found")
    rows = conn.execute(
        "SELECT id, author, rating, title, body, created_at FROM reviews WHERE product_id = ? ORDER BY created_at DESC, id DESC LIMIT ?",
        (product_id, limit),
    ).fetchall()
    conn.close()
    return {"items": [dict(r) for r in rows]}


class CompareRequest(BaseModel):
    product_ids: list[int] = Field(min_length=1, max_length=10)


@app.post("/products/compare")
def compare_products(req: CompareRequest):
    conn = get_conn()
    items = []
    for pid in req.product_ids:
        row = conn.execute(
            "SELECT p.*, r.avg_rating, r.review_count FROM products p "
            "LEFT JOIN (SELECT product_id, AVG(rating) AS avg_rating, COUNT(*) AS review_count "
            "FROM reviews GROUP BY product_id) r ON r.product_id = p.id WHERE p.id = ?",
            (pid,),
        ).fetchone()
        if row is not None:
            items.append(product_dict(row))
    conn.close()
    if not items:
        raise HTTPException(status_code=404, detail="none of the product ids exist")
    cheapest = min(items, key=lambda p: p["price"])["id"]
    return {"items": items, "cheapest_id": cheapest, "count": len(items)}


@app.exception_handler(Exception)
async def unhandled(request, exc):
    return JSONResponse(status_code=500, content={"detail": "internal error"})
