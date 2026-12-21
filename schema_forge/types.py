"""Builders that turn plain dicts into schema.org JSON-LD.

Each builder takes the source mapping and returns the node. Keys that are absent
are left out rather than emitted as null - a null in JSON-LD is worse than a
missing property, since consumers have to special-case it.
"""

from __future__ import annotations

from typing import Any

DAY_NAMES = {
    "mon": "Monday",
    "tue": "Tuesday",
    "wed": "Wednesday",
    "thu": "Thursday",
    "fri": "Friday",
    "sat": "Saturday",
    "sun": "Sunday",
}


class SchemaError(ValueError):
    """Raised when the source data cannot produce a valid node."""


def _prune(node: dict[str, Any]) -> dict[str, Any]:
    """Drop empty values, recursively, keeping False and 0."""
    cleaned: dict[str, Any] = {}

    for key, value in node.items():
        if isinstance(value, dict):
            value = _prune(value)
        elif isinstance(value, list):
            value = [_prune(v) if isinstance(v, dict) else v for v in value]
            value = [v for v in value if v not in (None, "", {}, [])]

        if value in (None, "", {}, []):
            continue

        cleaned[key] = value

    return cleaned


def _require(data: dict, keys: list[str], kind: str) -> None:
    missing = [key for key in keys if not data.get(key)]
    if missing:
        raise SchemaError(f"{kind} needs {', '.join(missing)}")


def postal_address(data: dict) -> dict:
    return {
        "@type": "PostalAddress",
        "streetAddress": data.get("street"),
        "addressLocality": data.get("city"),
        "addressRegion": data.get("region"),
        "postalCode": str(data["postcode"]) if data.get("postcode") else None,
        "addressCountry": data.get("country"),
    }


def geo(data: dict) -> dict | None:
    lat, lon = data.get("lat"), data.get("lon")
    if lat is None or lon is None:
        return None

    return {"@type": "GeoCoordinates", "latitude": float(lat), "longitude": float(lon)}


def opening_hours(hours: Any) -> list[dict]:
    """Accepts either a list of strings or a mapping of days to ranges.

    mon-fri: "09:00-17:00"      ->  one specification for five days
    sat: "10:00-14:00"
    """
    if not hours:
        return []

    if isinstance(hours, list):
        return [spec for spec in (_hours_from_string(h) for h in hours) if spec]

    out = []
    for days, value in hours.items():
        if not value or str(value).lower() in {"closed", "none"}:
            continue
        spec = _hours_from_string(f"{days} {value}")
        if spec:
            out.append(spec)

    return out


def _hours_from_string(value: str) -> dict | None:
    parts = str(value).strip().split()
    if len(parts) != 2:
        return None

    days_part, time_part = parts
    if "-" not in time_part:
        return None

    opens, closes = time_part.split("-", 1)
    days = _expand_days(days_part)
    if not days:
        return None

    return {
        "@type": "OpeningHoursSpecification",
        "dayOfWeek": days,
        "opens": opens.strip(),
        "closes": closes.strip(),
    }


def _expand_days(value: str) -> list[str]:
    order = list(DAY_NAMES)
    out: list[str] = []

    for chunk in value.lower().replace(" ", "").split(","):
        if "-" in chunk:
            start, end = chunk.split("-", 1)
            if start not in DAY_NAMES or end not in DAY_NAMES:
                continue
            i, j = order.index(start), order.index(end)
            span = order[i : j + 1] if i <= j else order[i:] + order[: j + 1]
            out.extend(DAY_NAMES[day] for day in span)
        elif chunk in DAY_NAMES:
            out.append(DAY_NAMES[chunk])

    # Preserve order, drop repeats.
    return list(dict.fromkeys(out))


def local_business(data: dict) -> dict:
    _require(data, ["name"], "LocalBusiness")

    node = {
        "@type": data.get("business_type", "LocalBusiness"),
        "name": data.get("name"),
        "description": data.get("description"),
        "url": data.get("url"),
        "telephone": data.get("phone"),
        "email": data.get("email"),
        "image": data.get("image"),
        "priceRange": data.get("price_range"),
        "address": postal_address(data.get("address", {})),
        "geo": geo(data.get("address", {})),
        "openingHoursSpecification": opening_hours(data.get("hours")),
        "sameAs": data.get("same_as"),
    }

    return _prune(node)


def hotel(data: dict) -> dict:
    node = local_business(data)
    node["@type"] = data.get("business_type", "Hotel")

    extras = {
        "starRating": {"@type": "Rating", "ratingValue": data["stars"]} if data.get("stars") else None,
        "numberOfRooms": data.get("rooms"),
        "checkinTime": data.get("checkin"),
        "checkoutTime": data.get("checkout"),
        "petsAllowed": data.get("pets_allowed"),
        "amenityFeature": [
            {"@type": "LocationFeatureSpecification", "name": name, "value": True}
            for name in data.get("amenities", [])
        ],
    }

    node.update(_prune(extras))
    return node


def product(data: dict) -> dict:
    _require(data, ["name"], "Product")

    offer = data.get("offer") or {}
    node = {
        "@type": "Product",
        "name": data.get("name"),
        "description": data.get("description"),
        "image": data.get("image"),
        "sku": str(data["sku"]) if data.get("sku") else None,
        "brand": {"@type": "Brand", "name": data["brand"]} if data.get("brand") else None,
    }

    if offer:
        _require(offer, ["price", "currency"], "Product offer")
        node["offers"] = {
            "@type": "Offer",
            "price": str(offer["price"]),
            "priceCurrency": offer["currency"],
            "availability": "https://schema.org/" + offer.get("availability", "InStock"),
            "url": offer.get("url") or data.get("url"),
            "priceValidUntil": offer.get("valid_until"),
        }

    return _prune(node)


def faq_page(data: dict) -> dict:
    items = data.get("questions") or []
    if not items:
        raise SchemaError("FAQPage needs at least one question")

    entities = []
    for item in items:
        question = item.get("q") or item.get("question")
        answer = item.get("a") or item.get("answer")
        if not question or not answer:
            raise SchemaError("every FAQ entry needs both a question and an answer")

        entities.append({
            "@type": "Question",
            "name": question,
            "acceptedAnswer": {"@type": "Answer", "text": answer},
        })

    return {"@type": "FAQPage", "mainEntity": entities}


def breadcrumbs(data: dict) -> dict:
    trail = data.get("trail") or []
    if not trail:
        raise SchemaError("BreadcrumbList needs a trail")

    return {
        "@type": "BreadcrumbList",
        "itemListElement": [
            _prune({
                "@type": "ListItem",
                "position": i,
                "name": step.get("name"),
                "item": step.get("url"),
            })
            for i, step in enumerate(trail, start=1)
        ],
    }


def article(data: dict) -> dict:
    _require(data, ["headline"], "Article")

    node = {
        "@type": data.get("business_type", "Article"),
        "headline": data.get("headline"),
        "description": data.get("description"),
        "image": data.get("image"),
        "datePublished": data.get("published"),
        "dateModified": data.get("modified") or data.get("published"),
        "author": {"@type": "Person", "name": data["author"]} if data.get("author") else None,
        "publisher": (
            {"@type": "Organization", "name": data["publisher"]} if data.get("publisher") else None
        ),
        "mainEntityOfPage": data.get("url"),
    }

    return _prune(node)


BUILDERS = {
    "localbusiness": local_business,
    "hotel": hotel,
    "product": product,
    "faq": faq_page,
    "breadcrumbs": breadcrumbs,
    "article": article,
}


def build(kind: str, data: dict) -> dict:
    try:
        builder = BUILDERS[kind.lower().replace("-", "").replace("_", "")]
    except KeyError:
        known = ", ".join(sorted(BUILDERS))
        raise SchemaError(f"unknown type '{kind}' - try one of: {known}") from None

    return builder(data)
