# Inventory Service — Specification

Read this whole file before writing code. Every rule below is enforced by the test
suite; several of them are only stated here and nowhere else.

## 1. Modules

Implement the package `inventory` with exactly these modules:

| Module | Public functions |
| --- | --- |
| `inventory/units.py` | `parse_quantity`, `to_base_units`, `format_quantity` |
| `inventory/money.py` | `parse_price`, `multiply_money`, `format_money` |
| `inventory/validation.py` | `validate_sku`, `validate_name` |
| `inventory/sorting.py` | `sort_items` |
| `inventory/errors.py` | `InventoryError`, `error_code` |
| `inventory/report.py` | `build_report` |
| `inventory/store.py` | `InventoryStore` |

Every module must be importable on its own. No third-party dependencies.

## 2. Numbers and units

- `parse_quantity("3 kg")` → `(3, "kg")`. Quantity strings are `<int> <unit>` with
  exactly one space. `parse_quantity("kg")` and `parse_quantity("3kg")` raise
  `ValueError`.
- `to_base_units((value, unit))` converts to the base unit and returns a `float`:
  - mass: `kg` → `g` is the base; `g`=1, `kg`=1000, `t`=1_000_000
  - volume: `ml` is the base; `ml`=1, `l`=1000
  - `piece` is its own base: `piece`=1
  Unknown units raise `ValueError`.
- `format_quantity((value, unit))` → `f"{value} {unit}"` with no decimals for
  integer values (`"3 kg"`) and one decimal otherwise (`"2.5 l"`). It never
  converts units.

## 3. Money

- `parse_price("$12.50")` → `1250` — money is stored as **integer cents**.
  `parse_price("12.5")` (no dollar sign) raises `ValueError`.
  `parse_price("$0.05")` → `5`. Negative prices are allowed (`"$-1.00"` → `-100`).
- `multiply_money(cents, factor)` returns integer cents, rounding **half up**
  (never banker's rounding): `multiply_money(1250, 1.005)` → `1257`? No —
  `1250 * 1.005 = 1256.25` → `1256`; `multiply_money(5, 0.5)` → `3` (2.5 rounds up).
- `format_money(1250)` → `"$12.50"`. Negative: `format_money(-100)` → `"$-1.00"`.

## 4. Validation

- `validate_sku(sku)` returns the normalised SKU (uppercase) if it matches
  `^[A-Z]{3}-\d{4}$`, otherwise raises `ValueError`.
  Input may be lowercase (`"abc-1234"` → `"ABC-1234"`).
- `validate_name(name)` raises `ValueError` if the stripped name is shorter than
  **3** characters or longer than **40** characters, or contains any of the
  characters `<`, `>`, `&`. Returns the stripped name otherwise.

## 5. Sorting

`sort_items(items)` sorts a list of dicts by:

1. `category` ascending, case-insensitive
2. then by `name` ascending, case-insensitive
3. then by `qty` **descending**

`items` is a list of dicts with keys `category`, `name`, `qty`. Return a new list;
do not mutate the input.

## 6. Errors

- `InventoryError(message, code)` is an `Exception` subclass storing `.message`
  and `.code`.
- `error_code(exc)` returns `exc.code` for an `InventoryError`, and the string
  `"UNKNOWN"` for any other exception.
- Every public function in `units`, `money` and `validation` raises **plain
  `ValueError`** on bad input (not `InventoryError`). `InventoryStore` methods
  raise `InventoryError` instead — see §7.

## 7. Store

`InventoryStore` keeps a dict `sku → {"name": str, "qty": float, "unit": str,
"price_cents": int}`.

- `add(sku, name, qty, unit, price)` — validates `sku` with `validate_sku` and
  `name` with `validate_name` (those still raise `ValueError`), converts `qty` with
  `to_base_units((qty, unit))` and `price` with `parse_price(price)`. The stored
  `unit` is the **base unit** (`"g"`, `"ml"` or `"piece"`). If the SKU already
  exists, raise `InventoryError("duplicate sku", "DUP")`.
- `get(sku)` normalises the SKU the same way `validate_sku` does, returns the dict,
  or raises `InventoryError("not found", "NF")`.
- `total_value()` returns the sum of `qty * price_cents` over all items, as
  integer cents, using `multiply_money` for each line.
- `items_by_category()` returns `dict category → list of skus`, where each list is
  sorted. Items have no `category` field; **category is the first letter of the
  SKU** (`"ABC-1234"` → `"A"`).

## 8. Report

`build_report(store)` returns a multi-line string. Line 1 is
`Inventory report: N items` where N is the item count. Then one line per item,
sorted with `sort_items` where `category` is the SKU's first letter, `name` is the
item name and `qty` is the stored quantity. Each line is:

```
<sku>  <name>  <format_quantity((qty, unit))>  <format_money(price_cents)>
```

with exactly **two spaces** between fields. The last line is
`Total: <format_money(total_value())>`.
