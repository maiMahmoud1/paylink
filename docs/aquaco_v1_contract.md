
# AquaCo V1 - Proposed SOAP Contract

> This is a team-proposed mock contract for the PayLink project.
> It is not an official AquaCo API specification.

## 1. General Information

- Biller: AquaCo
- Service: Water Bill Payment
- Protocol: SOAP-style XML over HTTP
- Content-Type: text/xml
- Currency: EGP
- Expected response delay: 2–4 seconds

## 2. GetWaterBill

### Purpose
Retrieve the outstanding water bill for a customer.

### Request

```xml
<soap:Envelope>
    <soap:Body>
        <GetWaterBill>
            <AccountNumber>12345</AccountNumber>
        </GetWaterBill>
    </soap:Body>
</soap:Envelope>
```

### Successful Response

```xml
<soap:Envelope>
    <soap:Body>
        <GetWaterBillResponse>
            <Status>SUCCESS</Status>
            <WaterAccount>12345</WaterAccount>
            <BillReference>WATER-001</BillReference>
            <Amount>250.00</Amount>
            <Currency>EGP</Currency>
        </GetWaterBillResponse>
    </soap:Body>
</soap:Envelope>
```

## 3. PayWaterBill

### Purpose
Submit a payment for an outstanding water bill.

### Request

```xml
<soap:Envelope>
    <soap:Body>
        <PayWaterBill>
            <BillReference>WATER-001</BillReference>
            <PaymentReference>PAY-001</PaymentReference>
            <Amount>250.00</Amount>
        </PayWaterBill>
    </soap:Body>
</soap:Envelope>
```

### Successful Response

```xml
<soap:Envelope>
    <soap:Body>
        <PayWaterBillResponse>
            <Status>SUCCESS</Status>
            <PaymentReference>PAY-001</PaymentReference>
        </PayWaterBillResponse>
    </soap:Body>
</soap:Envelope>
```

### Business Rule

- Reject a payment if its amount is greater than the outstanding bill amount.
- Reject invalid or unknown bill references.
- Use Decimal for monetary calculations.

## 4. GetPaymentStatus

### Purpose
Retrieve the status of a previously submitted payment.

### Request

```xml
<soap:Envelope>
    <soap:Body>
        <GetPaymentStatus>
            <PaymentReference>PAY-001</PaymentReference>
        </GetPaymentStatus>
    </soap:Body>
</soap:Envelope>
```

## 5. Proposed Error Codes

| Code | Meaning |
|---|---|
| AC001 | Invalid water account |
| AC002 | Bill reference not found |
| AC003 | Payment amount exceeds bill amount |
| AC004 | Payment reference not found |
| AC005 | Bill already paid |
| AC006 | Invalid XML request |

## 6. PayLink Normalized Response

The AquaCo adapter will translate XML responses into a common Python dictionary:

```python
{
    "status": "success",
    "bill_reference": "WATER-001",
    "amount": "250.00",
    "currency": "EGP"
}
```

This keeps the rest of PayLink independent of AquaCo's SOAP format.
