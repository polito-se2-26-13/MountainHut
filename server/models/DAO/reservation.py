"""Reservation and Table Assignment database models (MH-01 & MH-03)."""
import uuid
from datetime import datetime
from zoneinfo import ZoneInfo
from typing import TYPE_CHECKING, Optional, List

from sqlalchemy import (
    String,
    Integer,
    Boolean,
    Text,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from server.database import Base
from server.models.DTO.reservation_dto import AssignedTableInfo, AssignedTableInfoStaff, ReservationInfoResponse, SpecialRequirementDTO, SpecialRequirementDTOStaff
from server.models.DTO.slot_dto import SlotInfoReservation
from server.models.DTO.user_dto import UserDetailReservationDTO
from server.models.enum.reservation_status import ReservationStatus

if TYPE_CHECKING:
    from server.models.DAO.user import UserDAO
    from server.models.DAO.time_slot import TimeSlotDAO, SlotTableDAO


def generate_booking_reference() -> str:
    """Generate a readable, unique booking reference code (MH-03)."""
    # the date of the hut, also on a server clock in UTC
    return f"MH-{datetime.now(ZoneInfo('Europe/Rome')).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"


class ReservationDAO(Base):
    """Hiker table reservation model (MH-01, MH-03)."""
    __tablename__ = "reservations"
    __table_args__ = (
        # MH-01 rule: only one booking per time slot on a date per hiker
        UniqueConstraint("user_id", "slot_id", name="uq_user_slot_reservation"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    booking_reference: Mapped[str] = mapped_column(
        String(32), unique=True, nullable=False, index=True, default=generate_booking_reference
    )
    # empty for a guest without account booked by the staff (MH-07, PO #5), as in migration 006
    user_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    slot_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("time_slots.id", ondelete="CASCADE"), nullable=False, index=True
    )
    party_size: Mapped[int] = mapped_column(Integer, nullable=False)
    contact_name: Mapped[str] = mapped_column(String(200), nullable=False)
    # empty only for a temporary hiker booked by the staff without an email (PO #5)
    contact_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    contact_phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=ReservationStatus.CONFIRMED.value
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    # Relationships with eager selectin loading for async operations
    hiker: Mapped["UserDAO"] = relationship("UserDAO", lazy="selectin")
    slot: Mapped["TimeSlotDAO"] = relationship("TimeSlotDAO", back_populates="reservations", lazy="selectin")
    table_assignments: Mapped[List["ReservationTableAssignmentDAO"]] = relationship(
        "ReservationTableAssignmentDAO",
        back_populates="reservation",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    # delete-orphan: the change of a booking (MH-06) replaces the whole list
    requirements: Mapped[List["SpecialRequirementDAO"]] = relationship(
        "SpecialRequirementDAO",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    def to_confirmation_dict(self) -> dict:
        """Returns details needed for booking confirmation email / view (MH-03)."""
        assigned_tables = [
            {
                "tableNumber": ta.slot_table.table.table_number,
                "tableLocation": ta.slot_table.table.location,
                "seatsAssigned": ta.assigned_seats,
            }
            for ta in self.table_assignments
            if ta.slot_table and ta.slot_table.table
        ]
        return {
            "bookingReference": self.booking_reference,
            "hikerName": self.contact_name,
            "hikerEmail": self.contact_email,
            "hikerPhone": self.contact_phone,
            "date": self.slot.date.isoformat() if self.slot and self.slot.date else None,
            "timeSlot": (
                f"{self.slot.start_time.strftime('%H:%M')} - {self.slot.end_time.strftime('%H:%M')}"
                if self.slot and self.slot.start_time and self.slot.end_time
                else None
            ),
            "partySize": self.party_size,
            "status": self.status,
            "assignedTables": assigned_tables,
            "createdAt": self.created_at.isoformat() if self.created_at else None,
        }

    def to_dict(self) -> dict:
        data = self.to_confirmation_dict()
        data["id"] = self.id
        data["userId"] = self.user_id
        data["slotId"] = self.slot_id
        data["updatedAt"] = self.updated_at.isoformat() if self.updated_at else None
        return data

    def to_ReservationInfoResponse(self)->ReservationInfoResponse:
        return ReservationInfoResponse(
            id=self.id,
            bookingReference=self.booking_reference,
            user=UserDetailReservationDTO(
                id=self.hiker.id,
                email=self.hiker.email,
                firstName=self.hiker.first_name,
                lastName=self.hiker.last_name,
                phone=self.hiker.phone,
                emergencyContact=self.hiker.emergency_contact
            ) if self.hiker else None,
            slot=SlotInfoReservation(
                slotId=self.slot.id,
                date=self.slot.date,
                startTime=self.slot.start_time,
                endTime=self.slot.end_time,
                mealType=self.slot.meal_type
            ),
            partySize=self.party_size,
            specialRequirements=[SpecialRequirementDTOStaff(
                    id=req.id,
                    description=req.description,
                    has_allergy=req.has_allergy,
                )
                for req in self.requirements
            ],
            contactName=self.contact_name,
            contactEmail=self.contact_email,
            contactPhone= self.contact_phone,
            status=self.status,
            assignedTables=[AssignedTableInfoStaff(
                table_id=ta.slot_table.table.id,
                table_number=ta.slot_table.table.table_number,
                assigned_seats=ta.assigned_seats,
                capacity=ta.slot_table.table.capacity,
                #free_seats=ta.slot_table.free_seats
                )for ta in self.table_assignments
            ]
        )

    def __repr__(self) -> str:
        return (
            f"<ReservationDAO(id={self.id}, ref='{self.booking_reference}', "
            f"user_id={self.user_id}, slot_id={self.slot_id}, party_size={self.party_size})>"
        )


class ReservationTableAssignmentDAO(Base):
    """Maps reserved seats across one or more tables in a slot (MH-01 Table Assignment)."""
    __tablename__ = "reservation_table_assignments"
    __table_args__ = (
        UniqueConstraint("reservation_id", "slot_table_id", name="uq_reservation_slot_table"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    reservation_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("reservations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    slot_table_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("slot_tables.id", ondelete="CASCADE"), nullable=False, index=True
    )
    assigned_seats: Mapped[int] = mapped_column(Integer, nullable=False)

    # Relationships with eager selectin loading for async operations
    reservation: Mapped["ReservationDAO"] = relationship(
        "ReservationDAO", back_populates="table_assignments", lazy="selectin"
    )
    slot_table: Mapped["SlotTableDAO"] = relationship(
        "SlotTableDAO", back_populates="assignments", lazy="selectin"
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "reservationId": self.reservation_id,
            "slotTableId": self.slot_table_id,
            "assignedSeats": self.assigned_seats,
            "tableNumber": (
                self.slot_table.table.table_number
                if self.slot_table and self.slot_table.table
                else None
            ),
        }

    def __repr__(self) -> str:
        return (
            f"<ReservationTableAssignmentDAO(id={self.id}, res_id={self.reservation_id}, "
            f"slot_table_id={self.slot_table_id}, seats={self.assigned_seats})>"
        )


class SpecialRequirementDAO(Base):
    """One requirement of a booking for part of the party, e.g. "1 vegan, peanut allergy" (MH-05)."""
    __tablename__ = "special_requirements"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    reservation_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("reservations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    has_allergy: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
