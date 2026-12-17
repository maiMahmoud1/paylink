
import httpx

from app.integrations.electroco_adapter import ElectroCoAdapter


def main():

    with httpx.Client(
        base_url="http://127.0.0.1:8001",
        timeout=5.0
    ) as client:

        adapter = ElectroCoAdapter(client=client)

        # 1. Bill Inquiry
        print("\n1. Testing bill inquiry...")

        bill = adapter.inquire_bill({
            "meter_number": "123456789"
        })

        assert bill["bill_reference"] == "BILL-001"
        assert bill["amount_egp"] == "350.00"
        assert bill["status"] == "success"

        print("Bill inquiry passed!")

        # 2. Send Payment
        print("\n2. Testing payment...")

        payment = adapter.send_payment(
            biller_code="ELECTROCO",
            amount=bill["amount_egp"],
            payment_ref="PAY-101",
            bill_reference=bill["bill_reference"],
        )

        assert payment["payment_reference"] == "PAY-101"
        assert payment["bill_reference"] == "BILL-001"
        assert payment["status"] == "COMPLETED"
        assert payment["paid_amount_egp"] == "350.00"

        print("Payment passed!")

        # 3. Query Payment Status
        print("\n3. Testing payment status...")

        status = adapter.query_status(biller_code="ELECTROCO", payment_ref="PAY-101")

        assert status["payment_reference"] == "PAY-101"
        assert status["status"] == "COMPLETED"
        assert status["paid_amount_egp"] == "350.00"

        print("Status query passed!")

        print("\nAll ElectroCo V1 integration tests passed!")


if __name__ == "__main__":
    main()
