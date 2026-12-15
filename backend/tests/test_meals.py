import io

from PIL import Image

from app.core.config import get_settings
from tests.conftest import API, image_bytes, make_child, register, upload


def test_upload_creates_meal_awaiting_confirmation(client, parent):
    child = make_child(client, parent)
    r = upload(client, parent, child["id"])
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["status"] == "awaiting_confirmation" and body["requires_confirmation"] is True
    assert body["image_url"].startswith(f"{API}/meals/{body['meal_id']}/image?token=")


def test_png_accepted(client, parent):
    child = make_child(client, parent)
    assert upload(client, parent, child["id"], data=image_bytes("PNG"), filename="m.png",
                  content_type="image/png").status_code == 201


def test_unsupported_format_rejected(client, parent):
    child = make_child(client, parent)
    buf = io.BytesIO()
    Image.new("RGB", (200, 200)).save(buf, format="GIF")
    r = upload(client, parent, child["id"], data=buf.getvalue(), filename="m.gif", content_type="image/gif")
    assert r.status_code == 415 and r.json()["error"]["code"] == "UNSUPPORTED_IMAGE_FORMAT"


def test_disguised_file_rejected(client, parent):
    child = make_child(client, parent)
    r = upload(client, parent, child["id"], data=b"<?php system($_GET['x']); ?>" * 20, filename="meal.jpg")
    assert r.status_code == 415


def test_truncated_image_rejected(client, parent):
    child = make_child(client, parent)
    r = upload(client, parent, child["id"], data=image_bytes()[:600])
    assert r.status_code == 422 and r.json()["error"]["code"] == "INVALID_IMAGE"


def test_too_small_and_too_large(client, parent, monkeypatch):
    child = make_child(client, parent)
    assert upload(client, parent, child["id"], data=image_bytes(size=(40, 40))).status_code == 422
    monkeypatch.setenv("MAX_UPLOAD_MB", "0.001")
    get_settings.cache_clear()
    assert upload(client, parent, child["id"]).status_code == 413


def test_exif_metadata_is_stripped(client, parent):
    child = make_child(client, parent)
    img = Image.open(io.BytesIO(image_bytes()))
    exif = Image.Exif()
    exif[0x010F] = "PhoneMaker"  # camera make
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif.tobytes())
    meal = upload(client, parent, child["id"], data=buf.getvalue()).json()
    stored = client.get(f"{API}/meals/{meal['meal_id']}/image", headers=parent).content
    assert b"PhoneMaker" not in stored and not Image.open(io.BytesIO(stored)).getexif()


def test_image_access_control(client, parent):
    child = make_child(client, parent)
    meal = upload(client, parent, child["id"]).json()
    url = f"{API}/meals/{meal['meal_id']}/image"
    assert client.get(url).status_code == 401
    r = client.get(url, headers=parent)
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"
    assert r.headers["cache-control"] == "private, no-store"
    assert client.get(meal["image_url"]).status_code == 200  # signed URL works without a header
    other, _ = register(client)
    assert client.get(url, headers=other).status_code == 404
    # a signed URL is bound to one meal
    other_child = make_child(client, other)
    other_meal = upload(client, other, other_child["id"]).json()
    token = meal["image_url"].split("token=")[1]
    assert client.get(f"{API}/meals/{other_meal['meal_id']}/image?token={token}").status_code == 401


def test_storage_path_never_exposed(client, parent):
    child = make_child(client, parent)
    meal = upload(client, parent, child["id"]).json()
    detail = client.get(f"{API}/meals/{meal['meal_id']}", headers=parent).text
    assert "meal-images/" not in detail and "storage_key" not in detail


def test_cannot_upload_for_others_child_or_view_only(client, parent):
    child = make_child(client, parent)
    other, o = register(client, "teacher")
    assert upload(client, other, child["id"]).status_code == 404
    client.post(f"{API}/children/{child['id']}/access", json={"email": o["user"]["email"]}, headers=parent)
    assert upload(client, other, child["id"]).status_code == 403  # view access only


def test_history_filters_and_delete(client, parent):
    a, b = make_child(client, parent, name="A"), make_child(client, parent, name="B")
    m1 = upload(client, parent, a["id"], meal_date="2026-01-10T12:00:00Z").json()
    upload(client, parent, b["id"], meal_date="2026-02-10T12:00:00Z")
    assert client.get(f"{API}/meals", headers=parent).json()["total"] == 2
    assert client.get(f"{API}/meals?child_id={a['id']}", headers=parent).json()["total"] == 1
    page = client.get(f"{API}/meals?date_from=2026-02-01&date_to=2026-02-28", headers=parent).json()
    assert page["total"] == 1 and page["items"][0]["child_name"] == "B"
    assert client.get(f"{API}/meals?status=completed", headers=parent).json()["total"] == 0

    assert client.delete(f"{API}/meals/{m1['meal_id']}", headers=parent).status_code == 204
    assert client.get(f"{API}/meals/{m1['meal_id']}", headers=parent).status_code == 404
    storage = get_settings().storage_dir / "meal-images"
    assert len(list(storage.rglob("*.jpg"))) == 1  # the deleted meal's photo is gone


def test_future_meal_date_rejected(client, parent):
    child = make_child(client, parent)
    r = upload(client, parent, child["id"], meal_date="2999-01-01T00:00:00Z")
    assert r.status_code == 422


def test_replace_and_delete_photo(client, parent):
    child = make_child(client, parent)
    meal = upload(client, parent, child["id"]).json()
    mid = meal["meal_id"]
    foods = client.get(f"{API}/foods", headers=parent).json()
    client.post(f"{API}/meals/{mid}/confirm", json={"confirmed_foods": [{"food_id": foods[0]["id"]}]}, headers=parent)

    r = client.put(f"{API}/meals/{mid}/image", headers=parent,
                   files={"image": ("n.jpg", image_bytes(seed=5), "image/jpeg")})
    assert r.status_code == 200 and r.json()["status"] == "awaiting_confirmation"
    assert client.get(f"{API}/meals/{mid}/confirmed-foods", headers=parent).json()["confirmed"] is False

    assert client.delete(f"{API}/meals/{mid}/image", headers=parent).status_code == 204
    detail = client.get(f"{API}/meals/{mid}", headers=parent).json()
    assert detail["image_url"] is None
    assert client.get(f"{API}/meals/{mid}/image", headers=parent).status_code == 404


def test_permanent_child_deletion_removes_meals_and_photos(client, parent):
    child = make_child(client, parent)
    upload(client, parent, child["id"])
    assert client.delete(f"{API}/children/{child['id']}?permanent=true", headers=parent).status_code == 204
    assert client.get(f"{API}/meals", headers=parent).json()["total"] == 0
    assert not list((get_settings().storage_dir / "meal-images").rglob("*.jpg"))
