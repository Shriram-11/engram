from dataclasses import dataclass, asdict


@dataclass
class Expense:
    id: int
    name: str
    amount_minor: int
    currency: str
    category: str
    description: str
    expense_date: str
    legacy_category: str | None

    def as_dict(self):
        return asdict(self)
