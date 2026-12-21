from typing import Optional

from pydantic import BaseModel, EmailStr, Field
from datetime import date, time, datetime
from server.models.enum.meal_type import MealType
class Table(BaseModel):
    tableNumber:str
    seats: int

class TableCreation(Table):
    # the area of a table used for the first time (Main hall, Terrace...); a table that exists keeps its own (PO #47)
    location: str|None=Field(None, max_length=100)

class SlotResponse(BaseModel):
    slotId: int
    date:date
    startTime: str
    endTime: str
    mealType: MealType|None=None #TODO for test test_slots_of_a_date_are_listed_as_the_pages_read_them mealType is required
    tables:list[Table]
    message:str

class SlotCreation(BaseModel):
    date: date
    startTime: time
    endTime: time
    mealType: MealType|None=None #TODO for test test_slots_of_a_date_are_listed_as_the_pages_read_them mealType is required
    tables: list[TableCreation]

class SlotDetail(BaseModel):
    slotId: int
    date:date
    startTime: str
    endTime: str
    mealType: MealType |None=None #TODO for test test_slots_of_a_date_are_listed_as_the_pages_read_them mealType is required
    fixedMenuId: Optional[int]=None
    alacarteMenuId: Optional[int]=None
    tables:list[Table]

class CopyWeekResponse(BaseModel):
    """Response for copying a weekly schedule onto another week (MH-09)."""
    slotAdded: int

class SlotForMenu(BaseModel):
    slotId: int
    date:date
    startTime: time
    endTime: time
    mealType: MealType |None=None

class SlotInfoReservation(BaseModel):
    slotId: int
    date:date
    startTime: time
    endTime: time
    mealType: Optional[MealType]=None
