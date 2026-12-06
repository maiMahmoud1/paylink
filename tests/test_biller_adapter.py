import pytest
from app.integrations.biller_adapter import BillerAdapter
def test_biller_adapter_cannot_be_instantiated():
    with pytest.raises(TypeError):
        BillerAdapter()


from app.integrations.biller_adapter import BillerAdapter
class IncompleteAdapter(BillerAdapter):
    def inquire_bill(self, fields):
        pass
    def send_payment(self, payment):
        pass
def test_adapter_must_implement_all_abstract_methods():
    with pytest.raises(TypeError):
        IncompleteAdapter()

from app.integrations.electroco_adapter import ElectroCoAdapter
def test_electroco_adapter_inherits_from_biller_adapter():
    assert issubclass(ElectroCoAdapter, BillerAdapter)
import httpx
def test_electroco_adapter_implements_all_required_methods():   
     with httpx.Client(base_url="http://electroco.test") as client:
        adapter = ElectroCoAdapter(client=client)
        assert callable(adapter.inquire_bill)
        assert callable(adapter.send_payment)
        assert callable(adapter.query_status)            