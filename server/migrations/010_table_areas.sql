-- MH-97: the sample tables get plain area names, because the staff page now shows the tables grouped by area;
-- the old names had details in brackets ("Terrace (Panoramic)") and the same room under two names.
-- Only the exact names of the sample data change: a table a hut added itself keeps the area it was given
UPDATE tables SET location = 'Main hall' WHERE location IN ('Indoor Main Hall', 'Indoor East', 'Indoor West');
UPDATE tables SET location = 'Stube' WHERE location IN ('Stube (Fireplace)', 'Stube Cozy Corner');
UPDATE tables SET location = 'Terrace' WHERE location IN ('Terrace (Panoramic)', 'Terrace (Small Table)');
UPDATE tables SET location = 'Dining room' WHERE location = 'Main Dining Hall';
