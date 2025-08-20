import json
from sqlalchemy import select
from models import Character
from db import AsyncSessionLocal
from cache import set_cached
from config import settings

async def upsert_characters(char_list):
    async with AsyncSessionLocal() as session:
        for c in char_list:
            rm_id = c["id"]
            stmt = select(Character).where(Character.rm_id == rm_id)
            res = await session.execute(stmt)
            existing = res.scalar_one_or_none()
            if existing:
                existing.name = c["name"]
                existing.status = c["status"]
                existing.species = c["species"]
                existing.origin = c["origin"]["name"]
                existing.location = c["location"]["name"]
                existing.image = c.get("image")
                existing.url = c.get("url")
                existing.raw = json.dumps(c)
            else:
                new = Character(
                    rm_id=rm_id,
                    name=c["name"],
                    status=c["status"],
                    species=c["species"],
                    origin=c["origin"]["name"],
                    location=c["location"]["name"],
                    image=c.get("image"),
                    url=c.get("url"),
                    raw=json.dumps(c)
                )
                session.add(new)
        await session.commit()

    await set_cached("human_alive_earth_chars", json.dumps(char_list), ttl=settings.CACHE_TTL_SECONDS)
