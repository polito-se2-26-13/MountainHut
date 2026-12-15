from datetime import datetime
from typing import Optional
from sqlalchemy.orm import Mapped, mapped_column, relationship
from server.database import Base
from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Integer, func
from server.models.DTO.menu_dto import AllergenesRecord, DishAllergenRecord, DishesRecord, MenuDishRecord, MenusRecord
from server.models.enum.dish_category import DishCategory

class AllergenesDAO(Base):
    __tablename__ = "allergenes"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(nullable=False)

    def to_domain(self)->AllergenesRecord:
        return AllergenesRecord(
            id=self.id,
            name=self.name
        )
        

class DishesDAO(Base):
    __tablename__ = "dishes"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(nullable=False)
    description: Mapped[str] = mapped_column(nullable=True)
    ingredients: Mapped[str] = mapped_column(nullable=False)
    category: Mapped[DishCategory] = mapped_column(Enum(DishCategory, native_enum=False),nullable=False)
    image_id:Mapped[Optional[int]]= mapped_column(Integer, ForeignKey("images.id"), index=True)
    price: Mapped[str] = mapped_column(nullable=False)
    currency: Mapped[str] = mapped_column(nullable=False)
    show: Mapped[bool] = mapped_column(Boolean,nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    def to_domain(self)->DishesRecord:
        return DishesRecord(
            id=self.id,
            name=self.name,
            description=self.description,
            ingredients=self.ingredients,
            category=self.category,
            price=str(self.price) if self.price is not None and self.price != "" else None,
            currency=self.currency,
            imageId=self.image_id,
            createdAt=self.created_at,
            updatedAt=self.updated_at,
        )

class DishAllergenDAO(Base):
    __tablename__ = "dish_allergen"
    dish_id: Mapped[int] = mapped_column(Integer, ForeignKey("dishes.id"), nullable=False, index=True, primary_key=True)
    allergen_id: Mapped[int] = mapped_column(Integer, ForeignKey("allergenes.id"), nullable=False, index=True, primary_key=True)

    def to_domain(self)->DishAllergenRecord:
        return DishAllergenRecord(
            dishId=self.dish_id,
            allergenId=self.allergen_id
        )

class MenusDAO(Base):
    __tablename__ = "menus"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(nullable=False)
    is_fixed: Mapped[bool] = mapped_column(Boolean,nullable=False, default=False)
    notes: Mapped[str] =mapped_column(nullable=True)
    price: Mapped[str] =mapped_column(nullable=True)
    currency: Mapped[str] =mapped_column(nullable=True)
    show: Mapped[bool] = mapped_column(Boolean,nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    
    def to_domain(self)->MenusRecord:
        return MenusRecord(
            id=self.id,
            name=self.name,
            isFixed=self.is_fixed,
            notes=self.notes,
            price=str(self.price) if self.price is not None and self.price != "" else None,
            currency=self.currency,
            createdAt=self.created_at,
            updatedAt=self.updated_at,
        )

class MenuDishDAO(Base):
    __tablename__ = "menu_dish"
    dish_id: Mapped[int] = mapped_column(Integer, ForeignKey("dishes.id"), nullable=False, index=True, primary_key=True)
    menu_id: Mapped[int] = mapped_column(Integer, ForeignKey("menus.id"), nullable=False, index=True, primary_key=True)
    
    def to_domain(self)->MenuDishRecord:
        return MenuDishRecord(
            dishId=self.dish_id,
            menuId=self.menu_id,
        )