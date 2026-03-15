from app.db import Base
from sqlalchemy import Column, String, TIMESTAMP, ForeignKey, Integer
from datetime import datetime

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique = True, nullable=False)
    password_hash = Column(String, nullable=False)
    created_at = Column(TIMESTAMP, default=datetime.utcnow, nullable = False)
   
class Link(Base):
    __tablename__ = "links"

    id = Column(Integer, primary_key=True, index=True)
    short_code = Column(String, unique = True, nullable=False)
    original_url = Column(String, nullable=False)
    created_at = Column(TIMESTAMP, default=datetime.utcnow, nullable = False)
    expires_at = Column(TIMESTAMP, nullable=True)
    clicks = Column(Integer, nullable = False, default = 0)
    last_accessed_at = Column(TIMESTAMP, nullable=True)
    owner_user_id = Column(Integer, ForeignKey('users.id'), nullable=True)