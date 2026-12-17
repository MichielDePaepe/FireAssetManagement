from io import BytesIO
from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import reverse
from PIL import Image

from assets.models import Pager, PagerType, RicCode, RicCodeVectorRelationship
from citygis.models import Vector
from inventory.models import ManagedRelationship
from printers.models import Printer
from printers.services import (
    DPI,
    QR_LABEL_SIZE_PX,
    QR_PRINT_LENGTH_PX,
    QR_PRINT_WIDTH_PX,
    print_qr_label,
    render_qr_label,
)

URL = "https://infoscan.firebru.brussels/?data=1,1,123,1845"


@pytest.fixture
def pager(db):
    return Pager.objects.create(
        serial_number="QR-123", type=PagerType.objects.first(), fireplan_id=123,
        fireplan_qr_url=URL,
    )


@pytest.fixture
def staff(db):
    client = Client()
    client.force_login(get_user_model().objects.create_user("qr-staff", is_staff=True))
    return client


@pytest.fixture
def reader(db):
    client = Client()
    client.force_login(get_user_model().objects.create_user("qr-reader"))
    return client


def printer(name="Printer"):
    return Printer.objects.create(
        name=name, manufacturer="Brother", model="PT-P900W", ip_address="192.0.2.1",
    )


def test_label_preview_and_print_raster():
    preview = render_qr_label(URL, preview=True)
    raster = render_qr_label(URL)
    assert preview.size == (QR_LABEL_SIZE_PX, QR_LABEL_SIZE_PX) == (255, 255)
    assert preview.info["dpi"] == (DPI, DPI)
    assert raster.size == (QR_PRINT_WIDTH_PX, QR_PRINT_LENGTH_PX) == (234, 227)
    assert set(preview.getdata()) == {(0, 0, 0), (255, 220, 0)}
    assert set(raster.getdata()) == {(0, 0, 0), (255, 255, 255)}
    # Both renditions retain identical black modules, shifted only by their margins.
    from PIL import ImageChops

    print_mask = raster.convert("L").point(lambda p: 255 if p == 0 else 0)
    preview_mask = preview.convert("L").point(lambda p: 255 if p == 0 else 0)
    left = (preview.width - raster.width + 1) // 2
    top = (preview.height - raster.height) // 2
    crop = preview_mask.crop((left, top, left + raster.width, top + raster.height))
    assert ImageChops.difference(print_mask, crop).getbbox() is None


def test_preview_is_authenticated_and_returns_png(pager, reader):
    url = reverse("pager-qr-label", args=[pager.pk])
    assert Client().get(url).status_code == 403
    response = reader.get(url)
    assert response.status_code == 200
    assert response["Content-Type"] == "image/png"
    assert Image.open(BytesIO(response.content)).size == (255, 255)


def test_print_staff_only_and_prints_stored_url(pager, reader, staff):
    device = printer()
    url = reverse("pager-print-qr-label", args=[pager.pk])
    with patch("assets.views.print_qr_label") as send:
        assert reader.post(url, {"printer_id": device.pk}).status_code == 403
        assert Client().post(url).status_code == 403
        send.assert_not_called()
        assert staff.post(url, {}, content_type="application/json").status_code == 200
        send.assert_called_once_with(device, URL)


def test_multiple_printers_require_choice_and_validate_id(pager, staff):
    url = reverse("pager-print-qr-label", args=[pager.pk])
    with patch("assets.views.print_qr_label") as send:
        assert staff.post(url, {}, content_type="application/json").status_code == 400
        first = printer()
        other = printer("Other")
        assert staff.post(url, {}, content_type="application/json").status_code == 400
        assert staff.post(url, {"printer_id": 999999}).status_code == 400
        assert staff.post(url, {"printer_id": "invalid"}).status_code == 400
        send.assert_not_called()
        assert staff.post(url, {"printer_id": first.pk}).status_code == 200
        send.assert_called_once_with(first, URL)
        assert staff.post(url, {"printer_id": other.pk}).status_code == 200


def test_missing_qr_and_driver_failure(pager, staff):
    device = printer()
    url = reverse("pager-print-qr-label", args=[pager.pk])
    with patch("assets.views.print_qr_label", side_effect=OSError("offline")) as send:
        assert staff.post(url, {"printer_id": device.pk}).status_code == 502
        pager.fireplan_qr_url = None
        pager.save(update_fields=["fireplan_qr_url"])
        assert staff.get(reverse("pager-qr-label", args=[pager.pk])).status_code == 400
        assert staff.post(url, {"printer_id": device.pk}).status_code == 400
        send.assert_called_once()


def test_brother_receives_printable_raster(pager):
    device = printer()
    with patch("printers.services.BrotherLabel") as driver:
        print_qr_label(device, URL)
    driver.assert_called_once_with(
        device="PT-P900W", target="tcp://192.0.2.1:9100", backend="network"
    )
    kwargs = driver.return_value.print.call_args.kwargs
    assert kwargs["type"] == "18"
    assert len(kwargs["images"]) == 1
    assert kwargs["images"][0].size == (234, 227)


def test_detail_shows_staff_current_vector_and_codes(pager, staff, reader):
    vector = Vector.objects.create(vector_code="A TEST", abbreviation="A TEST")
    ManagedRelationship.assign_operationally(pager.managed_object, vector.managed_object)
    code = RicCode.objects.create(ric_code="123", adc_code="456", alias="Test code")
    RicCodeVectorRelationship.assign(code, vector)
    url = reverse("pager-detail", args=[pager.pk])
    assert "assignment" not in reader.get(url).json()
    assignment = staff.get(url).json()["assignment"]
    assert assignment["vector"] == "A TEST"
    assert assignment["vehicle"] is None
    assert assignment["ric_codes"] == [
        {"id": code.pk, "ric_code": "123", "adc_code": "456", "alias": "Test code"}
    ]
