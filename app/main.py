from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Response, status
from sqlalchemy import create_engine, event, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import get_app_version, get_database_url
from app.models import Base, Item, Locker
from app.schemas import (
    ErrorResponse,
    ItemCreate,
    ItemRead,
    ItemUpdate,
    LockerCreate,
    LockerRead,
    LockerUpdate,
)


def create_app(database_url: str | None = None) -> FastAPI:
    """Create the API; tests can inject an isolated in-memory SQLite database."""
    database_url = database_url or get_database_url()
    engine_options = {"connect_args": {"check_same_thread": False}}
    if database_url in ("sqlite://", "sqlite:///:memory:"):
        engine_options["poolclass"] = StaticPool
    engine = create_engine(database_url, **engine_options)

    @event.listens_for(engine, "connect")
    def enable_sqlite_foreign_keys(connection, _record):
        # SQLite leaves foreign-key enforcement disabled unless each connection enables it.
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    session_factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def get_db():
        with session_factory() as session:
            yield session

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        Base.metadata.create_all(bind=engine)
        yield
        engine.dispose()

    app = FastAPI(
        title="Student Locker API",
        description="Manage school lockers and the items stored in them. Deployed automatically via CI/CD!",
        version="1.0.0",
        lifespan=lifespan,
    )

    @app.get(
        "/health",
        tags=["Operations"],
        summary="Health check",
        responses={503: {"description": "Database unreachable"}},
    )
    def health(response: Response):
        """Liveness/readiness probe used by the CI/CD pipeline after each deploy."""
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
        except Exception:
            response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
            return {"status": "unavailable", "version": get_app_version()}
        return {"status": "ok", "version": get_app_version()}

    @app.get("/api/v1/lockers", response_model=list[LockerRead], tags=["Lockers"])
    def list_lockers(db: Session = Depends(get_db)):
        return db.scalars(select(Locker).order_by(Locker.id)).all()

    @app.post(
        "/api/v1/lockers",
        response_model=LockerRead,
        status_code=status.HTTP_201_CREATED,
        responses={
            409: {
                "model": ErrorResponse,
                "description": "A locker with this number already exists",
            }
        },
        tags=["Lockers"],
    )
    def create_locker(payload: LockerCreate, db: Session = Depends(get_db)):
        locker = Locker(**payload.model_dump())
        db.add(locker)
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise HTTPException(status_code=409, detail="Locker number already exists") from exc
        db.refresh(locker)
        return locker

    @app.get(
        "/api/v1/lockers/{locker_id}",
        response_model=LockerRead,
        responses={404: {"model": ErrorResponse, "description": "Locker not found"}},
        tags=["Lockers"],
    )
    def get_locker(locker_id: int, db: Session = Depends(get_db)):
        locker = db.get(Locker, locker_id)
        if locker is None:
            raise HTTPException(status_code=404, detail="Locker not found")
        return locker

    @app.put(
        "/api/v1/lockers/{locker_id}",
        response_model=LockerRead,
        responses={
            404: {"model": ErrorResponse, "description": "Locker not found"},
            409: {
                "model": ErrorResponse,
                "description": "A locker with this number already exists",
            },
        },
        tags=["Lockers"],
    )
    def update_locker(locker_id: int, payload: LockerUpdate, db: Session = Depends(get_db)):
        locker = db.get(Locker, locker_id)
        if locker is None:
            raise HTTPException(status_code=404, detail="Locker not found")
        for field, value in payload.model_dump().items():
            setattr(locker, field, value)
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise HTTPException(status_code=409, detail="Locker number already exists") from exc
        db.refresh(locker)
        return locker

    @app.delete(
        "/api/v1/lockers/{locker_id}",
        status_code=status.HTTP_204_NO_CONTENT,
        responses={404: {"model": ErrorResponse, "description": "Locker not found"}},
        tags=["Lockers"],
    )
    def delete_locker(locker_id: int, db: Session = Depends(get_db)):
        locker = db.get(Locker, locker_id)
        if locker is None:
            raise HTTPException(status_code=404, detail="Locker not found")
        db.delete(locker)
        db.commit()

    @app.get("/api/v1/items", response_model=list[ItemRead], tags=["Items"])
    def list_items(db: Session = Depends(get_db)):
        return db.scalars(select(Item).order_by(Item.id)).all()

    @app.post(
        "/api/v1/items",
        response_model=ItemRead,
        status_code=status.HTTP_201_CREATED,
        responses={404: {"description": "Locker not found"}},
        tags=["Items"],
    )
    def create_item(payload: ItemCreate, db: Session = Depends(get_db)):
        if payload.locker_id is not None and db.get(Locker, payload.locker_id) is None:
            raise HTTPException(status_code=404, detail="Locker not found")
        item = Item(**payload.model_dump())
        db.add(item)
        db.commit()
        db.refresh(item)
        return item

    @app.get(
        "/api/v1/items/{item_id}",
        response_model=ItemRead,
        responses={404: {"model": ErrorResponse, "description": "Item not found"}},
        tags=["Items"],
    )
    def get_item(item_id: int, db: Session = Depends(get_db)):
        item = db.get(Item, item_id)
        if item is None:
            raise HTTPException(status_code=404, detail="Item not found")
        return item

    @app.put(
        "/api/v1/items/{item_id}",
        response_model=ItemRead,
        responses={
            404: {"model": ErrorResponse, "description": "Item or locker not found"},
        },
        tags=["Items"],
    )
    def update_item(item_id: int, payload: ItemUpdate, db: Session = Depends(get_db)):
        item = db.get(Item, item_id)
        if item is None:
            raise HTTPException(status_code=404, detail="Item not found")
        if payload.locker_id is not None and db.get(Locker, payload.locker_id) is None:
            raise HTTPException(status_code=404, detail="Locker not found")
        for field, value in payload.model_dump().items():
            setattr(item, field, value)
        db.commit()
        db.refresh(item)
        return item

    @app.delete(
        "/api/v1/items/{item_id}",
        status_code=status.HTTP_204_NO_CONTENT,
        responses={404: {"model": ErrorResponse, "description": "Item not found"}},
        tags=["Items"],
    )
    def delete_item(item_id: int, db: Session = Depends(get_db)):
        item = db.get(Item, item_id)
        if item is None:
            raise HTTPException(status_code=404, detail="Item not found")
        db.delete(item)
        db.commit()

    return app


app = create_app()
