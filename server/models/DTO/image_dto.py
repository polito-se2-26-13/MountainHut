from typing import Optional

from pydantic import BaseModel

class ImageRecord(BaseModel):
    id: Optional[int]=None
    imagePath:str
    contentType:str
    fileSize:int

class ImageResponse(BaseModel):
    id:int
    contentType:str
    fileSize:int