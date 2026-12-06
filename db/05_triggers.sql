-- =====================================================================
-- CSE 412 Phase 3 | Group 25 | Ohla Local Vendor Marketplace
-- 05_triggers.sql : the rules we left for "a later phase" in 01_schema.sql.
-- Run AFTER the data is loaded (03_data_part2.sql). Safe to run again.
--
--   1. An online order must belong to a customer (walk-ups are in person).
--   2. An order item can't ask for more than the listing has in stock,
--      and placing it takes that amount out of stock.
--      Cancelling an order puts the stock back.
--   3. Payments on a checkout can't add up to more than the checkout total.
-- =====================================================================


-- ---------------------------------------------------------------------
-- 1. Online orders need a customer
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION check_online_order_customer() RETURNS trigger AS $$
BEGIN
    IF NEW.channel = 'online' AND
       (SELECT customer_id FROM checkout WHERE checkout_id = NEW.checkout_id) IS NULL THEN
        RAISE EXCEPTION 'An online order needs a customer account. Walk-up sales must be recorded as in person.';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_online_order_customer ON vendor_order;
CREATE TRIGGER trg_online_order_customer
    BEFORE INSERT OR UPDATE OF channel, checkout_id ON vendor_order
    FOR EACH ROW EXECUTE FUNCTION check_online_order_customer();


-- ---------------------------------------------------------------------
-- 2a. Stock check + decrement when an order item is added
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION take_listing_stock() RETURNS trigger AS $$
DECLARE
    in_stock NUMERIC(10,2);
    item     TEXT;
BEGIN
    -- lock the listing row so two orders can't both take the last item
    SELECT l.quantity, p.name || ' (' || l.variant_name || ')'
      INTO in_stock, item
      FROM listing l JOIN product p ON p.product_id = l.product_id
     WHERE l.product_id = NEW.product_id AND l.variant_name = NEW.variant_name
       AND l.vendor_id = NEW.vendor_id AND l.location_name = NEW.location_name
       FOR UPDATE OF l;

    IF in_stock IS NULL THEN
        RETURN NEW;   -- no such listing: the foreign key will reject the row
    END IF;

    IF NEW.quantity > in_stock THEN
        RAISE EXCEPTION 'Not enough stock for % at %: only % left, but % were ordered.',
            item, NEW.location_name, trim_scale(in_stock), trim_scale(NEW.quantity);
    END IF;

    UPDATE listing SET quantity = quantity - NEW.quantity
     WHERE product_id = NEW.product_id AND variant_name = NEW.variant_name
       AND vendor_id = NEW.vendor_id AND location_name = NEW.location_name;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_take_listing_stock ON order_item;
CREATE TRIGGER trg_take_listing_stock
    BEFORE INSERT ON order_item
    FOR EACH ROW EXECUTE FUNCTION take_listing_stock();


-- ---------------------------------------------------------------------
-- 2b. Cancelling an order puts its items back in stock
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION restock_cancelled_order() RETURNS trigger AS $$
BEGIN
    UPDATE listing l
       SET quantity = l.quantity + oi.quantity
      FROM order_item oi
     WHERE oi.order_id = NEW.order_id
       AND l.product_id = oi.product_id AND l.variant_name = oi.variant_name
       AND l.vendor_id = oi.vendor_id AND l.location_name = oi.location_name;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_restock_cancelled_order ON vendor_order;
CREATE TRIGGER trg_restock_cancelled_order
    AFTER UPDATE OF status ON vendor_order
    FOR EACH ROW
    WHEN (OLD.status <> 'cancelled' AND NEW.status = 'cancelled')
    EXECUTE FUNCTION restock_cancelled_order();


-- ---------------------------------------------------------------------
-- 3. Payments can't add up to more than the checkout total
--    (total = sum of quantity x unit_price_paid over the checkout's
--     orders that aren't cancelled; refunded payments don't count)
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION check_payment_total() RETURNS trigger AS $$
DECLARE
    total NUMERIC(10,2);
    paid  NUMERIC(10,2);
BEGIN
    IF NEW.status = 'refunded' THEN
        RETURN NEW;
    END IF;

    SELECT COALESCE(SUM(oi.quantity * oi.unit_price_paid), 0) INTO total
      FROM vendor_order vo JOIN order_item oi ON oi.order_id = vo.order_id
     WHERE vo.checkout_id = NEW.checkout_id AND vo.status <> 'cancelled';

    SELECT COALESCE(SUM(amount), 0) INTO paid
      FROM payment
     WHERE checkout_id = NEW.checkout_id AND status <> 'refunded'
       AND payment_id IS DISTINCT FROM NEW.payment_id;

    IF paid + NEW.amount > total THEN
        RAISE EXCEPTION 'Payments would add up to $% but checkout % only comes to $%.',
            paid + NEW.amount, NEW.checkout_id, total;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_payment_total ON payment;
CREATE TRIGGER trg_payment_total
    BEFORE INSERT OR UPDATE OF amount, status ON payment
    FOR EACH ROW EXECUTE FUNCTION check_payment_total();
