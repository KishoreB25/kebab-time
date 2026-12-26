"""Idempotent dataset seeder reading directly from twiggy_genie_v1/."""

import asyncio
import json
import sys
from decimal import Decimal
from pathlib import Path

from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import make_engine
from app.models import Dish, Restaurant

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


def find_dataset_dir() -> Path:
    candidates = [
        Path(__file__).resolve().parents[2] / "twiggy_genie_v1",  # local repo root
        Path(__file__).resolve().parents[1] / "twiggy_genie_v1",  # Docker /app/twiggy_genie_v1
    ]
    for path in candidates:
        if (path / "restaurants.json").is_file() and (path / "dishes.json").is_file():
            return path
    raise FileNotFoundError(f"Could not find twiggy_genie_v1 dataset in: {candidates}")


async def seed_database(session: AsyncSession, dataset_dir: Path | None = None) -> tuple[int, int]:
    """Upsert all restaurants and dishes by dataset id. Safe to rerun."""
    data_dir = dataset_dir or find_dataset_dir()
    restaurants = json.loads((data_dir / "restaurants.json").read_text(encoding="utf-8"))
    dishes = json.loads((data_dir / "dishes.json").read_text(encoding="utf-8"))

    rest_rows = [
        {
            "id": r["id"],
            "name": r["name"],
            "city": r["city"],
            "cuisine": r["cuisine"],
            "description": r.get("description"),
            "lat": float(r["lat"]),
            "lng": float(r["lng"]),
            "rating": Decimal(str(r["rating"])),
            "open_hours": r["open_hours"],
            "is_open": bool(r["is_open"]),
            "price_band": int(r["price_band"]),
        }
        for r in restaurants
    ]

    r_stmt = pg_insert(Restaurant).values(rest_rows)
    r_stmt = r_stmt.on_conflict_do_update(
        index_elements=[Restaurant.id],
        set_={
            col: getattr(r_stmt.excluded, col)
            for col in (
                "name",
                "city",
                "cuisine",
                "description",
                "lat",
                "lng",
                "rating",
                "open_hours",
                "is_open",
                "price_band",
            )
        },
    )
    await session.execute(r_stmt)

    batch_size = 500
    for i in range(0, len(dishes), batch_size):
        chunk = [
            {
                "id": d["id"],
                "restaurant_id": d["restaurant_id"],
                "name": d["name"],
                "veg_type": d["veg_type"],
                "jain_friendly": bool(d["jain_friendly"]),
                "spice_level": int(d["spice_level"]),
                "allergens": list(d.get("allergens") or []),
                "price": int(d["price"]),
                "prep_minutes": int(d["prep_minutes"]),
                "rating": Decimal(str(d["rating"])),
            }
            for d in dishes[i : i + batch_size]
        ]
        d_stmt = pg_insert(Dish).values(chunk)
        d_stmt = d_stmt.on_conflict_do_update(
            index_elements=[Dish.id],
            set_={
                col: getattr(d_stmt.excluded, col)
                for col in (
                    "restaurant_id",
                    "name",
                    "veg_type",
                    "jain_friendly",
                    "spice_level",
                    "allergens",
                    "price",
                    "prep_minutes",
                    "rating",
                )
            },
        )
        await session.execute(d_stmt)

    await session.commit()
    return (len(rest_rows), len(dishes))


async def main() -> None:
    engine = make_engine()
    try:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            r_count, d_count = await seed_database(session)
            print(f"Seeded {r_count} restaurants and {d_count} dishes from twiggy_genie_v1/.")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
