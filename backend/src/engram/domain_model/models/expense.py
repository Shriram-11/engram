from dataclasses import dataclass, asdict


@dataclass
class Expense:
    id: int
    amount_minor: int
    currency: str
    category: str
    description: str
    expense_date: str

    def as_dict(self):
        return asdict(self)
