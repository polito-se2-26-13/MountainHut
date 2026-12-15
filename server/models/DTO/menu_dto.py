from datetime import date, datetime, time
from typing import Optional

from pydantic import BaseModel, Field, field_validator

from server.models.DTO.image_dto import ImageRecord, ImageResponse
from server.models.DTO.slot_dto import SlotForMenu
from server.models.enum.action_menu import DishAction, MenuTimeSlotAction
from server.models.enum.dish_category import DishCategory
from server.service.sanitization_service import sanitize_html


class AllergenesRecord(BaseModel):
    id: Optional[int]=None
    name: str

class DishesRecord(BaseModel):
    id: Optional[int]=None
    name: str
    description: Optional[str]=None
    ingredients: str
    category: DishCategory
    imageId:Optional[int]=None
    price: Optional[str]=None
    currency:Optional[str]=None
    createdAt: datetime
    updatedAt: datetime
    allergenes: Optional[list[AllergenesRecord]]=[]

    
class DishAllergenRecord(BaseModel):
    dishId: int
    allergenId: int

class MenusRecord(BaseModel):
    id: Optional[int]=None
    name: str
    isFixed: bool=False
    notes: Optional[str]=None
    price: Optional[str]=None
    currency:Optional[str]=None
    createdAt: datetime
    updatedAt: datetime
    dishes:Optional[list[DishesRecord]]=None
    timeslots:Optional[list[SlotForMenu]]=None
    

class MenuDishRecord(BaseModel):
    dishId: int
    menuId: int



class DishRequest(BaseModel):
    """USE FOR UPDATE DISH OR INSERT IF ID NULL"""
    id: Optional[int]=None
    name: str= Field(min_length=1,pattern=r".*\S.*")
    description: Optional[str]=None
    ingredients: str
    category: DishCategory
    imageId:Optional[int]=None
    # the dishes table needs a price, so it is asked here and not refused later by the database
    price: float = Field(ge=0)
    currency:Optional[str]=Field(max_length=3)
    allergenes: Optional[list[int]]=[]

    # only the formatted text is HTML, the plain fields are escaped by the pages
    @field_validator("description")
    @classmethod
    def validate_html(cls, value: str) -> str:
        return sanitize_html(value)

class DishResponse(BaseModel):
    id: int
    name: str
    description: Optional[str]=None
    ingredients: str
    category: DishCategory
    price: Optional[str]=None
    currency:Optional[str]=None
    image:Optional[ImageResponse]=None
    allergenes: Optional[list[AllergenesRecord]]=[]


class ReservationForAdvise(BaseModel):
    resId:int
    bookingRef:str
    date: date
    startTime: time
    endTime: time

class ReservationChangeMenuEmail(BaseModel):
    contactEmail:str
    info: list[ReservationForAdvise]=None

class ModifyDish(BaseModel):
    id: int
    action: DishAction

class ModifyTimeSlot(BaseModel):
    id: int
    action: MenuTimeSlotAction

class MenuRequest(BaseModel):
    """USE FOR UPDATE MENU OR INSERT IF ID NULL"""
    menuId: Optional[int]=None
    name: str= Field(min_length=1,pattern=r".*\S.*")
    isFixed: bool=False
    price: Optional[float]=None 
    currency:Optional[str]=Field(None,max_length=3)
    notes: Optional[str]=None
    modifyDishes: Optional[list[ModifyDish]]=[]
    timeSlotId: Optional[list[ModifyTimeSlot]]=[]

    @field_validator("notes")
    @classmethod
    def validate_html(cls, value: str) -> str:
        return sanitize_html(value)
    
class MenuResponse(BaseModel):
    """USE FOR UPDATE MENU OR INSERT IF ID NULL"""
    id: Optional[int]=None
    name: str
    isFixed: bool=False
    price: Optional[str]=None
    currency:Optional[str]=None
    notes: Optional[str]=None
    dishes: Optional[list[DishResponse]]=[]
    timeSlot: Optional[list[SlotForMenu]]=[]

class MenuItemResponce(BaseModel):
        id: Optional[int]=None
        name: str
        isFixed: bool=False
        price: Optional[str]=None
        currency:Optional[str]=None
        notes: Optional[str]=None
