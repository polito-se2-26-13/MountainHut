from fastapi import UploadFile
from server.config.config import CHUNK_SIZE, MAX_IMAGE_PIXELS, MAX_IMAGE_SIZE, UPLOAD_DIR
from server.models.enum.allow_image import ALLOWED_IMAGE_TYPES
from server.models.error.unsupported_error import UnsupportedError
from server.models.DTO.image_dto import ImageRecord, ImageResponse
from server.models.error.notfound_error import NotFoundError
from server.repositories.image_repository import ImageRepository
from PIL import Image
from io import BytesIO
import warnings
from uuid import uuid4
from pathlib import Path
import aiofiles
import aiofiles.os
from fastapi.responses import FileResponse

from server.service.mapper_service import ImageRecord_to_ImageResponse

class ImageController():
    def __init__(self):
        self.repo=ImageRepository()

    async def get_images_info(self,id:int)->ImageResponse:
        print("IMAGE ID RICHIESTO:", id)
        result=await self.repo.get_images_info(id)
        print("RISULTATO REPOSITORY:", result)
        if not result:
            raise NotFoundError(f"imange with id {id} not found")
        return ImageRecord_to_ImageResponse(result)

    async def recive_images(self,image: UploadFile)->ImageRecord:
        
        content = bytearray()
        while chunk := await image.read(CHUNK_SIZE):
            content.extend(chunk)
            if len(content) > MAX_IMAGE_SIZE:
                raise UnsupportedError("Image too large")
        content = bytes(content)

        #controll on image
        try:
            with warnings.catch_warnings():
                if not content:
                    raise UnsupportedError("Empty image")
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                img = Image.open(BytesIO(content))
                width, height = img.size
                if width * height > MAX_IMAGE_PIXELS:
                    raise UnsupportedError("Image dimensions too large")
                image_format =ALLOWED_IMAGE_TYPES(img.format)
                img.verify()

        except UnsupportedError:
            raise
        except (Image.DecompressionBombWarning, Image.DecompressionBombError):
            raise UnsupportedError("Image dimensions too large")
        except Exception as ex:
            raise UnsupportedError("Invalid image file") from ex

        #save
        filename = f"{uuid4()}.{image_format.value.lower()}"
        file_path = UPLOAD_DIR / filename

        try:
            async with aiofiles.open(file_path, "wb") as f:
                await f.write(content)
            image_record = await self.repo.save_image(
                ImageRecord(
                    imagePath=f"images/{filename}",
                    contentType=f"image/{image_format.value.lower()}",
                    fileSize=len(content)
                )
            )
        except Exception:
            try:
                await aiofiles.os.remove(file_path)
            except FileNotFoundError:
                pass
            raise
        return ImageRecord_to_ImageResponse(image_record)
        

    async def send_images(self,id:int):
        image: ImageRecord= await self.repo.get_images_info(id)
        if image is None:
            raise NotFoundError("Image not found")

        file_path = Path.cwd() / "uploads" / image.imagePath

        if not file_path.is_file():
            raise NotFoundError("Image file not found")

        return FileResponse(
            path=file_path,
            media_type=image.contentType
        )