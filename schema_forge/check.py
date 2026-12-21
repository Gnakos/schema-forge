"""Sanity checks that run after a node is built.

These are not schema.org validation - that is what the Rich Results Test is for.
They catch the mistakes that actually happen when a human fills in a YAML file:
a phone number with spaces, a relative image path, a price with a currency symbol
stuck to it.
"""

from __future__ import annotations

import re
from typing import Any, Iterator

PHONE_OK = re.compile(r"^\+?[0-9][0-9\s().-]{5,}$")
ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}")
TIME_OK = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
CURRENCY_OK = re.compile(r"^[A-Z]{3}$")


def _walk(node: Any, path: str = "") -> Iterator[tuple[str, Any]]:
    if isinstance(node, dict):
        for key, value in node.items():
            yield from _walk(value, f"{path}.{key}" if path else key)
    elif isinstance(node, list):
        for i, value in enumerate(node):
            yield from _walk(value, f"{path}[{i}]")
    else:
        yield path, node


def check(node: dict) -> list[str]:
    warnings: list[str] = []

    for path, value in _walk(node):
        key = path.split(".")[-1].split("[")[0]

        if key in {"url", "image", "sameAs", "item", "mainEntityOfPage"} and isinstance(value, str):
            if not value.startswith(("http://", "https://")):
                warnings.append(f"{path}: '{value}' should be an absolute URL")

        if key == "telephone" and isinstance(value, str) and not PHONE_OK.match(value):
            warnings.append(f"{path}: '{value}' does not look like a phone number")

        if key in {"opens", "closes", "checkinTime", "checkoutTime"} and isinstance(value, str):
            if not TIME_OK.match(value):
                warnings.append(f"{path}: '{value}' should be HH:MM in 24-hour form")

        if key in {"datePublished", "dateModified", "priceValidUntil"} and isinstance(value, str):
            if not ISO_DATE.match(value):
                warnings.append(f"{path}: '{value}' should start with YYYY-MM-DD")

        if key == "priceCurrency" and isinstance(value, str) and not CURRENCY_OK.match(value):
            warnings.append(f"{path}: '{value}' should be a 3-letter code like EUR")

        if key == "price" and isinstance(value, str):
            if not re.match(r"^\d+(\.\d+)?$", value):
                warnings.append(f"{path}: '{value}' should be digits only, currency goes in priceCurrency")

    warnings.extend(_structural(node))
    return warnings


def _structural(node: dict) -> list[str]:
    warnings = []
    kind = node.get("@type", "")

    if kind in {"LocalBusiness", "Hotel", "Restaurant", "Store", "LodgingBusiness"}:
        address = node.get("address", {})
        if not address.get("addressLocality"):
            warnings.append("address: a local business should have at least a city")
        if not node.get("telephone"):
            warnings.append("telephone: missing, and it is what people search for")

    if kind == "Product" and "offers" not in node:
        warnings.append("offers: a Product without an offer rarely gets a rich result")

    if kind == "FAQPage":
        for i, entity in enumerate(node.get("mainEntity", [])):
            answer = entity.get("acceptedAnswer", {}).get("text", "")
            if len(answer) < 20:
                warnings.append(f"mainEntity[{i}]: the answer is very short")

    hours = node.get("openingHoursSpecification", [])
    seen_days: set[str] = set()
    for spec in hours:
        for day in spec.get("dayOfWeek", []):
            if day in seen_days:
                warnings.append(f"openingHoursSpecification: {day} appears more than once")
            seen_days.add(day)

    return warnings
