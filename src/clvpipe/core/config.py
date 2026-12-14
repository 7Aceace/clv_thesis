"""Dataset configuration, column maps and status maps.

A dataset config is `config/datasets/<dataset_id>.yaml`; column maps and status maps live in
`config/column_maps/` and `config/status_maps/`. The models are frozen and refuse unknown
fields, so a mistyped option is an error rather than a silent default. Validation failures
become ConfigError naming the file, the field and the first failed rule.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from datetime import date
from pathlib import Path, PurePosixPath, PureWindowsPath
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import yaml
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SerializerFunctionWrapHandler,
    ValidationError,
    field_validator,
    model_serializer,
    model_validator,
)

from clvpipe.core import paths
from clvpipe.core.errors import ConfigError

if TYPE_CHECKING:
    from pydantic_core import ErrorDetails

NAME_PATTERN = r"^[a-z][a-z0-9_]*$"
Role = Literal["local", "benchmark", "comparison", "gate", "synthetic", "benchmark_cut"]
Loader = Literal["shopee", "online_retail_ii", "pakistan", "cdnow"]
ROLES_NEEDING_FILE_HASH = frozenset({"benchmark", "comparison", "gate", "benchmark_cut"})

# Canonical fields of Section 4.3 (Table 3.4 with D1.13), in table order.
REQUIRED_FIELDS = (
    "order_id",
    "username",
    "order_timestamp",
    "order_status",
    "quantity",
    "line_net_value",
)
RECOMMENDED_FIELDS: Mapping[str, str] = MappingProxyType(
    {  # field -> the dependent that `dataset.features_disabled` lists when it is missing
        "sku_id": "replenishment_layer",
        "product_category": "category_breadth_feature",
        "returned_quantity": "return_rate_screen",
        "platform_voucher_value": "voucher_attachment_feature:platform",
        "seller_voucher_value": "voucher_attachment_feature:seller",
        "bundle_discount_value": "voucher_attachment_feature:bundle",
        "coin_cashback_value": "voucher_attachment_feature:coin",
        "card_discount_value": "voucher_attachment_feature:card",
        "delivery_province": "regional_reading",
        "order_completed_timestamp": "late_return_detection",
    }
)
CANONICAL_FIELDS = (*REQUIRED_FIELDS, *RECOMMENDED_FIELDS)
MONEY_FIELDS = frozenset(
    {
        "line_net_value",
        "platform_voucher_value",
        "seller_voucher_value",
        "bundle_discount_value",
        "coin_cashback_value",
        "card_discount_value",
    }
)


class _Frozen(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class FileSpec(_Frozen):
    """One export file or folder of a dataset.

    Basis: Section 4.1; D1.4; SD-16; SD-21.
    """

    path: str = Field(min_length=1)
    sheets: tuple[str, ...] | None = None
    declared_start: date | None = None
    declared_end: date | None = None
    sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")

    @field_validator("path")
    @classmethod
    def _relative_without_parent_steps(cls, value: str) -> str:
        """Refuse a rooted path or a `..` step, so a config path stays under CLV_DATA_DIR.

        A path is rooted when it has a drive or starts at a root in either POSIX or Windows
        form, which also covers `\\Users\\x`, a path that Windows anchors at the current drive.

        Basis: 3.2.12; SD-21.
        """
        if PurePosixPath(value).anchor or PureWindowsPath(value).anchor:
            raise ValueError("must be relative to CLV_DATA_DIR")
        if ".." in re.split(r"[\\/]", value):
            raise ValueError("must not contain a '..' step")
        return value

    @model_validator(mode="after")
    def _declared_range_in_order(self) -> FileSpec:
        """Declared ranges come in pairs and run forward; both end dates are inclusive.

        Basis: D1.4; SD-16.
        """
        if (self.declared_start is None) != (self.declared_end is None):
            raise ValueError("declared_start: declared_start and declared_end go together")
        if (
            self.declared_start is not None
            and self.declared_end is not None
            and self.declared_start > self.declared_end
        ):
            raise ValueError("declared_start: must not be after declared_end")
        return self


class BenchmarkCut(_Frozen):
    """The date range of the Online Retail II clustering benchmark cut.

    Basis: D1.16; SD-10.
    """

    start: date
    end: date

    @model_validator(mode="after")
    def _in_order(self) -> BenchmarkCut:
        if self.start > self.end:
            raise ValueError("start: must not be after end")
        return self


class DatasetConfig(_Frozen):
    """Everything that identifies a dataset and how to read it.

    Basis: Section 4.1; D1.4; D1.7; D1.9; D1.14; SD-10; SD-16; SD-20.
    """

    dataset_id: str = Field(pattern=NAME_PATTERN)
    role: Role
    loader: Loader
    source: str = Field(min_length=1)
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    minor_unit_exp: int = Field(ge=0, le=3)
    timezone: str
    coverage_basis: Literal["declared", "observed", "published"]
    files: tuple[FileSpec, ...] = Field(min_length=1)
    column_map: str | None = Field(pattern=NAME_PATTERN)
    status_map: str | None = Field(pattern=NAME_PATTERN)
    split: bool = True
    r5: bool = True
    benchmark_cut: BenchmarkCut | None = None
    seed: int = Field(default=0, ge=0)

    @field_validator("timezone")
    @classmethod
    def _known_zone(cls, value: str) -> str:
        """A source's local time zone must be a valid zoneinfo name.

        Basis: D1.14.
        """
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("is not a known time zone name") from exc
        return value

    @model_validator(mode="after")
    def _role_rules(self) -> DatasetConfig:
        """Apply the rules that depend on the role and the loader.

        A benchmark cut needs its date range and turns off both the split and R5, so its
        record counts match the published studies; any other role keeps both on and has no cut.

        Basis: Section 4.1; D1.4; D1.16; SD-10; SD-20; SD-107.
        """
        if self.loader != "cdnow":
            for name in ("column_map", "status_map"):
                if getattr(self, name) is None:
                    raise ValueError(f"{name}: may be null only for the cdnow loader")
        if self.role == "benchmark_cut":
            if self.benchmark_cut is None:
                raise ValueError("benchmark_cut: is required for role benchmark_cut")
            if self.split:
                raise ValueError("split: must be false for role benchmark_cut")
            if self.r5:
                raise ValueError("r5: must be false for role benchmark_cut")
        else:
            if not self.split:
                raise ValueError("split: false is allowed only for role benchmark_cut")
            if not self.r5:
                raise ValueError("r5: false is allowed only for role benchmark_cut")
            if self.benchmark_cut is not None:
                raise ValueError("benchmark_cut: is allowed only for role benchmark_cut")
        if self.role == "local" and self.coverage_basis != "declared":
            raise ValueError("coverage_basis: must be declared for role local")
        for index, spec in enumerate(self.files):
            if self.role in ROLES_NEEDING_FILE_HASH and spec.sha256 is None:
                raise ValueError(f"files.{index}.sha256: is required for role {self.role}")
            if self.role == "local" and spec.declared_start is None:
                raise ValueError(
                    f"files.{index}.declared_start: declared_start and declared_end"
                    " are required for role local"
                )
        return self


class FieldSpec(_Frozen):
    """How one canonical field is read from an export.

    A derivation name stays plain text here; Stage 1 checks it against its derivations.
    `empty` lists marker texts, such as a spreadsheet's `#N/A`, that stand for an empty cell;
    the column map allows it on the username only, so R1 removes a row that names no customer.

    Basis: Section 4.2; SD-5; SD-11; SD-12; SD-19; SD-104.
    """

    source: str | None = None
    sources: tuple[str, ...] | None = None
    derive: str | None = Field(default=None, pattern=NAME_PATTERN)
    level: Literal["line", "order"] | None = None
    format: str | None = None
    thousands: str | None = None
    negate: bool = False
    prefix: str | None = None
    minuend: str | None = None
    subtrahend: str | None = None
    value: str | int | None = None
    empty: tuple[str, ...] | None = Field(default=None, min_length=1)

    @model_validator(mode="after")
    def _has_a_source(self) -> FieldSpec:
        if self.derive is None and self.source is None:
            raise ValueError("source: a field without derive needs source")
        if self.derive is None and self.sources is not None:
            raise ValueError("sources: is allowed only with derive")
        return self

    @model_validator(mode="after")
    def _empty_markers_are_written_plainly(self) -> FieldSpec:
        """Each text of `empty` is compared with a trimmed cell, so it is written trimmed.

        Basis: SD-12; SD-104.
        """
        for marker in self.empty or ():
            if not marker.strip():
                raise ValueError("empty: a marker must not be blank")
            if marker != marker.strip():
                raise ValueError("empty: a marker is written without spaces around it")
        return self

    @model_serializer(mode="wrap")
    def _without_unset_empty(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        """Leave `empty` out of the dump when a map does not set it.

        The resolved config hashes the dump (SD-23), so a map without the option keeps the
        configuration hash it had before the option existed.

        Basis: 3.2.11; SD-23; SD-104.
        """
        data = handler(self)
        if self.empty is None:
            data.pop("empty", None)
        return data


_PERSONAL_HEADER_WORDS = frozenset(
    {
        "receiver",
        "recipient",
        "phone",
        "telephone",
        "mobile",
        "email",
        "mail",
        "address",
        "contact",
        "username",
        "fullname",
        "firstname",
        "lastname",
        "surname",
        "nickname",
        "buyername",
        "customername",
        "remark",
        "remarks",
        "note",
        "notes",
        "message",
        "comment",
        "comments",
    }
)
_PERSON_WORDS = frozenset(
    {
        "buyer",
        "customer",
        "client",
        "shopper",
        "consignee",
        "member",
        "person",
        "user",
        "account",
        "full",
        "first",
        "middle",
        "last",
        "given",
        "family",
    }
)


def _is_personal_header(words: set[str]) -> bool:
    """Whether header words mark a column of a person's details or of a buyer's free text.

    A header is personal when one of its words is in `_PERSONAL_HEADER_WORDS`, when `name` is its
    only word, or when `name` stands beside a word of `_PERSON_WORDS`, as in `Customer Name` or
    `Buyer Name`. `name` beside any other word, as in `Product Name`, `Variation Name` or
    `category_name_1`, names a product attribute and is not personal; `buyer` without `name`, as
    in `Buyer Paid Shipping Fee`, is not personal either.

    Basis: 3.3.1; D1.10; SD-46; SD-67.
    """
    if words & _PERSONAL_HEADER_WORDS:
        return True
    return "name" in words and (words == {"name"} or bool(words & _PERSON_WORDS))


def _header_words(header: str) -> set[str]:
    """Lower-case words of a header text, split at every character that is not a letter or digit.

    The column-map check uses them to refuse a `delivery_province` read from an address column,
    and a personal column read by any field other than the username.

    Basis: D1.10; SD-46; SD-67.
    """
    folded = unicodedata.normalize("NFKC", header).lower()
    return {word for word in re.split(r"[^0-9a-z]+", folded) if word}


def _read_headers(spec: FieldSpec) -> list[tuple[str, str]]:
    """Each export header a field reads, with the option that names it.

    Basis: Section 4.2; SD-67.
    """
    headers = [("source", spec.source), ("minuend", spec.minuend), ("subtrahend", spec.subtrahend)]
    headers += [("sources", header) for header in spec.sources or ()]
    return [(option, header) for option, header in headers if header is not None]


class ColumnMap(_Frozen):
    """The allowlist of source columns that a dataset's export provides.

    Basis: Section 4.2; Section 4.3; stage SPEC 4.3; SD-19; SD-46.
    """

    fields: dict[str, FieldSpec] = Field(min_length=1)
    not_read: tuple[str, ...] = ()

    @model_validator(mode="after")
    def _canonical_fields_only(self) -> ColumnMap:
        """Refuse a field outside Section 4.3, a money field without `level`, `empty` on a field
        other than the username, an address column mapped as the delivery province, and a
        personal column read by any field other than the username.

        Only the username field may read the username column, and its values are hashed. Under
        any other field, the username column or a personal header (`_is_personal_header`)
        would carry a person's details into the frame or a refusal message, so the map is
        refused. The province is read only from a province-level column.

        Basis: Section 4.3; stage SPEC 4.3; 3.3.1; D1.10; SD-46; SD-67; SD-104.
        """
        for name, spec in self.fields.items():
            if name not in CANONICAL_FIELDS:
                raise ValueError(f"fields.{name}: is not a canonical field of Section 4.3")
            if spec.empty is not None and name != "username":
                raise ValueError(f"fields.{name}.empty: is allowed only on username (SD-104)")
            if name in MONEY_FIELDS and spec.level is None:
                raise ValueError(f"fields.{name}.level: is required on a money field")
        province = self.fields.get("delivery_province")
        if province is not None:
            for header in (province.source, *(province.sources or ())):
                if header is not None and "address" in _header_words(header):
                    raise ValueError(
                        "fields.delivery_province.source: names an address column;"
                        " map a province-level column (D1.10)"
                    )
        username = self.fields.get("username")
        username_columns = {
            unicodedata.normalize("NFKC", header).strip()
            for _, header in (_read_headers(username) if username is not None else ())
        }
        for name, spec in self.fields.items():
            if name == "username":
                continue
            for option, header in _read_headers(spec):
                is_username = unicodedata.normalize("NFKC", header).strip() in username_columns
                if is_username or _is_personal_header(_header_words(header)):
                    raise ValueError(
                        f"fields.{name}.{option}: names a personal column;"
                        " only username may read it (SD-67)"
                    )
        return self


class StatusMap(_Frozen):
    """Every raw order status value, assigned to completed or removed.

    `removed` may list `""`, the empty status, so R2 removes rows whose status cell is empty
    and the ledger counts them; a map that does not list it leaves such a cell refused.

    Basis: Table 3.4 (Required Fields); D1.2; SD-19; SD-86.
    """

    completed: tuple[str, ...] = Field(min_length=1)
    removed: tuple[str, ...] = ()

    @model_validator(mode="after")
    def _empty_status_guards(self) -> StatusMap:
        """`""` is never a purchase, and a blank value is written exactly as `""`.

        A value of spaces would trim to the empty status; refusing it keeps a blank from being
        listed by accident.

        Basis: Table 3.4; D1.2; SD-17; SD-86.
        """
        for name in ("completed", "removed"):
            for value in getattr(self, name):
                if value != "" and not value.strip():
                    raise ValueError(f'{name}: the empty status must be written exactly as ""')
        if "" in self.completed:
            raise ValueError(
                'completed: the empty status "" may be listed under removed only (SD-86)'
            )
        return self

    @model_validator(mode="after")
    def _no_value_in_both(self) -> StatusMap:
        """A status value belongs to one list; matching trims whitespace, case kept.

        Basis: D1.2; SD-19.
        """
        both = sorted({v.strip() for v in self.completed} & {v.strip() for v in self.removed})
        if both:
            raise ValueError(f"removed: {both[0]} is also listed under completed")
        return self


def _config_dir(config_dir: Path | None) -> Path:
    if config_dir is not None:
        return Path(config_dir)
    return paths.repo_root() / "config"


def _shown(path: Path, config_dir: Path) -> str:
    try:
        return path.relative_to(config_dir.parent).as_posix()
    except ValueError:
        return path.as_posix()


def _first_error(error: ErrorDetails) -> tuple[str, str]:
    loc = ".".join(str(part) for part in error["loc"])
    msg = str(error["msg"]).removeprefix("Value error, ")
    head, sep, tail = msg.partition(": ")
    if sep and re.fullmatch(r"[a-z_][a-z0-9_.]*", head):
        loc, msg = (f"{loc}.{head}" if loc else head), tail
    return loc or "(file)", msg


def _load[M: BaseModel](model: type[M], folder: str, name: str, config_dir: Path | None) -> M:
    base = _config_dir(config_dir)
    path = base / folder / f"{name}.yaml"
    shown = _shown(path, base)
    if not re.fullmatch(NAME_PATTERN, name):
        raise ConfigError(shown, "name", "must match ^[a-z][a-z0-9_]*$")
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise ConfigError(shown, "(file)", "does not exist") from exc
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise ConfigError(shown, "(file)", "is not valid YAML") from exc
    if not isinstance(data, Mapping):
        raise ConfigError(shown, "(file)", "must hold a mapping at the top level")
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        field, reason = _first_error(exc.errors(include_url=False)[0])
        raise ConfigError(shown, field, reason) from None


def load_dataset_config(dataset_id: str, config_dir: Path | None = None) -> DatasetConfig:
    """Read and validate `config/datasets/<dataset_id>.yaml`.

    The `dataset_id` inside the file must equal the file name.

    Basis: Section 4.1; SD-20; SD-21; SD-22.
    """
    cfg = _load(DatasetConfig, "datasets", dataset_id, config_dir)
    if cfg.dataset_id != dataset_id:
        base = _config_dir(config_dir)
        shown = _shown(base / "datasets" / f"{dataset_id}.yaml", base)
        raise ConfigError(shown, "dataset_id", f"must equal the file name {dataset_id}")
    return cfg


def load_column_map(name: str, config_dir: Path | None = None) -> ColumnMap:
    """Read and validate `config/column_maps/<name>.yaml`.

    Basis: Section 4.2; SD-19; SD-22.
    """
    return _load(ColumnMap, "column_maps", name, config_dir)


def load_status_map(name: str, config_dir: Path | None = None) -> StatusMap:
    """Read and validate `config/status_maps/<name>.yaml`.

    Basis: Section 4.2; D1.2; SD-19; SD-22.
    """
    return _load(StatusMap, "status_maps", name, config_dir)


def _plain(value: object) -> object:
    if isinstance(value, Path):
        return value.as_posix()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Mapping):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_plain(v) for v in value]
    return value


def resolved_config(
    cfg: DatasetConfig,
    column_map: ColumnMap | None,
    status_map: StatusMap | None,
    cli: Mapping[str, object],
) -> dict:
    """Return one plain dictionary of everything that can change an output.

    Its canonical JSON form is what `hashing.config_sha256` hashes into the run row.

    Basis: 3.2.11; SD-23.
    """
    return {
        "dataset": cfg.model_dump(mode="json"),
        "column_map": None if column_map is None else column_map.model_dump(mode="json"),
        "status_map": None if status_map is None else status_map.model_dump(mode="json"),
        "cli": _plain(dict(cli)),
    }
