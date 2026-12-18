from app.database import SessionLocal
from app.services import wallet as wallet_service


class WalletServiceAdapter:
    """Adapts the database-backed wallet functions to the payment client contract."""

    def __init__(self, session_factory=SessionLocal):
        self.session_factory = session_factory

    def hold_funds(self, user_id, amount, payment_ref):
        with self.session_factory() as db:
            return wallet_service.hold_funds(db, user_id, amount, payment_ref)

    def capture_hold(self, hold_id):
        with self.session_factory() as db:
            return wallet_service.capture_hold(db, int(hold_id))

    def release_hold(self, hold_id):
        with self.session_factory() as db:
            return wallet_service.release_hold(db, int(hold_id))
