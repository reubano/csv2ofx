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


def test_empty_new_columns_do_not_hide_legacy_values():
    row = {
        "Booking Date": "",
        "Date": "2024-11-02",
        "Payee": "",
        "Partner Name": "Bookshop",
        "Payment reference": "",
        "Payment Reference": "Receipt",
    }
    assert mapping["date"](row) == "2024-11-02"
    assert mapping["payee"](row) == "Bookshop"
    assert mapping["notes"](row) == "Receipt"

    row.update({
        "Booking Date": "2024-11-03",
        "Payee": "Shop",
        "Payment reference": "Order",
    })
    assert mapping["date"](row) == "2024-11-03"
    assert mapping["payee"](row) == "Shop"
    assert mapping["notes"](row) == "Order"
