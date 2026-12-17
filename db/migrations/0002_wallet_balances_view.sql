CREATE OR REPLACE VIEW wallet_balances AS
SELECT
    w.id AS wallet_id,
    w.user_id,
    w.currency,
    COALESCE(SUM(CASE WHEN l.bucket = 'AVAILABLE' THEN l.amount ELSE 0.00 END), 0.00) AS available_balance,
    COALESCE(SUM(CASE WHEN l.bucket = 'HELD'      THEN l.amount ELSE 0.00 END), 0.00) AS held_balance
FROM wallets w
LEFT JOIN ledger_entries l ON l.wallet_id = w.id
GROUP BY w.id, w.user_id, w.currency;
