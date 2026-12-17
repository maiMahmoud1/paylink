from abc import ABC, abstractmethod


class BillerAdapter(ABC):
    @abstractmethod
    def inquire_bill(self, fields):
        pass

    @abstractmethod
    def send_payment(
        self,
        *,
        biller_code: str,
        amount,
        payment_ref: str,
        bill_reference: str | None = None,
        mobile_number: str | None = None,
    ):
        pass

    @abstractmethod
    def query_status(
        self,
        *,
        biller_code: str,
        payment_ref: str,
    ):
        pass
