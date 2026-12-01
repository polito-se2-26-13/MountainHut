-- MH-97: the sample tables get plain area names, because the staff page now shows the tables grouped by area;
-- the old names had details in brackets ("Terrace (Panoramic)") and the same room under two names
UPDATE tables SET location = 'Main hall' WHERE table_number IN ('T1', 'T2', 'T3', 'T13', 'T14');
UPDATE tables SET location = 'Stube' WHERE table_number IN ('T4', 'T12');
UPDATE tables SET location = 'Terrace' WHERE table_number IN ('T5', 'T6', 'T7', 'T8', 'T9');
UPDATE tables SET location = 'Dining room' WHERE table_number IN ('T10', 'T11');
