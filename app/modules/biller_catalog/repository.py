from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.biller_catalog.models import Biller, BillerService


class BillerRepository:
    def get_billers(self, db: Session) -> list[Biller]:
        return list(db.scalars(select(Biller)).all())

    def get_biller(self, db: Session, biller_id: int) -> Biller | None:
        return db.get(Biller, biller_id)

    def get_biller_by_code(self, db: Session, code: str) -> Biller | None:
        return db.scalar(select(Biller).where(Biller.code == code))

    def create_biller(self, db: Session, data: dict) -> Biller:
        biller = Biller(**data, is_active=True)
        db.add(biller)
        db.commit()
        db.refresh(biller)
        return biller

    def update_biller_status(
        self, db: Session, biller_id: int, is_active: bool
    ) -> Biller | None:
        biller = self.get_biller(db, biller_id)
        if not biller:
            return None
        biller.is_active = is_active
        db.commit()
        db.refresh(biller)
        return biller

    def get_services(self, db: Session, biller_id: int) -> list[BillerService]:
        return list(
            db.scalars(
                select(BillerService).where(BillerService.biller_id == biller_id)
            ).all()
        )

    def get_service(self, db: Session, service_id: int) -> BillerService | None:
        return db.get(BillerService, service_id)

    def create_service(
        self, db: Session, biller_id: int, data: dict
    ) -> BillerService:
        service = BillerService(biller_id=biller_id, **data, is_active=True)
        db.add(service)
        db.commit()
        db.refresh(service)
        return service

    def update_service_status(
        self, db: Session, service_id: int, is_active: bool
    ) -> BillerService | None:
        service = self.get_service(db, service_id)
        if not service:
            return None
        service.is_active = is_active
        db.commit()
        db.refresh(service)
        return service


biller_repository = BillerRepository()
