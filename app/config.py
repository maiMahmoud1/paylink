import os

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "mysql+pymysql://root:root@localhost:3306/paylink"
)
BASIC_DAILY_LIMIT = "5000.00"
VERIFIED_DAILY_LIMIT = "30000.00"
MIN_PAYMENT_AMOUNT = "5.00"
MAX_PAYMENT_AMOUNT = "10000.00"
