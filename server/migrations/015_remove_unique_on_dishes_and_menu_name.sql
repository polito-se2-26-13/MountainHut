PRAGMA foreign_keys = OFF;

BEGIN TRANSACTION;

-- RICOSTRUZIONE DISHES
CREATE TABLE dishes_new (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    description TEXT,
    ingredients TEXT NOT NULL,
    category TEXT NOT NULL CHECK (
        category IN (
            'FIRST_COURSE',
            'MAIN_COURSE',
            'SIDE_DISH',
            'APPETIZER',
            'NON_ALCOHOLIC_DRINK',
            'ALCOHOLIC_DRINK',
            'SNACK',
            'DESSERT',
            'COFFEE',
            'SINGLE_COURSE'
        )
    ),
    image_id INTEGER,
    price TEXT NOT NULL,
    currency TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    show BOOLEAN NOT NULL DEFAULT TRUE,
    FOREIGN KEY (image_id) REFERENCES images(id)
);

INSERT INTO dishes_new (
    id, name, description, ingredients, category,
    image_id, price, currency, created_at, updated_at, show
)
SELECT
    id, name, description, ingredients, category,
    image_id, price, currency, created_at,
    COALESCE(updated_at, created_at), TRUE
FROM dishes;

DROP TABLE dishes;

ALTER TABLE dishes_new RENAME TO dishes;


-- RICOSTRUZIONE MENUS
CREATE TABLE menus_new (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    is_fixed BOOLEAN NOT NULL DEFAULT FALSE,
    notes TEXT,
    price TEXT,
    currency TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    show BOOLEAN NOT NULL DEFAULT TRUE
);

INSERT INTO menus_new (
    id, name, is_fixed, notes, price, currency,
    created_at, updated_at, show
)
SELECT
    id, name, is_fixed, notes, price, currency,
    created_at, COALESCE(updated_at, created_at), TRUE
FROM menus;

DROP TABLE menus;

ALTER TABLE menus_new RENAME TO menus;

COMMIT;

PRAGMA foreign_keys = ON;