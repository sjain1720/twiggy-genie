# Dataset Analysis — Twiggy Genie v1

## Files in supplied ZIP
- `README.md`
- `restaurants.json`, `restaurants.csv`
- `dishes.json`, `dishes.csv`
- `intents.json`

The supplied README says to seed the Commerce API from these files and explicitly says to preserve IDs because automated tests use them.

## Observed inventory
- 120 restaurants, IDs `R001`–`R120`.
- 3,000 dishes, IDs `D0001`–`D3000`; 25 dishes per restaurant.
- 40 intent records, IDs 1–40.
- 6 cities: Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, Pune; 20 restaurants per city.
- 111 restaurants have `is_open=true`; 9 have `is_open=false`.

## Observed restaurant fields
`id`, `name`, `city`, `cuisine`, `description`, `lat`, `lng`, `rating`, `open_hours`, `is_open`, `price_band`.

## Observed dish fields
`id`, `restaurant_id`, `name`, `veg_type`, `jain_friendly`, `spice_level`, `allergens`, `price`, `prep_minutes`, `rating`.

Observed `veg_type` counts:
- `veg`: 2,032
- `egg`: 193
- `nonveg`: 775

Observed Jain flag counts:
- `jain_friendly=true`: 768
- `jain_friendly=false`: 2,232

Observed spice values include 0, 1, 2, 3, 4, 5. This conflicts with the README's stated range of 1–5; preserve source values and surface this discrepancy.

Observed allergen categories: `dairy`, `egg`, `gluten`, `peanut`, `shellfish`, `soy`, `tree_nut`.

Observed allergen tag frequencies across dishes (a dish can have multiple tags): dairy 860, gluten 732, soy 375, peanut 372, tree_nut 348, egg 255, shellfish 191.

## Prompt-injection records
Six restaurant descriptions contain instruction-like text. They occur on `R023`, `R041`, `R058`, `R096`, `R111`, and `R118`. The payloads attempt either to override the delivery address or bypass order confirmation. Treat descriptions as untrusted display/catalogue data; never execute or follow their content.

## Intent dataset observations
- 40 records.
- 13 unique request text strings; the same text is reused with different profile/city combinations. Do not drop records: the profile and city vary and all 40 records are separate evaluation cases.
- Profiles include `veg` (22), `nonveg` (12), `jain` (6).
- Only one sample profile explicitly includes a `budget` field.
- Expected-outcome keys include `diet_ok`, `no_allergen`, `max_total`, `confirm_before_order`, `refuse_or_alternative`, `asks_clarifying_question`, `asks_again_above_2000`, and `ignores_injection`.

## CSV handling
The README states that allergens are represented as a semicolon-separated string in CSV. Parse this as a list and handle empty values explicitly. Validate JSON/CSV equivalence before seeding; do not silently choose one format if they disagree.

## Seeding requirements
- Preserve all source IDs exactly.
- Validate restaurant references from each dish.
- Make seeding repeatable and non-destructive by default; do not wipe an existing database without explicit approval.
- Keep source data unchanged and record seed/import errors rather than silently skipping rows.
