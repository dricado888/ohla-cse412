-- =====================================================================
-- 04_verify.sql : quick check that everything loaded.
-- Good screenshot for the report: row counts for all 16 tables.
-- =====================================================================
SELECT 'users'            AS table_name, COUNT(*) AS row_count FROM users
UNION ALL SELECT 'customer',         COUNT(*) FROM customer
UNION ALL SELECT 'vendor_user',      COUNT(*) FROM vendor_user
UNION ALL SELECT 'admin',            COUNT(*) FROM admin
UNION ALL SELECT 'vendor',           COUNT(*) FROM vendor
UNION ALL SELECT 'works_for',        COUNT(*) FROM works_for
UNION ALL SELECT 'market',           COUNT(*) FROM market
UNION ALL SELECT 'product',          COUNT(*) FROM product
UNION ALL SELECT 'product_variant',  COUNT(*) FROM product_variant
UNION ALL SELECT 'selling_location', COUNT(*) FROM selling_location
UNION ALL SELECT 'operating_hours',  COUNT(*) FROM operating_hours
UNION ALL SELECT 'listing',          COUNT(*) FROM listing
UNION ALL SELECT 'checkout',         COUNT(*) FROM checkout
UNION ALL SELECT 'vendor_order',     COUNT(*) FROM vendor_order
UNION ALL SELECT 'order_item',       COUNT(*) FROM order_item
UNION ALL SELECT 'payment',          COUNT(*) FROM payment;
