ALTER TABLE dishes
ADD COLUMN updated_at_new TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP;

UPDATE dishes
SET updated_at_new = COALESCE(updated_at, created_at);

ALTER TABLE dishes
DROP COLUMN updated_at;

ALTER TABLE dishes
RENAME COLUMN updated_at_new TO updated_at;

ALTER TABLE menus
ADD COLUMN updated_at_new TIMESTAMP DEFAULT CURRENT_TIMESTAMP;

UPDATE menus
SET updated_at_new = COALESCE(updated_at, created_at);

ALTER TABLE menus
DROP COLUMN updated_at;

ALTER TABLE menus
RENAME COLUMN updated_at_new TO updated_at;