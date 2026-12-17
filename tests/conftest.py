import os
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.database import Base
from app.config import DATABASE_URL

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL", DATABASE_URL)


@pytest.fixture
def db():
    engine = create_engine(TEST_DATABASE_URL, pool_pre_ping=True)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)
