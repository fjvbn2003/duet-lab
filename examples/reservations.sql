-- Disposable teaching database, one writer and one physical standby.
-- No service grants, no external sends and no cleanup of existing data.
BEGIN;
CREATE SCHEMA duet_demo;

CREATE TABLE duet_demo.inventory (
    singleton boolean PRIMARY KEY CHECK (singleton),
    remaining integer NOT NULL CHECK (remaining >= 0)
);
INSERT INTO duet_demo.inventory VALUES (true, 10);

-- The complete business payload here is one order ID and one quantity.
-- Keep accepted requests immutable for the entire retry horizon.
CREATE TABLE duet_demo.reservations (
    request_id text COLLATE "C" PRIMARY KEY CHECK (request_id ~ '^[A-Za-z0-9_-]{1,64}$'),
    order_id text COLLATE "C" NOT NULL UNIQUE CHECK (order_id ~ '^[A-Za-z0-9_-]{1,64}$'),
    quantity integer NOT NULL CHECK (quantity BETWEEN 1 AND 10),
    ticket uuid UNIQUE NOT NULL DEFAULT gen_random_uuid()
);

-- A pending message points to its immutable payload. No sender runs here.
CREATE TABLE duet_demo.outbox (
    ticket uuid PRIMARY KEY REFERENCES duet_demo.reservations (ticket)
);

CREATE FUNCTION duet_demo.reserve(p_request text, p_order text, p_quantity integer)
RETURNS TABLE (result text, ticket uuid)
LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path = pg_catalog, pg_temp
AS $reserve$
DECLARE
    prior duet_demo.reservations%ROWTYPE;
BEGIN
    IF current_setting('transaction_isolation') <> 'read committed' THEN
        RAISE EXCEPTION 'This example requires READ COMMITTED' USING ERRCODE = '0A000';
    END IF;

    INSERT INTO duet_demo.reservations AS r (request_id, order_id, quantity)
    VALUES (p_request, p_order, p_quantity)
    ON CONFLICT DO NOTHING
    RETURNING r.* INTO prior;

    IF FOUND THEN
        UPDATE duet_demo.inventory SET remaining = remaining - p_quantity
        WHERE singleton AND remaining >= p_quantity;
        IF NOT FOUND THEN
            -- Abort the reservation as well. A rejected request has no ticket.
            RAISE EXCEPTION 'Insufficient inventory' USING ERRCODE = 'P0002';
        END IF;
        INSERT INTO duet_demo.outbox VALUES (prior.ticket);
        RETURN QUERY SELECT 'applied'::text, prior.ticket;
        RETURN;
    END IF;

    -- The inserter may have committed while our INSERT waited. Use another
    -- statement to get a new snapshot before deciding what the conflict means.
    SELECT r.* INTO prior FROM duet_demo.reservations AS r WHERE r.request_id = p_request;
    IF FOUND THEN
        IF prior.order_id = p_order AND prior.quantity = p_quantity THEN
            RETURN QUERY SELECT 'replayed'::text, prior.ticket;
        ELSE
            RETURN QUERY SELECT 'request_mismatch'::text, NULL::uuid;
        END IF;
    ELSIF EXISTS (SELECT FROM duet_demo.reservations AS r WHERE r.order_id = p_order) THEN
        RETURN QUERY SELECT 'order_taken'::text, NULL::uuid;
    ELSE
        RAISE EXCEPTION 'No matching reservation. Investigate the conflicting write.';
    END IF;
END
$reserve$;
REVOKE ALL ON FUNCTION duet_demo.reserve(text, text, integer) FROM PUBLIC;
COMMIT;
