-- PO #5: a temporary hiker booked by the staff gives only a name and maybe a phone, so the email of a booking
-- becomes optional. SQLite cannot change a column, so the table is created again as in 006, with its indexes
PRAGMA foreign_keys = OFF;

BEGIN TRANSACTION;

CREATE TABLE reservations_new (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    booking_reference VARCHAR(32) NOT NULL UNIQUE,
    user_id INTEGER,
    slot_id INTEGER NOT NULL,
    party_size INTEGER NOT NULL CHECK (party_size > 0),
    contact_name VARCHAR(200) NOT NULL,
    contact_email VARCHAR(255),
    contact_phone VARCHAR(50),
    status VARCHAR(20) NOT NULL DEFAULT 'CONFIRMED',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_res_user
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,

    CONSTRAINT fk_res_slot
        FOREIGN KEY (slot_id) REFERENCES time_slots(id) ON DELETE CASCADE,

    CONSTRAINT uq_user_slot_reservation UNIQUE (user_id, slot_id),

    CONSTRAINT chk_res_status
        CHECK (status IN ('CONFIRMED', 'CANCELLED', 'COMPLETED', 'NO_SHOW'))
);

INSERT INTO reservations_new (id, booking_reference, user_id, slot_id, party_size, contact_name, contact_email,
                              contact_phone, status, created_at, updated_at)
SELECT id, booking_reference, user_id, slot_id, party_size, contact_name, contact_email,
       contact_phone, status, created_at, updated_at
FROM reservations;

DROP TABLE reservations;

ALTER TABLE reservations_new RENAME TO reservations;

CREATE INDEX IF NOT EXISTS idx_reservations_booking_ref ON reservations(booking_reference);
CREATE INDEX IF NOT EXISTS idx_reservations_user_id ON reservations(user_id);
CREATE INDEX IF NOT EXISTS idx_reservations_slot_id ON reservations(slot_id);
CREATE INDEX IF NOT EXISTS idx_reservations_slot_status ON reservations(slot_id, status);

COMMIT;

PRAGMA foreign_keys = ON;
