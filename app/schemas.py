from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ErrorResponse(BaseModel):
    detail: str


class LockerFields(BaseModel):
    locker_number: str = Field(min_length=1, max_length=50)
    student_name: str | None = Field(default=None, max_length=120)
    location: str = Field(min_length=1, max_length=120)


class LockerCreate(LockerFields):
    pass


class LockerUpdate(LockerFields):
    pass


class LockerRead(LockerFields):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime


class ItemFields(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = None
    locker_id: int | None = Field(default=None, ge=1)


class ItemCreate(ItemFields):
    pass


class ItemUpdate(ItemFields):
    pass


class ItemRead(ItemFields):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
