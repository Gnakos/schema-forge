# schema-forge

Writes schema.org JSON-LD from a YAML file, and warns about the mistakes people
actually make while filling one in - a relative image path, a price with a currency
symbol stuck to it, opening hours in 12-hour time, Friday listed twice.

```
schema-forge villa.yaml --tag > villa-schema.html
```

## Why

Structured data is easy to write and easy to get subtly wrong, and the feedback loop
runs through Google's Rich Results Test, which tells you about syntax but not about a
`priceCurrency` of `"euro"`. Keeping the source as YAML means a client can edit their
own opening hours, and the broken ones get caught before the markup ships.

## Install

```
pip install schema-forge
```

Or from a clone: `pip install -e .`

## Usage

```yaml
# villa.yaml
type: hotel
name: Villa Verdemar
url: https://example.com/
phone: "+44 20 7946 0100"
stars: 4
checkin: "15:00"
checkout: "11:00"

address:
  street: Harbour Road 12
  city: Porto Verde
  postcode: PV1 2AB
  country: GB
  lat: 51.5010
  lon: -0.1420

amenities: [Private pool, Air conditioning, Free parking]

hours:
  mon-sun: "08:00-22:00"
```

```
schema-forge villa.yaml
```

```json
{
  "@context": "https://schema.org",
  "@type": "Hotel",
  "name": "Villa Verdemar",
  "telephone": "+44 20 7946 0100",
  "address": {
    "@type": "PostalAddress",
    "streetAddress": "Harbour Road 12",
    "addressLocality": "Porto Verde",
    "postalCode": "PV1 2AB",
    "addressCountry": "GB"
  },
  "geo": { "@type": "GeoCoordinates", "latitude": 51.501, "longitude": -0.142 },
  "starRating": { "@type": "Rating", "ratingValue": 4 },
  "openingHoursSpecification": [ ... ]
}
```

| Option | |
| --- | --- |
| `-o, --out <file>` | Write to a file instead of stdout |
| `--tag` | Wrap in a `<script type="application/ld+json">` tag |
| `--compact` | No indentation |
| `--strict` | Exit 1 if there are warnings |
| `--quiet` | Don't print warnings |

Pass `-` as the source to read YAML from stdin.

## Types

`localbusiness`, `hotel`, `product`, `faq`, `breadcrumbs`, `article`.

`business_type` narrows the schema.org type without changing the shape of the input,
so a restaurant is a `localbusiness` entry with `business_type: Restaurant`.

## Several nodes in one file

One page usually needs more than one node. A `schemas:` list puts them all in a single
`@graph`, which is one script tag instead of three:

```yaml
schemas:
  - type: breadcrumbs
    trail:
      - { name: Home, url: https://example.com/ }
      - { name: Cars, url: https://example.com/cars/ }

  - type: product
    name: Fiat Panda 1.2
    offer: { price: 35, currency: EUR, url: https://example.com/cars/panda/ }

  - type: faq
    questions:
      - q: Is the car delivered to the airport?
        a: Yes, delivery to the airport and the port is included at no extra cost.
```

## Opening hours

Either form works:

```yaml
hours:
  mon-fri: "09:00-17:00"
  sat: "10:00-14:00"
  sun: closed
```

```yaml
hours:
  - mon-fri 09:00-17:00
  - sat 10:00-14:00
```

Ranges wrap around the week, so `sat-mon` means Saturday, Sunday, Monday. `closed`
drops the day rather than emitting a zero-length range.

## What the checks cover

They are not schema.org validation - that is the Rich Results Test's job. They cover
the recurring human errors:

- URLs and image paths that are not absolute
- Phone numbers that aren't
- Times that are not `HH:MM`, dates that are not ISO
- A price with a currency symbol in it, or a currency that is not a 3-letter code
- A local business with no city or no phone number
- A `Product` with no offer
- The same weekday in two opening-hours entries
- FAQ answers short enough to be useless

Warnings go to stderr, so `schema-forge x.yaml > out.json` keeps them out of the
output. `--strict` turns them into a non-zero exit for CI.

## Empty values

Keys with no value are left out rather than emitted as `null`. `false` and `0` are
kept, since `petsAllowed: false` is an answer and not a missing field.

## Tests

```
pip install -e ".[dev]"
pytest
```

## License

MIT
