"""Named derivations that a column map may use in place of a single source column.

A field with `derive` names one of the functions in `DERIVATIONS` and gives its arguments as
named options. Free-text expressions are never evaluated. The arithmetic derivations work on
`Decimal` values built from cell text, never on floats; the canonical builder rounds their
result once, to the currency's minor unit.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from decimal import Decimal
from types import MappingProxyType

from clvpipe.core.config import FieldSpec
from clvpipe.core.errors import ConfigError


def product(*factors: Decimal) -> Decimal:
    """Multiply the factors, for example deal price times quantity.

    Basis: Section 4.2; SD-5; SD-11.
    """
    result = Decimal(1)
    for factor in factors:
        result *= factor
    return result


def difference(minuend: Decimal, subtrahend: Decimal) -> Decimal:
    """Subtract the second value from the first.

    Basis: Section 4.2; SD-5; SD-11.
    """
    return minuend - subtrahend


def total(*terms: Decimal) -> Decimal:
    """Add the terms; a column map names this derivation `sum`.

    Basis: Section 4.2; SD-5; SD-11.
    """
    result = Decimal(0)
    for term in terms:
        result += term
    return result


def invoice_prefix_status(value: str, prefix: str) -> str:
    """Return the raw status `cancelled` for an invoice that starts with `prefix`, else `completed`.

    Online Retail II marks a cancellation by a `C` at the start of the invoice number.

    Basis: Section 4.2; D1.2; SD-5.
    """
    return "cancelled" if value.startswith(prefix) else "completed"


def constant(value: object) -> object:
    """Return the same value for every row.

    Basis: Section 4.2; SD-5.
    """
    return value


DERIVATIONS: Mapping[str, Callable[..., object]] = MappingProxyType(
    {
        "product": product,
        "difference": difference,
        "sum": total,
        "invoice_prefix_status": invoice_prefix_status,
        "constant": constant,
    }
)

DECIMAL_DERIVATIONS = frozenset({"product", "difference", "sum"})

_OPTIONS = {
    "product": ("sources",),
    "difference": ("minuend", "subtrahend"),
    "sum": ("sources",),
    "invoice_prefix_status": ("source", "prefix"),
    "constant": ("value",),
}


def inputs(field: str, spec: FieldSpec, map_name: str) -> tuple[str, ...]:
    """Return the source headers that a field reads, in argument order.

    A plain field reads its `source`. A derivation must be one of `DERIVATIONS` and must
    carry every option it needs; otherwise the column map is refused.

    Basis: Section 4.2; SD-5; SD-19; SD-47.
    """
    if spec.derive is None:
        return (str(spec.source),)
    shown = f"config/column_maps/{map_name}.yaml"
    if spec.derive not in DERIVATIONS:
        raise ConfigError(
            shown, f"fields.{field}.derive", f"{spec.derive} is not a named derivation (SD-5)"
        )
    for option in _OPTIONS[spec.derive]:
        if getattr(spec, option) in (None, ()):
            raise ConfigError(
                shown, f"fields.{field}.{option}", f"is required by the {spec.derive} derivation"
            )
    if spec.derive in ("product", "sum"):
        return tuple(spec.sources or ())
    if spec.derive == "difference":
        return (str(spec.minuend), str(spec.subtrahend))
    if spec.derive == "invoice_prefix_status":
        return (str(spec.source),)
    return ()


def compute(spec: FieldSpec, values: Sequence[object]) -> object:
    """Apply the field's derivation to its parsed input values, given in `inputs` order.

    Basis: Section 4.2; SD-5.
    """
    function = DERIVATIONS[str(spec.derive)]
    if spec.derive in ("product", "sum"):
        return function(*values)
    if spec.derive == "difference":
        return function(values[0], values[1])
    if spec.derive == "invoice_prefix_status":
        return function(values[0], str(spec.prefix))
    return function(spec.value)
