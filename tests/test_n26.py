from csv2ofx.mappings.n26 import mapping


def test_booking_date_layout_with_payment_reference():
    """The Partner Name export capitalizes both words of Payment Reference."""
    row = {
        "Booking Date": "2025-04-01",
        "Partner Name": "Station",
        "Payment Reference": "Ticket",
    }
    assert mapping["date"](row) == "2025-04-01"
    assert mapping["payee"](row) == "Station"
    assert mapping["notes"](row) == "Ticket"
