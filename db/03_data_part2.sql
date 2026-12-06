-- =====================================================================
-- CSE 412 Phase 2 | Group 25 | Ohla Local Vendor Marketplace
-- 03_data_part2.sql : checkouts, vendor orders, order items, payments
-- Run AFTER listing.csv has been imported (order items point at listings).
-- =====================================================================

-- ---------------------------------------------------------------------
-- CHECKOUTS (16). customer_id NULL = walk-up buyer with no account.
-- ---------------------------------------------------------------------
INSERT INTO checkout (checkout_id, customer_id, created_at) VALUES
    (1,  9,    '2026-10-02 12:10'),   -- Emily, online, taco truck downtown
    (2,  10,   '2026-10-03 18:30'),   -- Jordan, online, Koreatown BBQ
    (3,  NULL, '2026-10-04 09:15'),   -- walk-up at the farmers market, paid cash
    (4,  11,   '2026-10-04 10:00'),   -- Sofia, ONE checkout from TWO vendors
    (5,  12,   '2026-10-07 08:05'),   -- Kevin, chai cart
    (6,  NULL, '2026-10-10 11:40'),   -- walk-up at Venice
    (7,  13,   '2026-10-11 10:30'),   -- Hannah, registered customer buying in person, two vendors, split payment
    (8,  7,    '2026-10-14 19:00'),   -- Priya: a vendor owner shopping as a customer
    (9,  9,    '2026-10-18 09:30'),   -- Emily again
    (10, 4,    '2026-10-21 08:15'),   -- Luis: taco truck staff shopping as a customer
    (11, NULL, '2026-10-24 11:00'),   -- walk-up at Echo Park
    (12, 10,   '2026-10-28 12:30'),   -- Jordan again
    (13, 11,   '2026-11-01 09:00'),   -- Sofia again, two vendors
    (14, 12,   '2026-11-05 13:00'),   -- Kevin again
    (15, 13,   '2026-11-07 17:45'),   -- Hannah, order being prepared right now
    (16, 9,    '2026-11-07 18:00');   -- Emily pre-orders for next week's night market


-- ---------------------------------------------------------------------
-- VENDOR ORDERS (19): one per vendor per checkout.
-- Checkouts 4, 7 and 13 split into two vendor orders each.
-- ---------------------------------------------------------------------
INSERT INTO vendor_order (order_id, checkout_id, vendor_id, location_name, status, channel, pickup_time) VALUES
    (1,  1,  1, 'Downtown Weekdays',         'picked_up', 'online',    '2026-10-02 12:30'),
    (2,  2,  2, 'Koreatown Lot',             'picked_up', 'online',    '2026-10-03 18:50'),
    (3,  3,  5, 'Silver Lake Market Stand',  'picked_up', 'in_person', NULL),
    (4,  4,  3, 'Silver Lake Market Stall',  'picked_up', 'online',    '2026-10-04 10:30'),
    (5,  4,  4, 'Silver Lake Market Corner', 'picked_up', 'online',    '2026-10-04 10:30'),
    (6,  5,  6, 'University Park Corner',    'picked_up', 'online',    '2026-10-07 08:20'),
    (7,  6,  1, 'Venice Saturdays',          'picked_up', 'in_person', NULL),
    (8,  7,  3, 'Melrose Flea Booth 12',     'picked_up', 'in_person', NULL),
    (9,  7,  6, 'Melrose Flea Cart',         'picked_up', 'in_person', NULL),
    (10, 8,  2, 'Koreatown Lot',             'picked_up', 'online',    '2026-10-14 19:20'),
    (11, 9,  4, 'Silver Lake Market Corner', 'picked_up', 'online',    '2026-10-18 10:00'),
    (12, 10, 6, 'University Park Corner',    'picked_up', 'online',    '2026-10-21 08:30'),
    (13, 11, 4, 'Echo Park Lake Path',       'picked_up', 'in_person', NULL),
    (14, 12, 1, 'Downtown Weekdays',         'picked_up', 'online',    '2026-10-28 12:45'),
    (15, 13, 5, 'Silver Lake Market Stand',  'picked_up', 'online',    '2026-11-01 09:30'),
    (16, 13, 3, 'Silver Lake Market Stall',  'picked_up', 'online',    '2026-11-01 09:30'),
    (17, 14, 1, 'Downtown Weekdays',         'picked_up', 'online',    '2026-11-05 13:15'),
    (18, 15, 2, 'Koreatown Lot',             'preparing', 'online',    '2026-11-07 18:15'),
    (19, 16, 1, 'DTLA Night Market Booth',   'placed',    'online',    '2026-11-13 18:30');


-- ---------------------------------------------------------------------
-- ORDER ITEMS (26). unit_price_paid is the price at the time of sale.
-- Order 1's Large Horchata cost 4.00 back then; the listing is 4.50 now.
-- That is exactly why we store the price on the order item.
-- ---------------------------------------------------------------------
INSERT INTO order_item (order_id, product_id, variant_name, vendor_id, location_name, quantity, unit_price_paid) VALUES
    (1,  1,  'Carne Asada',  1, 'Downtown Weekdays',         3,    3.50),
    (1,  2,  'Large',        1, 'Downtown Weekdays',         1,    4.00),
    (2,  3,  'Regular',      2, 'Koreatown Lot',             1,   12.00),
    (2,  4,  'Standard',     2, 'Koreatown Lot',             1,    8.00),
    (3,  8,  'By the Pound', 5, 'Silver Lake Market Stand',  2.5,  4.50),
    (3,  9,  'Basket',       5, 'Silver Lake Market Stand',  1,    6.00),
    (4,  5,  '8oz Lavender', 3, 'Silver Lake Market Stall',  1,   24.00),
    (5,  7,  'Small Mixed',  4, 'Silver Lake Market Corner', 1,   15.00),
    (6,  10, 'Small',        6, 'University Park Corner',    2,    4.00),
    (6,  11, 'Two Pack',     6, 'University Park Corner',    1,    6.00),
    (7,  1,  'Al Pastor',    1, 'Venice Saturdays',          4,    3.50),
    (8,  6,  'Medium Blue',  3, 'Melrose Flea Booth 12',     1,   25.00),
    (9,  10, 'Large',        6, 'Melrose Flea Cart',         1,    6.00),
    (10, 3,  'Spicy Pork',   2, 'Koreatown Lot',             1,   12.50),
    (11, 7,  'Large Roses',  4, 'Silver Lake Market Corner', 1,   35.00),
    (12, 10, 'Large',        6, 'University Park Corner',    1,    5.50),
    (13, 7,  'Small Mixed',  4, 'Echo Park Lake Path',       2,   15.00),
    (14, 1,  'Veggie',       1, 'Downtown Weekdays',         2,    3.00),
    (14, 2,  'Small',        1, 'Downtown Weekdays',         1,    3.00),
    (15, 8,  'By the Pound', 5, 'Silver Lake Market Stand',  3,    4.50),
    (15, 9,  'Basket',       5, 'Silver Lake Market Stand',  2,    6.00),
    (16, 5,  '4oz Lavender', 3, 'Silver Lake Market Stall',  1,   14.00),
    (17, 1,  'Carne Asada',  1, 'Downtown Weekdays',         4,    3.50),
    (18, 3,  'Regular',      2, 'Koreatown Lot',             1,   12.00),
    (18, 4,  'Standard',     2, 'Koreatown Lot',             1,    8.00),
    (19, 1,  'Carne Asada',  1, 'DTLA Night Market Booth',   3,    4.00);


-- ---------------------------------------------------------------------
-- PAYMENTS (17). Checkout 7 is split: card for one vendor, cash for the other.
-- Checkout 16 is a pre-order whose payment is still pending.
-- ---------------------------------------------------------------------
INSERT INTO payment (payment_id, checkout_id, amount, method, status, paid_at) VALUES
    (1,  1,  14.50, 'card', 'completed', '2026-10-02 12:10'),
    (2,  2,  20.00, 'tap',  'completed', '2026-10-03 18:30'),
    (3,  3,  17.25, 'cash', 'completed', '2026-10-04 09:15'),
    (4,  4,  39.00, 'card', 'completed', '2026-10-04 10:00'),
    (5,  5,  14.00, 'p2p',  'completed', '2026-10-07 08:05'),
    (6,  6,  14.00, 'cash', 'completed', '2026-10-10 11:40'),
    (7,  7,  25.00, 'card', 'completed', '2026-10-11 10:30'),
    (8,  7,   6.00, 'cash', 'completed', '2026-10-11 10:32'),
    (9,  8,  12.50, 'card', 'completed', '2026-10-14 19:00'),
    (10, 9,  35.00, 'card', 'completed', '2026-10-18 09:30'),
    (11, 10,  5.50, 'tap',  'completed', '2026-10-21 08:15'),
    (12, 11, 30.00, 'cash', 'completed', '2026-10-24 11:00'),
    (13, 12,  9.00, 'card', 'completed', '2026-10-28 12:30'),
    (14, 13, 39.50, 'card', 'completed', '2026-11-01 09:00'),
    (15, 14, 14.00, 'card', 'completed', '2026-11-05 13:00'),
    (16, 15, 20.00, 'card', 'completed', '2026-11-07 17:45'),
    (17, 16, 12.00, 'card', 'pending',   NULL);


-- Move the ID counters past the IDs we typed in (see note in part 1).
SELECT setval(pg_get_serial_sequence('checkout',     'checkout_id'), (SELECT MAX(checkout_id) FROM checkout));
SELECT setval(pg_get_serial_sequence('vendor_order', 'order_id'),    (SELECT MAX(order_id)    FROM vendor_order));
SELECT setval(pg_get_serial_sequence('payment',      'payment_id'),  (SELECT MAX(payment_id)  FROM payment));
