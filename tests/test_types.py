import pytest

from schema_forge.types import (
    SchemaError,
    _expand_days,
    build,
    faq_page,
    local_business,
    opening_hours,
    product,
)


def test_local_business_prunes_absent_fields():
    node = local_business({"name": "Harbour Car Hire", "address": {"city": "Porto Verde"}})

    assert node["@type"] == "LocalBusiness"
    assert node["name"] == "Harbour Car Hire"
    assert node["address"]["addressLocality"] == "Porto Verde"
    assert "telephone" not in node
    assert "geo" not in node


def test_business_type_can_be_overridden():
    node = local_business({"name": "Taverna", "business_type": "Restaurant"})
    assert node["@type"] == "Restaurant"


def test_name_is_required():
    with pytest.raises(SchemaError, match="needs name"):
        local_business({"address": {"city": "Porto Verde"}})


def test_postcode_becomes_a_string():
    node = local_business({"name": "X", "address": {"postcode": 29100}})
    assert node["address"]["postalCode"] == "29100"


def test_geo_needs_both_coordinates():
    with_both = local_business({"name": "X", "address": {"lat": 37.78, "lon": 20.89}})
    with_one = local_business({"name": "X", "address": {"lat": 37.78}})

    assert with_both["geo"]["latitude"] == 37.78
    assert "geo" not in with_one


def test_hotel_keeps_pets_allowed_false():
    # False is a real answer, not a missing value.
    node = build("hotel", {"name": "Villa", "pets_allowed": False})
    assert node["petsAllowed"] is False


def test_hotel_amenities_become_feature_specifications():
    node = build("hotel", {"name": "Villa", "amenities": ["Pool", "Wi-Fi"]})

    assert node["@type"] == "Hotel"
    assert [a["name"] for a in node["amenityFeature"]] == ["Pool", "Wi-Fi"]


def test_day_ranges_expand():
    assert _expand_days("mon-fri") == [
        "Monday", "Tuesday", "Wednesday", "Thursday", "Friday",
    ]
    assert _expand_days("sat,sun") == ["Saturday", "Sunday"]
    assert _expand_days("mon") == ["Monday"]


def test_day_range_wraps_around_the_week():
    assert _expand_days("sat-mon") == ["Saturday", "Sunday", "Monday"]


def test_unknown_days_are_dropped():
    assert _expand_days("funday") == []
    assert _expand_days("mon,funday") == ["Monday"]


def test_opening_hours_from_a_mapping():
    specs = opening_hours({"mon-fri": "09:00-17:00", "sat": "10:00-14:00", "sun": "closed"})

    assert len(specs) == 2
    assert specs[0]["opens"] == "09:00"
    assert specs[0]["closes"] == "17:00"
    assert len(specs[0]["dayOfWeek"]) == 5
    assert specs[1]["dayOfWeek"] == ["Saturday"]


def test_opening_hours_from_a_list():
    specs = opening_hours(["mon-fri 09:00-17:00"])
    assert specs[0]["dayOfWeek"][0] == "Monday"


def test_opening_hours_ignores_junk():
    assert opening_hours({"mon": "all day"}) == []
    assert opening_hours(None) == []


def test_product_offer_is_built_from_price_and_currency():
    node = product({
        "name": "Fiat Panda",
        "offer": {"price": 35, "currency": "EUR", "url": "https://example.com/p"},
    })

    assert node["offers"]["price"] == "35"
    assert node["offers"]["priceCurrency"] == "EUR"
    assert node["offers"]["availability"] == "https://schema.org/InStock"


def test_product_offer_requires_a_currency():
    with pytest.raises(SchemaError, match="currency"):
        product({"name": "X", "offer": {"price": 10}})


def test_product_without_an_offer_is_still_valid():
    node = product({"name": "X"})
    assert "offers" not in node


def test_faq_accepts_both_key_styles():
    node = faq_page({
        "questions": [
            {"q": "Is parking free?", "a": "Yes, in front of the building."},
            {"question": "Do you deliver?", "answer": "Within the island, yes."},
        ]
    })

    assert node["@type"] == "FAQPage"
    assert len(node["mainEntity"]) == 2
    assert node["mainEntity"][0]["acceptedAnswer"]["text"].startswith("Yes")


def test_faq_needs_question_and_answer():
    with pytest.raises(SchemaError):
        faq_page({"questions": [{"q": "Only a question"}]})

    with pytest.raises(SchemaError, match="at least one"):
        faq_page({"questions": []})


def test_breadcrumbs_are_numbered_from_one():
    node = build("breadcrumbs", {
        "trail": [
            {"name": "Home", "url": "https://example.com/"},
            {"name": "Cars", "url": "https://example.com/cars/"},
        ]
    })

    positions = [item["position"] for item in node["itemListElement"]]
    assert positions == [1, 2]


def test_article_falls_back_to_published_for_modified():
    node = build("article", {"headline": "Title", "published": "2026-06-01"})
    assert node["dateModified"] == "2026-06-01"


def test_unknown_type_lists_the_known_ones():
    with pytest.raises(SchemaError, match="unknown type"):
        build("casserole", {"name": "X"})


def test_type_name_is_forgiving():
    assert build("LocalBusiness", {"name": "X"})["@type"] == "LocalBusiness"
    assert build("local-business", {"name": "X"})["@type"] == "LocalBusiness"
    assert build("local_business", {"name": "X"})["@type"] == "LocalBusiness"
