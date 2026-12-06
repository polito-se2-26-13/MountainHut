"""Integration tests for database migrations and seed data."""

import pytest
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import create_async_engine
import pytest_asyncio
from pydantic import TypeAdapter
from server.database import set_sqlite_pragma
from server.models.DTO.user_dto import Phone
from server.scripts.db_setup import run_migrations, seed_db


@pytest.mark.asyncio
async def test_database_migrations_and_seed_data(tmp_path):
    """Test database creation, migrations, seed data and idempotency."""

    # Create an isolated temporary database
    db_path = tmp_path / "test_seed.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}")

    # Enable SQLite foreign key constraints
    event.listen(engine.sync_engine, "connect", set_sqlite_pragma)

    try:
        # 1. Run database migrations
        applied = await run_migrations(engine)

        assert "001_initial_schema.sql" in applied
        assert "002_seed_data.sql" in applied
        assert "003_sprint2_availability_migration.sql" in applied

        # 2. Check that all expected tables exist
        async with engine.connect() as conn:
            result = await conn.execute(
                text("""
                    SELECT name
                    FROM sqlite_master
                    WHERE type = 'table'
                """)
            )
            table_names = {row[0] for row in result.fetchall()}

            expected_tables = {
                "schema_migrations",
                "hut_info",
                "users",
                "tables",
                "time_slots",
                "slot_tables",
                "reservations",
                "reservation_table_assignments",
            }

            assert expected_tables.issubset(table_names)

            # 3. Check the number of seeded records of sprints 1 and 2 (ids below 1000; 011_demo_data adds more from 1000 up)
            expected_counts = {
                "hut_info": 1,
                "users": 5,
                "tables": 14,
                "time_slots": 8,
                "slot_tables": 25,
                "reservations": 8,
                "reservation_table_assignments": 9,
            }

            for table, expected in expected_counts.items():
                result = await conn.execute(
                    text(f"SELECT COUNT(*) FROM {table} WHERE id < 1000")
                )
                assert result.scalar_one() == expected

            # 4. Check user roles
            result = await conn.execute(
                text("""
                    SELECT role, COUNT(*)
                    FROM users
                    WHERE id < 1000
                    GROUP BY role
                """)
            )
            roles = dict(result.fetchall())

            assert roles == {
                "Warden": 1,
                "Employee": 1,
                "Hiker": 3,
            }

            # 5. Check reservation seat assignments
            result = await conn.execute(
                text("""
                    SELECT reservation_id, SUM(assigned_seats)
                    FROM reservation_table_assignments
                    WHERE reservation_id < 1000
                    GROUP BY reservation_id
                """)
            )
            assignments = dict(result.fetchall())

            assert assignments == {
                1: 4,
                2: 2,
                3: 10,
                4: 4,
                5: 1,
                6: 1,
                7: 4,
                8: 4,
            }

            # 6. Check migration tracking
            result = await conn.execute(
                text("SELECT version FROM schema_migrations")
            )
            versions = {row[0] for row in result.fetchall()}

            assert "001_initial_schema.sql" in versions
            assert "002_seed_data.sql" in versions
            assert "003_sprint2_availability_migration.sql" in versions

            # 7. Check foreign key integrity
            result = await conn.execute(
                text("PRAGMA foreign_key_check")
            )
            assert result.fetchall() == []

        # 8. Check that migrations are not applied twice
        applied_again = await run_migrations(engine)
        assert applied_again == []

        # 9. Check that seeding does not create duplicate records
        await seed_db(engine)

        async with engine.connect() as conn:
            for table, expected in expected_counts.items():
                result = await conn.execute(
                    text(f"SELECT COUNT(*) FROM {table} WHERE id < 1000")
                )
                assert result.scalar_one() == expected

    finally:
        await engine.dispose()
@pytest_asyncio.fixture
async def seeded_engine(tmp_path):
    """Create a temporary database with migrations and seed data."""

    db_path = tmp_path / "test_relationships.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}")

    event.listen(engine.sync_engine, "connect", set_sqlite_pragma)

    await run_migrations(engine)

    try:
        yield engine
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_seed_time_slot_table_relationships(seeded_engine):
    """Check tables and seat capacities assigned to each time slot."""

    async with seeded_engine.connect() as conn:
        result = await conn.execute(
            text("""
                SELECT
                    st.slot_id,
                    t.table_number,
                    st.available_seats
                FROM slot_tables st
                JOIN tables t ON st.table_id = t.id
                WHERE st.slot_id < 1000
                ORDER BY st.slot_id, t.id
            """)
        )

        rows = result.fetchall()

    actual = {}
    for slot_id, table_number, seats in rows:
        actual.setdefault(slot_id, {})[table_number] = seats

    expected = {
        1: {"T1": 6, "T2": 4, "T3": 8, "T4": 4, "T5": 6, "T6": 6},
        2: {"T1": 6, "T2": 4, "T3": 8, "T4": 4, "T5": 6, "T6": 6},
        3: {"T1": 6, "T2": 4, "T3": 8, "T4": 4},
        # the second dinner of day 7 had no tables until 011_demo_data gave it the indoor ones
        4: {"T1": 6, "T2": 4, "T3": 8, "T4": 4},
        5: {"T7": 2, "T8": 2, "T9": 2},
        6: {"T10": 6, "T11": 4, "T12": 2},
        7: {"T13": 4, "T14": 4},
        8: {"T13": 4},
    }

    assert actual == expected


@pytest.mark.asyncio
async def test_seed_reservation_relationships(seeded_engine):
    """Check reservation users, time slots, party sizes and statuses."""

    async with seeded_engine.connect() as conn:
        result = await conn.execute(
            text("""
                SELECT
                    r.id,
                    u.first_name,
                    u.last_name,
                    r.user_id,
                    r.slot_id,
                    r.party_size,
                    r.status
                FROM reservations r
                JOIN users u ON r.user_id = u.id
                WHERE r.id < 1000
                ORDER BY r.id
            """)
        )

        reservations = result.fetchall()

    actual = [
        (
            row[0], row[1], row[2],
            row[3], row[4], row[5], row[6]
        )
        for row in reservations
    ]

    expected = [
        (1, "Alex", "Smith", 3, 1, 4, "CONFIRMED"),
        (2, "Elena", "Moretti", 4, 1, 2, "CONFIRMED"),
        (3, "John", "Doe", 5, 2, 10, "CONFIRMED"),
        (4, "Alex", "Smith", 3, 6, 4, "CONFIRMED"),
        (5, "Elena", "Moretti", 4, 6, 1, "CONFIRMED"),
        (6, "John", "Doe", 5, 6, 1, "CONFIRMED"),
        (7, "Alex", "Smith", 3, 7, 4, "CONFIRMED"),
        (8, "Elena", "Moretti", 4, 7, 4, "CONFIRMED"),
    ]

    assert actual == expected


@pytest.mark.asyncio
async def test_seed_reservation_assignments(seeded_engine):
    """Check table sharing, party splitting and assigned seat totals."""

    async with seeded_engine.connect() as conn:
        result = await conn.execute(
            text("""
                SELECT
                    rta.reservation_id,
                    t.table_number,
                    rta.assigned_seats
                FROM reservation_table_assignments rta
                JOIN slot_tables st ON rta.slot_table_id = st.id
                JOIN tables t ON st.table_id = t.id
                WHERE rta.reservation_id < 1000
                ORDER BY rta.reservation_id, t.id
            """)
        )

        rows = result.fetchall()

    actual = {
        reservation_id: {}
        for reservation_id in range(1, 9)
    }

    for reservation_id, table_number, seats in rows:
        actual[reservation_id][table_number] = seats

    expected = {
        1: {"T1": 4},
        2: {"T1": 2},
        3: {"T2": 2, "T3": 8},
        4: {"T10": 4},
        5: {"T11": 1},
        6: {"T12": 1},
        7: {"T13": 4},
        8: {"T14": 4},
    }

    assert actual == expected

    # Check that assigned seats equal each reservation's party size
    async with seeded_engine.connect() as conn:
        result = await conn.execute(
            text("""
                SELECT
                    r.id,
                    r.party_size,
                    COALESCE(SUM(rta.assigned_seats), 0)
                FROM reservations r
                LEFT JOIN reservation_table_assignments rta
                    ON r.id = rta.reservation_id
                GROUP BY r.id, r.party_size
                ORDER BY r.id
            """)
        )

        seat_totals = result.fetchall()

    for reservation_id, party_size, assigned_seats in seat_totals:
        assert assigned_seats == party_size

    # T1 is shared by two reservations, with all 6 seats allocated
    assert actual[1]["T1"] + actual[2]["T1"] == 6

    # John Doe's 10 people are split across T3 and T2
    assert actual[3]["T3"] + actual[3]["T2"] == 10
@pytest.mark.asyncio
async def test_seed_data_business_integrity(seeded_engine):
    """Seeded users, reservations and table assignments satisfy business constraints."""
    async with seeded_engine.connect() as conn:
        # Seeded users must have unique, non-empty email addresses and password hashes.
        result = await conn.execute(text("""
            SELECT
                COUNT(*) AS total_users,
                COUNT(DISTINCT email) AS unique_emails,
                SUM(CASE WHEN email IS NULL OR TRIM(email) = '' THEN 1 ELSE 0 END),
                SUM(CASE WHEN password_hash IS NULL OR TRIM(password_hash) = '' THEN 1 ELSE 0 END)
            FROM users
        """))
        total, unique_emails, empty_emails, empty_hashes = result.one()
        assert total == unique_emails
        assert empty_emails == 0
        assert empty_hashes == 0

        # Every reservation must have a valid time slot, and a valid user unless it is a guest without an account (PO #5).
        result = await conn.execute(text("""
            SELECT COUNT(*)
            FROM reservations r
            LEFT JOIN users u ON u.id = r.user_id
            LEFT JOIN time_slots ts ON ts.id = r.slot_id
            WHERE (r.user_id IS NOT NULL AND u.id IS NULL) OR ts.id IS NULL
        """))
        assert result.scalar_one() == 0

        # Every assignment must link to a reservation and a configured slot table.
        result = await conn.execute(text("""
            SELECT COUNT(*)
            FROM reservation_table_assignments rta
            LEFT JOIN reservations r ON r.id = rta.reservation_id
            LEFT JOIN slot_tables st ON st.id = rta.slot_table_id
            WHERE r.id IS NULL OR st.id IS NULL OR rta.assigned_seats <= 0
        """))
        assert result.scalar_one() == 0

        # A slot-table configuration cannot offer more seats than its physical table.
        result = await conn.execute(text("""
            SELECT COUNT(*)
            FROM slot_tables st
            JOIN tables t ON t.id = st.table_id
            WHERE st.available_seats > t.capacity OR st.available_seats < 0
        """))
        assert result.scalar_one() == 0

        # A reservation's assigned seats must not exceed the configured capacity
        # of the slot table it uses.
        result = await conn.execute(text("""
            SELECT COUNT(*)
            FROM reservation_table_assignments rta
            JOIN slot_tables st ON st.id = rta.slot_table_id
            WHERE rta.assigned_seats > st.available_seats
        """))
        assert result.scalar_one() == 0
@pytest.mark.asyncio
async def test_sprint2_mh04_availability_scenarios(seeded_engine):
    """Verify Sprint 2 (003 migration) performance indexes and MH-04 availability scenarios."""
    async with seeded_engine.connect() as conn:
        # 1. Check Sprint 2 composite performance indexes exist
        result = await conn.execute(
            text("""
                SELECT name
                FROM sqlite_master
                WHERE type = 'index'
            """)
        )
        index_names = {row[0] for row in result.fetchall()}
        expected_indexes = {
            "idx_slot_tables_slot_avail",
            "idx_reservations_slot_status",
            "idx_rta_slot_res",
            "idx_time_slots_date_status",
            "idx_time_slots_lookup",
        }
        assert expected_indexes.issubset(index_names)

        # 2. Check free seats per table for Slot 5 (3 tables of 2 = 6 free seats)
        #    and Slot 6 (2 + 3 + 1 = 6 free seats), and Slot 7 (0 free seats)
        result = await conn.execute(
            text("""
                SELECT
                    st.slot_id,
                    t.table_number,
                    st.available_seats - COALESCE(SUM(
                        CASE WHEN r.status = 'CONFIRMED' THEN rta.assigned_seats ELSE 0 END
                    ), 0) AS free_seats
                FROM slot_tables st
                JOIN tables t ON st.table_id = t.id
                LEFT JOIN reservation_table_assignments rta ON rta.slot_table_id = st.id
                LEFT JOIN reservations r ON r.id = rta.reservation_id
                WHERE st.slot_id IN (5, 6, 7)
                GROUP BY st.slot_id, t.id, t.table_number, st.available_seats
                ORDER BY st.slot_id, t.id
            """)
        )
        free_by_slot = {}
        for slot_id, table_number, free_seats in result.fetchall():
            free_by_slot.setdefault(slot_id, {})[table_number] = free_seats

        assert free_by_slot[5] == {"T7": 2, "T8": 2, "T9": 2}
        assert free_by_slot[6] == {"T10": 2, "T11": 3, "T12": 1}
        assert free_by_slot[7] == {"T13": 0, "T14": 0}

        # 3. Check Slot 8 is CLOSED
        result = await conn.execute(
            text("SELECT status FROM time_slots WHERE id = 8")
        )
        assert result.scalar_one() == "CLOSED"


@pytest.mark.asyncio
async def test_demo_data_follows_the_rules_of_the_booking(seeded_engine):
    """011_demo_data: the sample for the demos is consistent as if every booking had been made through the app."""
    async with seeded_engine.connect() as conn:
        async def count(query):
            return (await conn.execute(text(query))).scalar_one()

        # the seats of a slot table are never given to more people than it has, also when parties share it
        assert await count("""
            SELECT COUNT(*) FROM (
                SELECT st.id FROM slot_tables st JOIN reservation_table_assignments rta ON rta.slot_table_id = st.id
                GROUP BY st.id HAVING SUM(rta.assigned_seats) > st.available_seats)
        """) == 0
        # every booking has tables for all its guests
        assert await count("""
            SELECT COUNT(*) FROM reservations r
            WHERE r.party_size != (SELECT COALESCE(SUM(assigned_seats), 0) FROM reservation_table_assignments WHERE reservation_id = r.id)
        """) == 0
        # two slots of the same day never overlap (PO #31), and every slot has tables
        assert await count("""
            SELECT COUNT(*) FROM time_slots a JOIN time_slots b
            ON a.date = b.date AND a.id < b.id AND a.start_time < b.end_time AND b.start_time < a.end_time
        """) == 0
        assert await count("SELECT COUNT(*) FROM time_slots t WHERE NOT EXISTS (SELECT 1 FROM slot_tables WHERE slot_id = t.id)") == 0
        # a table always has its seats (PO #47)
        assert await count("SELECT COUNT(*) FROM slot_tables st JOIN tables t ON t.id = st.table_id WHERE st.available_seats != t.capacity") == 0
        # the references look like the ones the app gives
        assert await count("""
            SELECT COUNT(*) FROM reservations WHERE id >= 1000 AND booking_reference NOT GLOB
            'MH-[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]-[0-9A-F][0-9A-F][0-9A-F][0-9A-F][0-9A-F][0-9A-F]'
        """) == 0
        # the days the E2E tests use are left as sprints 1 and 2 made them
        assert await count("""
            SELECT COUNT(*) FROM time_slots WHERE id >= 1000
            AND date IN (date('now', '+7 days'), date('now', '+10 days'), date('now', '+14 days'))
        """) == 0
        # there is something to show: past and future bookings, guests without an account, allergies
        assert await count("SELECT COUNT(*) FROM reservations r JOIN time_slots t ON t.id = r.slot_id WHERE t.date < date('now')") > 0
        assert await count("SELECT COUNT(*) FROM reservations r JOIN time_slots t ON t.id = r.slot_id WHERE t.date > date('now')") > 0
        assert await count("SELECT COUNT(*) FROM reservations WHERE user_id IS NULL") > 0
        assert await count("SELECT COUNT(*) FROM special_requirements WHERE has_allergy = 1") > 0
        # a meal of the day, which can be already started, and cancelled bookings in the histories of the three sample hikers
        assert await count("SELECT COUNT(*) FROM reservations r JOIN time_slots t ON t.id = r.slot_id WHERE t.date = date('now')") > 0
        assert await count("SELECT COUNT(DISTINCT user_id) FROM reservations WHERE status = 'CANCELLED' AND user_id IN (3, 4, 5)") == 3
        # the API sends the phones back through its Phone type, so a number it refuses is a 500 on the page that lists it
        phones = (await conn.execute(text(
            "SELECT phone FROM users WHERE phone IS NOT NULL UNION SELECT contact_phone FROM reservations WHERE contact_phone IS NOT NULL"
        ))).scalars().all()
        for phone in phones:
            TypeAdapter(Phone).validate_python(phone)
