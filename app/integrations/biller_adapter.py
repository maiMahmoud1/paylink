from abc import ABC, abstractmethod
class BillerAdapter(ABC):
    @abstractmethod
    def inquire_bill(self, fields):
        pass

    @abstractmethod
    def send_payment(self, payment):
        pass

    @abstractmethod
    def query_status(self, reference):
        pass