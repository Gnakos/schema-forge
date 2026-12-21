from schema_forge.check import check
from schema_forge.types import build


def warnings_for(node):
    return " | ".join(check(node))


def test_relative_urls_are_flagged():
    node = build("localbusiness", {
        "name": "X",
        "url": "/about",
        "image": "img/logo.png",
        "address": {"city": "Porto Verde"},
        "phone": "+44 20 7946 0100",
    })

    text = warnings_for(node)
    assert "absolute URL" in text
    assert "/about" in text
    assert "img/logo.png" in text


def test_a_clean_business_produces_no_warnings():
    node = build("localbusiness", {
        "name": "Harbour Car Hire",
        "url": "https://example.com/",
        "phone": "+44 20 7946 0100",
        "address": {"city": "Porto Verde", "country": "GB"},
    })

    assert check(node) == []


def test_missing_city_and_phone_are_called_out():
    node = build("localbusiness", {"name": "X"})
    text = warnings_for(node)

    assert "city" in text
    assert "telephone" in text


def test_a_price_with_a_currency_symbol_is_rejected():
    node = build("product", {
        "name": "X",
        "url": "https://example.com/x",
        "offer": {"price": "35 EUR", "currency": "EUR", "url": "https://example.com/x"},
    })

    assert "digits only" in warnings_for(node)


def test_currency_must_be_a_three_letter_code():
    node = build("product", {
        "name": "X",
        "offer": {"price": 35, "currency": "euro", "url": "https://example.com/x"},
    })

    assert "3-letter code" in warnings_for(node)


def test_a_product_without_an_offer_is_warned_about():
    assert "offers" in warnings_for(build("product", {"name": "X"}))


def test_twelve_hour_times_are_flagged():
    node = build("hotel", {
        "name": "Villa",
        "checkin": "3pm",
        "phone": "+44 20 7946 0100",
        "address": {"city": "Porto Verde"},
    })

    assert "24-hour" in warnings_for(node)


def test_non_iso_dates_are_flagged():
    node = build("article", {
        "headline": "X",
        "published": "01/06/2026",
        "url": "https://example.com/a",
    })

    assert "YYYY-MM-DD" in warnings_for(node)


def test_a_day_listed_twice_is_reported():
    node = build("localbusiness", {
        "name": "X",
        "phone": "+44 20 7946 0100",
        "address": {"city": "Porto Verde"},
        "hours": ["mon-fri 09:00-17:00", "fri 18:00-22:00"],
    })

    assert "Friday appears more than once" in warnings_for(node)


def test_very_short_faq_answers_are_reported():
    node = build("faq", {"questions": [{"q": "Open?", "a": "Yes."}]})
    assert "very short" in warnings_for(node)


def test_odd_phone_numbers_are_flagged():
    node = build("localbusiness", {
        "name": "X",
        "phone": "call us",
        "address": {"city": "Porto Verde"},
    })

    assert "phone number" in warnings_for(node)
