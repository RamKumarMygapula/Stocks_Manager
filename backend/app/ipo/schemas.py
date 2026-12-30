from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field


class GMPInfo(BaseModel):
    value: float | None = None
    min: float | None = None
    max: float | None = None
    source: str | None = None
    source_count: int = Field(default=0, ge=0)
    confidence: Literal["low", "medium", "high"] | None = None
    updated_at: datetime | None = None


class IPO(BaseModel):
    id: str
    name: str
    symbol: str | None = None
    board: Literal["SME", "MAINBOARD"]
    status: str
    open_date: date | None = None
    close_date: date | None = None
    listing_date: date | None = None
    price_min: float | None = None
    price_max: float | None = None
    lot_size: int | None = None
    gmp: GMPInfo = Field(default_factory=GMPInfo)


class IPOListResponse(BaseModel):
    updated_at: datetime | None = None
    count: int
    ipos: list[IPO]



from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, computed_field


AllotmentStatus = Literal[
    "pending",
    "allotted",
    "not_allotted",
    "withdrawn",
]


class IPOApplicationCreate(BaseModel):
    ipo_id: str = Field(min_length=1)
    ipo_name: str = Field(min_length=1)
    applied_date: date

    lots_applied: int = Field(ge=1)
    lot_size: int = Field(ge=1)
    price_per_share: float = Field(gt=0)

    allotment_status: AllotmentStatus = "pending"
    lots_allotted: int | None = Field(default=None, ge=0)
    listing_price: float | None = Field(default=None, gt=0)
    listing_date: date | None = None
    notes: str = ""


class IPOApplicationUpdate(IPOApplicationCreate):
    """PUT replaces the editable application details."""


class IPOApplication(IPOApplicationCreate):
    id: str

    @computed_field
    @property
    def shares_applied(self) -> int:
        return self.lots_applied * self.lot_size

    @computed_field
    @property
    def application_amount(self) -> float:
        return round(
            self.lots_applied * self.lot_size * self.price_per_share,
            2,
        )

    @computed_field
    @property
    def shares_allotted(self) -> int:
        return (self.lots_allotted or 0) * self.lot_size

    @computed_field
    @property
    def allotted_amount(self) -> float:
        return round(
            self.shares_allotted * self.price_per_share,
            2,
        )

    @computed_field
    @property
    def listing_profit_loss(self) -> float | None:
        if self.listing_price is None or self.shares_allotted == 0:
            return None

        return round(
            (self.listing_price - self.price_per_share)
            * self.shares_allotted,
            2,
        )


class IPOApplicationListResponse(BaseModel):
    count: int
    applications: list[IPOApplication]
