-- Migrations 006 and 007 create reservations and users again, and the indexes of the old tables
-- are dropped with them: they are the ones of 001 and 003
CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);
CREATE INDEX IF NOT EXISTS idx_users_role ON users(role);
CREATE INDEX IF NOT EXISTS idx_reservations_booking_ref ON reservations(booking_reference);
CREATE INDEX IF NOT EXISTS idx_reservations_user_id ON reservations(user_id);
CREATE INDEX IF NOT EXISTS idx_reservations_slot_id ON reservations(slot_id);
CREATE INDEX IF NOT EXISTS idx_reservations_slot_status ON reservations(slot_id, status);
