# Cartridge Schema (`pke-cartridge-v1`)

Any developer can add a new PKE-01 category cartridge by adding a JSON file to `cartridges/`.

Required fields:
- `schema`: `"pke-cartridge-v1"`
- `id`: short lowercase slug (e.g. `"recipe_howto"`)
- `name`: plain human display name (zero jargon)
- `tagline`: one plain sentence explaining what the cartridge looks for
- `never_labels_outlets`: `true` (hard invariant)
- `lights`: array of 3 to 5 plain-English check-lights (`id`, `label`, `what_it_checks`)
- `sample_cards`: array of at least 2 concrete everyday examples (`card_id`, `text`, `band` in `0..3`, `summary`, `lights_on`)
