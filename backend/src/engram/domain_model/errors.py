class ExpenseValidationError(ValueError):
    """An expense operation failed a business validation rule."""


class ExpenseNotFoundError(Exception):
    """An expense does not exist."""


class IncomeNotFoundError(Exception):
    """An income entry does not exist."""


class ModelUnavailableError(Exception):
    pass


class ModelOutputError(Exception):
    pass


class ToolDispatchError(Exception):
    pass


class ConfirmationError(Exception):
    pass
