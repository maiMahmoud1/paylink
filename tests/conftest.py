import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app

# Import models so all tables are registered before create_all.
from app.modules.biller_catalog import models as biller_catalog_models
from app.modules.fees import models as fees_models
from app.modules.fraud import models as fraud_models


@pytest.fixture(autouse=True)
def isolated_test_database(tmp_path):
    database_file = tmp_path / "test_paylink.db"
    test_engine = create_engine(
        f"sqlite:///{database_file.as_posix()}",
        connect_args={"check_same_thread": False},
    )

    TestingSessionLocal = sessionmaker(
        bind=test_engine,
        autoflush=False,
        autocommit=False,
    )

    Base.metadata.create_all(bind=test_engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    try:
        yield TestingSessionLocal
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=test_engine)
        test_engine.dispose()


@pytest.fixture
def db(isolated_test_database):
    session = isolated_test_database()
    try:
        yield session
    finally:
        session.close()
