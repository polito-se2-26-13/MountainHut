"""DTOs for table reservation and slot availability (MH-44)."""
from datetime import datetime
from typing import Annotated, Optional, List
from pydantic import ConfigDict
from pydantic import BaseModel, EmailStr, Field, StringConstraints, model_validator
from server.models.DTO.slot_dto import SlotInfoReservation
from server.models.DTO.user_dto import Phone, Name, UserDetailReservationDTO
from server.models.enum.hiker_type import HikerType
from server.models.enum.meal_type import MealType

class SpecialRequirementDTO(BaseModel):
    """One requirement for part of the party, with its own allergy flag (MH-05)."""
    has_allergy: bool = False
    # spaces are cut first, as in Name, so a description of only spaces is refused
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]

    model_config = ConfigDict(from_attributes=True)

class SpecialRequirementDTOStaff(BaseModel):
    """One requirement for part of the party, with its own allergy flag (MH-05)."""
    id: Optional[int]=None
    has_allergy: bool = False
    # spaces are cut first, as in Name, so a description of only spaces is refused
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]

    model_config = ConfigDict(from_attributes=True)


class ReservationCreate(BaseModel):
    """Payload to book a table for a party in a specific time slot."""
    slot_id: int = Field(..., description="ID of the selected time slot")
    party_size: int = Field(..., ge=1, description="Number of people in the party")
    user_id: Optional[int] = Field(None, description="Ignored by the API, the hiker comes from the login token")
    contact_name: Name = Field(..., description="Full name of contact hiker")
    contact_email: Optional[EmailStr] = Field(None, min_length=5, max_length=100, description="Email for booking confirmation, the one of the account if missing")
    contact_phone: Optional[Phone] = Field(None, description="Mobile number")
    special_requirements: List[SpecialRequirementDTO] = Field([], description="Dietary requirements and allergies")

class ReservationHikerCreate(BaseModel):
    slot_id: int = Field(..., description="ID of the selected time slot")
    party_size: int = Field(..., ge=1, description="Number of people in the party")
    hiker_type: HikerType =Field(...)
    contact_name: Name = Field(..., description="Full name of contact hiker")
    # PO #5: a temporary hiker may give only the name and maybe a phone; the others use the email of their account
    contact_email: Optional[EmailStr] = Field(None, min_length=5, max_length=100, description="Email for booking confirmation")
    contact_phone: Optional[Phone] = Field(None, description="Mobile number")
    special_requirements: List[SpecialRequirementDTO] = Field([], description="Dietary requirements and allergies")
    user_info: Optional[UserDetailReservationDTO]=Field(None)

    @model_validator(mode="after")
    def details_of_the_hiker(self):
        """Missing details are a 422 here, not a 500 later: a new hiker gives what a registration asks (PO #22)"""
        info = self.user_info
        if self.hiker_type == HikerType.NEW and not (info and info.email and info.firstName and info.lastName and info.phone):
            raise ValueError("a new hiker needs email, first name, last name and phone")
        if self.hiker_type == HikerType.PRESENT and not (info and info.id):
            raise ValueError("an existing hiker needs the id chosen in the search")
        return self

class ReservationUpdate(BaseModel):
    """What a hiker can change in a booking (MH-06), sent whole as the change window of the history page does."""
    slot_id: int = Field(..., description="ID of the selected time slot")
    party_size: int = Field(..., ge=1, description="Number of people in the party")
    special_requirements: List[SpecialRequirementDTO] = Field(..., description="Dietary requirements and allergies")

class ReservationUpdate(BaseModel):
    """What a hiker can change in a booking (MH-06), sent whole as the change window of the history page does."""
    slot_id: int = Field(..., description="ID of the selected time slot")
    party_size: int = Field(..., ge=1, description="Number of people in the party")
    special_requirements: List[SpecialRequirementDTO] = Field(..., description="Dietary requirements and allergies")

class ReservationUpdateStaff(BaseModel):
    """What a hiker can change in a booking (MH-06), sent whole as the change window of the history page does."""
    slot_id: int = Field(..., description="ID of the selected time slot")
    party_size: int = Field(..., ge=1, description="Number of people in the party")
    special_requirements: List[SpecialRequirementDTOStaff] = Field(..., description="Dietary requirements and allergies")
    table_set: Optional[list[AssignedTableInfoStaff]]=[]
    
    @model_validator(mode="after")
    def validate_table_set(self):
        if not self.table_set:
            return self
        # Every table must have at least one assigned seat
        if any(table.assigned_seats <= 0 for table in self.table_set):
            raise ValueError("Each table must have at least one assigned seat.")
        # No duplicate table IDs
        table_ids = [table.table_id for table in self.table_set]
        if len(table_ids) != len(set(table_ids)):
            raise ValueError("Duplicate tables are not allowed.")
        # Assigned seats must match party size
        total_seats = sum(table.assigned_seats for table in self.table_set)
        if total_seats != self.party_size:
            raise ValueError(
                "The total assigned seats must match the party size."
            )

        return self
    
class AssignedTableInfo(BaseModel):
    """Details of a table assigned to a reservation."""
    table_id: int
    table_number: str
    assigned_seats: int

class AssignedTableInfoStaff(BaseModel):
    """Details of a table assigned to a reservation."""
    table_id: int
    table_number: str
    assigned_seats: int
    capacity: Optional[int]=0
    free_seats: Optional[int]=0


class ReservationResponse(BaseModel):
    """Response containing reservation details and confirmation info."""
    id: int
    booking_reference: str
    user_id: Optional[int]=None
    slot_id: int
    date: Optional[str] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    party_size: int
    special_requirements: List[SpecialRequirementDTO] = []
    contact_name: str
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    status: str
    assigned_tables: List[AssignedTableInfo] = []

    model_config = ConfigDict(from_attributes=True)

class ReservationForHikerResponse(ReservationResponse):
    """A booking made by the staff, with the password of a new account for the employee to tell the hiker (PO #46)."""
    generated_password: Optional[str] = None


class TableLayoutAssignment(BaseModel):
    """Assigned seats breakdown at a specific table for a party (MH-04)."""
    table_number: str
    assigned_seats: int
    location: Optional[str] = None


class TableCapacityInfo(BaseModel):
    """Real-time capacity and occupancy information for a physical table in a slot."""
    table_number: str
    capacity: int
    occupied_seats: int
    free_seats: int
    location: Optional[str] = None


class SlotAvailabilityResponse(BaseModel):
    """Capacity, availability, and table layout details for a time slot (MH-04)."""
    slot_id: int
    date: str
    start_time: str
    end_time: str
    meal_type: Optional[str] = None
    status: str
    total_capacity: int
    reserved_seats: int
    remaining_seats: int
    is_available: bool = True
    party_size: Optional[int] = None
    layout_summary: Optional[str] = None
    layout: Optional[List[TableLayoutAssignment]] = None
    tables: Optional[List[TableCapacityInfo]] = None


class SlotOccupancyResponse(BaseModel):
    """Booked and free capacity for an employee monitoring one time slot (MH-12)."""
    slot_id: int
    date: str
    start_time: str
    end_time: str
    meal_type: Optional[str] = None
    status: str
    total_capacity: int
    reserved_seats: int
    remaining_seats: int
    tables: List[TableCapacityInfo]

class ReservationMailDTO(BaseModel):
    hiker_name:str
    booking_name:str
    booking_reference: str
    contact_email:str
    date_str: str
    time_slot: str
    party_size: int
    special_reqs: List[SpecialRequirementDTO] = []
    # true for the mail of a change (MH-06), so the hiker sees that the booking was changed
    changed: bool = False
    # true for the mail of a cancellation (MH-08), so the hiker sees that the booking was cancelled
    cancelled: bool = False

class ReservationInfoResponse(BaseModel):
    """Response containing reservation details and confirmation info."""
    id: int
    bookingReference: str
    user: Optional[UserDetailReservationDTO]=None
    slot: SlotInfoReservation
    partySize: int
    specialRequirements: List[SpecialRequirementDTOStaff] = []
    contactName: str
    contactEmail: Optional[str] = None
    contactPhone: Optional[str] = None
    status: str
    assignedTables:List[AssignedTableInfoStaff] = []

class SearchFilter(BaseModel):
    bookingReference: Optional[str]=Field(None,max_length=20)
    dateMin: Optional[datetime]=None
    dateMax: Optional[datetime]=None
    mealType: Optional[MealType]=None
    partySizeMin: Optional[int]=None
    partySizeMax: Optional[int]=None
    contactName: Optional[str]=Field(None,max_length=100)
    contactMail: Optional[str]=Field(None,max_length=100)
    contactNumber: Optional[str]=Field(None,max_length=20)
