-- =====================================================================
-- CSE 412 Phase 2 | Group 25 | Ohla Local Vendor Marketplace
-- 02_data_part1.sql : users, vendors, markets, products, locations, hours
-- Run AFTER 01_schema.sql. Then import listing.csv, then run 03.
-- All people, businesses and addresses are made up (synthetic data).
-- =====================================================================

-- ---------------------------------------------------------------------
-- USERS (15 accounts)
-- ---------------------------------------------------------------------
INSERT INTO users (user_id, name, email, phone) VALUES
    (1,  'Maria Lopez',     'maria.lopez@example.com',   '213-555-0101'),
    (2,  'Daniel Kim',      'daniel.kim@example.com',    '213-555-0102'),
    (3,  'Aisha Bello',     'aisha.bello@example.com',   '323-555-0103'),
    (4,  'Luis Hernandez',  'luis.h@example.com',        '213-555-0104'),
    (5,  'Grace Nguyen',    'grace.nguyen@example.com',  '323-555-0105'),
    (6,  'Tom Alvarez',     'tom.alvarez@example.com',   '818-555-0106'),
    (7,  'Priya Shah',      'priya.shah@example.com',    '213-555-0107'),
    (8,  'Marcus Reed',     'marcus.reed@example.com',   '310-555-0108'),
    (9,  'Emily Carter',    'emily.carter@example.com',  '310-555-0109'),
    (10, 'Jordan Brooks',   'jordan.brooks@example.com', '213-555-0110'),
    (11, 'Sofia Ramirez',   'sofia.ramirez@example.com', '323-555-0111'),
    (12, 'Kevin Patel',     'kevin.patel@example.com',   '213-555-0112'),
    (13, 'Hannah Lee',      'hannah.lee@example.com',    NULL),
    (14, 'Olivia Chen',     'olivia.chen@example.com',   '424-555-0114'),
    (15, 'Ben Torres',      'ben.torres@example.com',    '424-555-0115');

-- ISA subclasses. Users 4 and 7 are BOTH vendor users and customers
-- (overlapping ISA): they run or staff a business and also shop.
INSERT INTO vendor_user (user_id) VALUES (1), (2), (3), (4), (5), (6), (7), (8);
INSERT INTO customer    (user_id) VALUES (4), (7), (9), (10), (11), (12), (13);
INSERT INTO admin       (user_id) VALUES (14), (15);


-- ---------------------------------------------------------------------
-- VENDORS (6 businesses) and who works for them
-- ---------------------------------------------------------------------
INSERT INTO vendor (vendor_id, business_name, vendor_type) VALUES
    (1, 'Tacos El Sol',        'food_truck'),
    (2, 'Seoul Street BBQ',    'food_truck'),
    (3, 'Shea & Co Skincare',  'stall'),
    (4, 'Bloom Cart Flowers',  'cart'),
    (5, 'Alvarez Family Farm', 'stand'),
    (6, 'Chai Wala Cart',      'cart');

-- Marcus (8) is staff at TWO vendors, which is why works_for is M:N.
INSERT INTO works_for (user_id, vendor_id, role) VALUES
    (1, 1, 'owner'),
    (4, 1, 'staff'),
    (2, 2, 'owner'),
    (8, 2, 'staff'),
    (3, 3, 'owner'),
    (5, 4, 'owner'),
    (6, 5, 'owner'),
    (7, 6, 'owner'),
    (8, 6, 'staff');


-- ---------------------------------------------------------------------
-- MARKETS (2 recurring markets with no end date, 2 dated events)
-- ---------------------------------------------------------------------
INSERT INTO market (market_id, name, market_type, address, start_date, end_date, open_time, close_time) VALUES
    (1, 'Silver Lake Sunday Farmers Market', 'farmers_market', '3700 Sunset Blvd, Los Angeles, CA 90026', '2026-01-04', NULL,         '08:00', '13:00'),
    (2, 'Melrose Weekend Flea Market',       'flea_market',    '7850 Melrose Ave, Los Angeles, CA 90046', '2026-03-07', NULL,         '09:00', '17:00'),
    (3, 'Venice Summer Fest',                'event',          '1800 Ocean Front Walk, Venice, CA 90291', '2026-06-20', '2026-06-21', '10:00', '20:00'),
    (4, 'DTLA Night Market',                 'event',          '420 E 3rd St, Los Angeles, CA 90013',     '2026-11-13', '2026-11-15', '17:00', '23:00');


-- ---------------------------------------------------------------------
-- PRODUCTS (11) and their VARIANTS (21)
-- ---------------------------------------------------------------------
INSERT INTO product (product_id, vendor_id, name, description, category) VALUES
    (1,  1, 'Street Tacos',          'Corn tortilla tacos with onion and cilantro', 'food'),
    (2,  1, 'Horchata',              'Homemade rice and cinnamon drink',            'drink'),
    (3,  2, 'Bulgogi Bowl',          'Marinated beef or pork over rice',            'food'),
    (4,  2, 'Kimchi Fries',          'Fries topped with kimchi and gochujang mayo', 'food'),
    (5,  3, 'Whipped Shea Butter',   'Handmade whipped shea butter',                'skincare'),
    (6,  3, 'Tie-Dye T-Shirt',       'Hand-dyed cotton t-shirt',                    'apparel'),
    (7,  4, 'Bouquet',               'Fresh seasonal flower bouquet',               'flowers'),
    (8,  5, 'Heirloom Tomatoes',     'Mixed heirloom tomatoes, sold by weight',     'produce'),
    (9,  5, 'Strawberries',          'Fresh-picked strawberries',                   'produce'),
    (10, 6, 'Masala Chai',           'Spiced milk tea',                             'drink'),
    (11, 6, 'Samosa',                'Potato and pea samosas',                      'food');

-- Different units show the "pounds, baskets, packs" requirement.
INSERT INTO product_variant (product_id, variant_name, size, color, unit_of_measure, base_price) VALUES
    (1,  'Carne Asada',   NULL,    NULL,   'each',   3.50),
    (1,  'Al Pastor',     NULL,    NULL,   'each',   3.50),
    (1,  'Veggie',        NULL,    NULL,   'each',   3.00),
    (2,  'Small',         '16 oz', NULL,   'each',   3.00),
    (2,  'Large',         '24 oz', NULL,   'each',   4.50),
    (3,  'Regular',       NULL,    NULL,   'each',  12.00),
    (3,  'Spicy Pork',    NULL,    NULL,   'each',  12.50),
    (4,  'Standard',      NULL,    NULL,   'each',   8.00),
    (5,  '4oz Lavender',  '4 oz',  NULL,   'each',  14.00),
    (5,  '8oz Lavender',  '8 oz',  NULL,   'each',  24.00),
    (5,  '8oz Unscented', '8 oz',  NULL,   'each',  22.00),
    (6,  'Medium Blue',   'M',     'Blue', 'each',  25.00),
    (6,  'Large Pink',    'L',     'Pink', 'each',  25.00),
    (7,  'Small Mixed',   'Small', NULL,   'each',  15.00),
    (7,  'Large Roses',   'Large', 'Red',  'each',  35.00),
    (8,  'By the Pound',  NULL,    NULL,   'lb',     4.50),
    (9,  'Basket',        NULL,    NULL,   'basket', 6.00),
    (10, 'Small',         '12 oz', NULL,   'each',   4.00),
    (10, 'Large',         '16 oz', NULL,   'each',   5.50),
    (11, 'Two Pack',      NULL,    NULL,   'pack',   6.00);


-- ---------------------------------------------------------------------
-- SELLING LOCATIONS (12). market_id is NULL for spots not at a market.
-- ---------------------------------------------------------------------
INSERT INTO selling_location (vendor_id, location_name, address, market_id) VALUES
    (1, 'Downtown Weekdays',         '5th St & Broadway, Los Angeles, CA 90013',            NULL),
    (1, 'Venice Saturdays',          'Windward Ave & Pacific Ave, Venice, CA 90291',        NULL),
    (1, 'DTLA Night Market Booth',   '420 E 3rd St, Los Angeles, CA 90013',                 4),
    (2, 'Koreatown Lot',             'Wilshire Blvd & Western Ave, Los Angeles, CA 90010',  NULL),
    (2, 'DTLA Night Market Booth',   '420 E 3rd St, Los Angeles, CA 90013',                 4),
    (3, 'Melrose Flea Booth 12',     '7850 Melrose Ave, Los Angeles, CA 90046',             2),
    (3, 'Silver Lake Market Stall',  '3700 Sunset Blvd, Los Angeles, CA 90026',             1),
    (4, 'Silver Lake Market Corner', '3700 Sunset Blvd, Los Angeles, CA 90026',             1),
    (4, 'Echo Park Lake Path',       'Park Ave & Glendale Blvd, Los Angeles, CA 90026',     NULL),
    (5, 'Silver Lake Market Stand',  '3700 Sunset Blvd, Los Angeles, CA 90026',             1),
    (6, 'University Park Corner',    'Jefferson Blvd & Hoover St, Los Angeles, CA 90007',   NULL),
    (6, 'Melrose Flea Cart',         '7850 Melrose Ave, Los Angeles, CA 90046',             2);


-- ---------------------------------------------------------------------
-- WEEKLY OPERATING HOURS (0 = Sunday ... 6 = Saturday)
-- Locations inside a market have no rows here; they follow the market's hours.
-- ---------------------------------------------------------------------
INSERT INTO operating_hours (vendor_id, location_name, day_of_week, open_time, close_time) VALUES
    (1, 'Downtown Weekdays',      1, '11:00', '15:00'),
    (1, 'Downtown Weekdays',      2, '11:00', '15:00'),
    (1, 'Downtown Weekdays',      3, '11:00', '15:00'),
    (1, 'Downtown Weekdays',      4, '11:00', '15:00'),
    (1, 'Downtown Weekdays',      5, '11:00', '15:00'),
    (1, 'Venice Saturdays',       6, '10:00', '18:00'),
    (2, 'Koreatown Lot',          2, '17:00', '22:00'),
    (2, 'Koreatown Lot',          3, '17:00', '22:00'),
    (2, 'Koreatown Lot',          4, '17:00', '22:00'),
    (2, 'Koreatown Lot',          5, '17:00', '22:00'),
    (2, 'Koreatown Lot',          6, '17:00', '22:00'),
    (4, 'Echo Park Lake Path',    0, '09:00', '14:00'),
    (4, 'Echo Park Lake Path',    6, '09:00', '14:00'),
    (6, 'University Park Corner', 1, '07:30', '12:00'),
    (6, 'University Park Corner', 2, '07:30', '12:00'),
    (6, 'University Park Corner', 3, '07:30', '12:00'),
    (6, 'University Park Corner', 4, '07:30', '12:00');


-- We typed the IDs ourselves above, so move each ID counter past the
-- highest ID. Otherwise the next INSERT without an ID would try to reuse 1.
SELECT setval(pg_get_serial_sequence('users',   'user_id'),   (SELECT MAX(user_id)   FROM users));
SELECT setval(pg_get_serial_sequence('vendor',  'vendor_id'), (SELECT MAX(vendor_id) FROM vendor));
SELECT setval(pg_get_serial_sequence('market',  'market_id'), (SELECT MAX(market_id) FROM market));
SELECT setval(pg_get_serial_sequence('product', 'product_id'),(SELECT MAX(product_id) FROM product));
