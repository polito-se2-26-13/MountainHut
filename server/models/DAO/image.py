from sqlalchemy.orm import Mapped, mapped_column
from server.database import Base
from server.models.DTO.image_dto import ImageRecord

class ImagesDAO(Base):
    __tablename__ = "images"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    image_path: Mapped[str] = mapped_column(nullable=False)
    content_type: Mapped[str] = mapped_column(nullable=False)
    file_size: Mapped[int]=mapped_column(nullable=False)

    def to_domain(self)->ImageRecord:
        return ImageRecord(
            id=self.id,
            imagePath=self.image_path,
            contentType=self.content_type,
            fileSize=self.file_size,
        )
    