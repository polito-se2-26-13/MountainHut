"""Integration tests of the search of Manage reservations (MH-13): POST /api/reservations/search."""
from test_booking import add_slot
from test_employee_booking import book_for
from test_slots import login_as


def test_the_staff_find_a_booking_by_a_part_of_the_name(client, db):
    staff = login_as(db, "Employee")
    slot = add_slot(db, [6, 6])
    for name in ["Marco Bianchi", "Anna Rossi"]:
        assert book_for(client, staff, slot, contact_name=name, contact_phone="+393401112233").status_code == 201

    def names(text):
        response = client.post("/api/reservations/search", json={"contactName": text}, headers=staff)
        assert response.status_code == 200
        return [booking["contactName"] for booking in response.json()]

    assert names("bianchi") == ["Marco Bianchi"]
    assert names("ANNA ROSSI") == ["Anna Rossi"]
    # what is typed is looked for as it is, not as a pattern
    assert names("%") == []
    assert names("_") == []
