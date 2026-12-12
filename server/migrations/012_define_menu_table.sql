CREATE TABLE allergenes (
    id INTEGER  PRIMARY KEY AUTOINCREMENT,
    name VARCHAR(100) NOT NULL UNIQUE
);

CREATE TABLE images (
    id INTEGER  PRIMARY KEY AUTOINCREMENT,
    image_path TEXT NOT NULL,
    content_type TEXT NOT NULL,
    file_size INTEGER  NOT NULL
);

CREATE TABLE dishes (
    id INTEGER  PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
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
    image_id INTEGER  UNIQUE,
    price TEXT NOT NULL,
    currency TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL,

    FOREIGN KEY (image_id) REFERENCES images(id)
);

CREATE TABLE dish_allergen (
    dish_id INTEGER  NOT NULL,
    allergen_id INTEGER  NOT NULL,

    PRIMARY KEY (dish_id, allergen_id),

    FOREIGN KEY (dish_id) REFERENCES dishes(id),
    FOREIGN KEY (allergen_id) REFERENCES allergenes(id)
);

CREATE TABLE menus (
    id INTEGER  PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    is_fixed BOOLEAN NOT NULL DEFAULT FALSE,
    notes TEXT,
    price TEXT,
    currency TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP
);

CREATE TABLE menu_dish (
    menu_id INTEGER  NOT NULL,
    dish_id INTEGER  NOT NULL,

    PRIMARY KEY (menu_id, dish_id),
    FOREIGN KEY (menu_id)REFERENCES menus(id),
    FOREIGN KEY (dish_id) REFERENCES dishes(id)
);

ALTER TABLE time_slots
ADD COLUMN menu_carte INTEGER 
REFERENCES menus(id);

ALTER TABLE time_slots
ADD COLUMN menu_set INTEGER 
REFERENCES menus(id);