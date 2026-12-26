import re
from io import BytesIO

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from tests.helpers import assert_error

BASE = "http://192.168.1.10:8000"


def picture(format="JPEG", size=(80, 40), mode="RGB", **options) -> bytes:
    buffer = BytesIO()
    Image.new(mode, size, "red").save(buffer, format, **options)
    return buffer.getvalue()


def upload(api, content: bytes, name="photo.jpg", content_type="image/jpeg"):
    file = SimpleUploadedFile(name, content, content_type)
    return api.post("/v1/images", {"file": file}, format="multipart")


def opened(api, url: str) -> Image.Image:
    response = api.get(url.removeprefix(BASE))
    assert response.status_code == 200
    content = b"".join(response.streaming_content)
    response.close()
    return Image.open(BytesIO(content))


class TestUpload:
    @pytest.mark.parametrize(
        ("format", "extension", "content_type"),
        [
            ("JPEG", "jpg", "image/jpeg"),
            ("PNG", "png", "image/png"),
            ("WEBP", "webp", "image/webp"),
        ],
    )
    def test_answers_an_absolute_address_that_opens_without_a_session(
        self, client_api, api, format, extension, content_type
    ):
        response = upload(client_api, picture(format))
        assert response.status_code == 201
        body = response.json()
        assert set(body) == {"url"}
        assert re.fullmatch(rf"{BASE}/media/images/[0-9a-f]{{32}}\.{extension}", body["url"])

        served = api.get(body["url"].removeprefix(BASE))
        assert served.status_code == 200
        assert served["Content-Type"] == content_type
        assert served["X-Content-Type-Options"] == "nosniff"
        assert "immutable" in served["Cache-Control"]
        served.close()
        assert opened(api, body["url"]).format == format

    def test_the_name_is_random(self, client_api):
        first, second = (upload(client_api, picture()).json()["url"] for _ in range(2))
        assert first != second

    def test_removes_the_metadata(self, client_api, api):
        exif = Image.Exif()
        exif[0x010F] = "Phone brand"
        exif.get_ifd(0x8825)[1] = "N"  # Location
        content = picture(exif=exif, comment=b"private comment")
        assert b"Phone brand" in content
        assert b"private comment" in content
        image = opened(api, upload(client_api, content).json()["url"])
        assert not image.getexif()
        assert "comment" not in image.info
        assert "exif" not in image.info

    def test_applies_the_rotation_before_removing_it(self, client_api, api):
        exif = Image.Exif()
        exif[0x0112] = 6  # Taken with the phone on its side.
        url = upload(client_api, picture(size=(80, 40), exif=exif)).json()["url"]
        assert opened(api, url).size == (40, 80)

    def test_reduces_big_images(self, client_api, api, settings):
        settings.STORED_IMAGE_SIDE = 100
        url = upload(client_api, picture(size=(400, 200))).json()["url"]
        assert opened(api, url).size == (100, 50)

    def test_keeps_the_transparency(self, client_api, api):
        url = upload(client_api, picture("PNG", mode="RGBA")).json()["url"]
        assert opened(api, url).mode == "RGBA"

    @pytest.mark.parametrize("mode", ["L", "CMYK"])
    def test_accepts_other_color_modes(self, client_api, api, mode):
        content = BytesIO()
        Image.new(mode, (20, 20)).save(content, "JPEG")
        url = upload(client_api, content.getvalue()).json()["url"]
        assert opened(api, url).mode == "RGB"

    def test_accepts_the_jpeg_variant_of_many_phones(self, client_api, api):
        content = BytesIO()
        extra = Image.new("RGB", (20, 20))
        Image.new("RGB", (80, 40)).save(content, "MPO", save_all=True, append_images=[extra])
        url = upload(client_api, content.getvalue()).json()["url"]
        assert url.endswith(".jpg")
        assert opened(api, url).size == (80, 40)


class TestRejected:
    @pytest.mark.parametrize(
        "content",
        [
            b"",
            b"just text",
            b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>",
            b"\xff\xd8\xff\xe0 fake jpeg",
            picture()[:200],
            picture("PNG")[:60],
            picture("GIF"),
            picture("BMP"),
        ],
        ids=["empty", "text", "svg", "fake", "cut-jpeg", "cut-png", "gif", "bmp"],
    )
    def test_what_is_not_an_accepted_image(self, client_api, content, settings, tmp_path):
        assert_error(upload(client_api, content), 422, "VALIDATION")
        assert not list(tmp_path.rglob("*.*"))

    def test_too_many_pixels(self, client_api, settings):
        settings.MAX_IMAGE_PIXELS = 80 * 40 - 1
        assert_error(upload(client_api, picture()), 422, "VALIDATION")

    def test_too_heavy(self, client_api, settings):
        settings.MAX_IMAGE_BYTES = 100
        assert_error(upload(client_api, picture()), 422, "VALIDATION")

    def test_far_too_heavy(self, client_api, settings):
        """Rejected before the file is read."""
        settings.MAX_IMAGE_BYTES = 100
        assert_error(upload(client_api, b"x" * 200_000), 422, "VALIDATION")

    @pytest.mark.parametrize(
        "fields",
        [
            pytest.param({f"field{n}": "1" for n in range(1200)}, id="fields"),
            pytest.param(
                {f"file{n}": SimpleUploadedFile("a.jpg", b"1") for n in range(150)}, id="files"
            ),
            pytest.param({"text": "a" * 3_000_000}, id="text"),
        ],
    )
    def test_a_form_with_too_much_of_anything(self, client_api, fields):
        response = client_api.post("/v1/images", fields, format="multipart")
        assert_error(response, 422, "VALIDATION")

    def test_without_the_file(self, client_api):
        response = client_api.post("/v1/images", {}, format="multipart")
        assert_error(response, 422, "VALIDATION")
        response = client_api.post("/v1/images", {"file": "text"}, format="multipart")
        assert_error(response, 422, "VALIDATION")
        assert_error(client_api.post("/v1/images", {"file": "text"}), 422, "VALIDATION")


class TestServing:
    @pytest.mark.parametrize(
        "path",
        [
            "/media/images/" + "0" * 32 + ".jpg",
            "/media/images/../../config/settings.py",
            "/media/images/%2e%2e%2fsettings.py",
            "/media/images/",
            "/media/",
        ],
    )
    def test_only_stored_images_are_served(self, api, db, path):
        assert_error(api.get(path), 404, "NOT_FOUND")

    def test_they_cannot_be_modified(self, client_api):
        url = upload(client_api, picture()).json()["url"].removeprefix(BASE)
        assert_error(client_api.delete(url), 404, "NOT_FOUND")


class TestUse:
    """The app uploads first and then sends the address back."""

    def test_an_uploaded_image_follows_the_server_when_it_moves(self, admin_api, service, settings):
        url = upload(admin_api, picture()).json()["url"]
        body = {
            "name": "Corte",
            "description": "",
            "image": url,
            "duration": 30,
            "price": 1000,
            "active": True,
        }
        path = f"/v1/services/{service.id}"
        assert admin_api.put(path, body).json()["image"] == url

        settings.PUBLIC_BASE_URL = "http://mi-computador:8000"
        moved = url.replace(BASE, "http://mi-computador:8000")
        assert admin_api.get(path).json()["image"] == moved
        # The app may still remember the old address, or send the new one.
        assert admin_api.put(path, body).json()["image"] == moved
        assert admin_api.put(path, {**body, "image": moved}).json()["image"] == moved
