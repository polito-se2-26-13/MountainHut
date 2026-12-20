"""Unit tests of the photos of the dishes: the checks of ImageController alone, with the repository replaced,
so that only its own rules run. The limits a running server reaches with a photo of many megabytes or of too
many pixels are reached here by moving the limit down, and the files the controller writes land in a folder
of the test instead of uploads/images."""
from io import BytesIO
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import UploadFile
from PIL import Image

from server.controllers import image_controller as ic
from server.models.DTO.image_dto import ImageRecord, ImageResponse
from server.models.error.notfound_error import NotFoundError
from server.models.error.unsupported_error import UnsupportedError


def a_photo(fmt="JPEG", size=(4, 4)):
    """A real image of the given format, as the page uploads it."""
    buffer = BytesIO()
    Image.new("RGB", size).save(buffer, format=fmt)
    return buffer.getvalue()


def an_upload(content):
    return UploadFile(file=BytesIO(content), filename="dish.jpg")


@pytest.fixture
def images(monkeypatch, tmp_path):
    """The controller with a repository that records what it is asked, and the photos landing in a folder of
    the test, so that nothing is left in uploads/images."""
    monkeypatch.setattr(ic, "UPLOAD_DIR", tmp_path)
    controller = ic.ImageController()
    repo = MagicMock(
        get_images_info=AsyncMock(return_value=None),
        save_image=AsyncMock(return_value=ImageRecord(id=1, imagePath="images/kept.jpg",
                                                      contentType="image/jpeg", fileSize=123)),
    )
    controller.repo = repo
    return controller, repo, tmp_path


async def test_an_accepted_photo_is_kept_on_the_disk_and_its_row_saved(images):
    controller, repo, folder = images
    photo = a_photo()

    result = await controller.recive_images(an_upload(photo))

    # the page reads back the type and the size, never the path of the file on the server
    assert result == ImageResponse(id=1, contentType="image/jpeg", fileSize=123)
    kept = repo.save_image.await_args.args[0]
    assert (kept.contentType, kept.fileSize) == ("image/jpeg", len(photo))
    # the row points at the file just written, of the very bytes that arrived
    assert (folder / Path(kept.imagePath).name).read_bytes() == photo


@pytest.mark.parametrize("fmt", ["PNG", "WEBP"])  # JPEG is the photo above
async def test_the_photo_is_kept_in_the_format_it_arrived_in(images, fmt):
    controller, repo, _ = images

    await controller.recive_images(an_upload(a_photo(fmt=fmt)))

    assert repo.save_image.await_args.args[0].contentType == f"image/{fmt.lower()}"


async def test_a_photo_bigger_than_the_limit_is_refused(images, monkeypatch):
    controller, repo, _ = images
    monkeypatch.setattr(ic, "MAX_IMAGE_SIZE", 1024)   # the 5 MB of the server, moved down

    with pytest.raises(UnsupportedError, match="Image too large"):
        await controller.recive_images(an_upload(b"x" * 2048))
    repo.save_image.assert_not_awaited()


async def test_a_photo_of_too_many_pixels_is_refused(images, monkeypatch):
    controller, repo, _ = images
    monkeypatch.setattr(ic, "MAX_IMAGE_PIXELS", 4)   # the 25 million of the server, moved down to 2x2

    with pytest.raises(UnsupportedError, match="Image dimensions too large"):
        await controller.recive_images(an_upload(a_photo(size=(4, 4))))
    repo.save_image.assert_not_awaited()


@pytest.mark.parametrize("bomb_limit", [4, 8])   # 4: the library raises, 8: the library warns and the server refuses
async def test_a_photo_that_looks_like_a_bomb_is_refused(images, monkeypatch, bomb_limit):
    controller, repo, _ = images
    # the guard of the image library itself, moved down: a 4x4 photo (16 pixels) is now a bomb
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", bomb_limit)

    with pytest.raises(UnsupportedError, match="Image dimensions too large"):
        await controller.recive_images(an_upload(a_photo(size=(4, 4))))
    repo.save_image.assert_not_awaited()


async def test_a_photo_the_menu_pages_cannot_show_is_refused(images):
    controller, repo, _ = images

    # a real image, but a GIF: the server keeps JPEG, PNG and WEBP only
    with pytest.raises(UnsupportedError, match="Invalid image file"):
        await controller.recive_images(an_upload(a_photo(fmt="GIF")))
    repo.save_image.assert_not_awaited()


async def test_a_photo_whose_row_could_not_be_saved_leaves_no_file_behind(images):
    controller, repo, folder = images
    repo.save_image.side_effect = RuntimeError("the database is down")

    with pytest.raises(RuntimeError):
        await controller.recive_images(an_upload(a_photo()))

    # the file was written, but the row was not: the photo must not stay on the disk
    assert list(folder.iterdir()) == []


async def test_a_write_that_fails_is_reported_as_it_is(images, monkeypatch):
    controller, repo, folder = images

    def no_space_left(*_args, **_kwargs):
        raise OSError("no space left on the disk")

    monkeypatch.setattr(ic.aiofiles, "open", no_space_left)

    with pytest.raises(OSError, match="no space left"):
        await controller.recive_images(an_upload(a_photo()))

    # the cleanup of a file that was never written must not hide the error of the write
    repo.save_image.assert_not_awaited()
    assert list(folder.iterdir()) == []


async def test_the_info_of_a_photo_is_served_without_its_path(images):
    controller, repo, _ = images
    repo.get_images_info.return_value = ImageRecord(id=7, imagePath="images/dish.png",
                                                    contentType="image/png", fileSize=42)

    result = await controller.get_images_info(7)

    assert result == ImageResponse(id=7, contentType="image/png", fileSize=42)


async def test_the_info_of_an_unknown_photo_is_not_found(images):
    controller, repo, _ = images
    repo.get_images_info.return_value = None

    with pytest.raises(NotFoundError, match="not found"):
        await controller.get_images_info(999)
