from typing import Optional
from sqlalchemy import delete, insert, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from server.database import AsyncSessionLocal
from server.models.DAO.image import ImagesDAO
from server.models.DTO.image_dto import ImageRecord

class ImageRepository:
    def __init__(self, session: Optional[AsyncSession] = None):
        self._session = session

    async def _get_session(self) -> AsyncSession:
        return self._session or AsyncSessionLocal()
    
    async def get_images_info(self,id:int)->ImageRecord:
        async with await self._get_session() as session:
            result= await session.execute(select(ImagesDAO).where(ImagesDAO.id==id))
        image = result.scalar_one_or_none()
        return image.to_domain() if image else None

    async def save_image(self, image: ImageRecord) -> ImageRecord:
        async with await self._get_session() as session:
            async with session.begin():
                image_dao = ImagesDAO(
                    image_path=image.imagePath,
                    content_type=image.contentType,
                    file_size=image.fileSize
                )

                session.add(image_dao)
                await session.flush()

                return ImageRecord(
                    id=image_dao.id,
                    imagePath=image_dao.image_path,
                    contentType=image_dao.content_type,
                    fileSize=image_dao.file_size
                )
    