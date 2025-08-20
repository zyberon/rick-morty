from sqlalchemy import Column, Integer, String, Text, DateTime, ARRAY #triducir entre python y sql
from sqlalchemy.sql import func
from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()

class Character(Base):
    __tablename__ = "characters"
    id = Column(Integer, primary_key=True, index=True)
    rm_id = Column(Integer, unique=True, index=True)
    name = Column(String(256))
    status = Column(String(64))
    species = Column(String(128))
    origin = Column(String(256))
    type = Column(String(64))
    gender = Column(String(64))
    location = Column(String(256))
    image = Column(String(512))
    url = Column(String(512))
    created = Column(DateTime)
    episode = Column(ARRAY(String))
    raw = Column(Text)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
