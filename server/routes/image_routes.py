
from fastapi import APIRouter, Depends, File, UploadFile,status
from fastapi.responses import FileResponse

from server.config.config import ROUTES
from server.controllers.image_controller import ImageController
from server.middleware.auth_middleware import authenticate_user
from server.models.DTO.image_dto import ImageResponse
from server.models.enum.user_type import UserType


router= APIRouter(prefix=ROUTES['IMAGE'], tags=["Images"])
controller=ImageController()

@router.post("",
            response_model=ImageResponse,
            status_code=status.HTTP_201_CREATED,
            #dependencies=[Depends(authenticate_user([UserType.EMPLOYEE,UserType.WARDEN]))]
            )
async def receive_image(image: UploadFile = File(...)):
    return await controller.recive_images(image)

@router.get(
    "/{image_id}",
    response_class=FileResponse,
)
async def get_image(image_id: int):
    return await controller.send_images(image_id)