from datetime import date
from fastapi import APIRouter, HTTPException
from engram.domain_model.dtos.expense import ExpenseInput


def router(service):
    api = APIRouter(prefix="/api/expenses")

    @api.post("", status_code=201)
    def create(data: ExpenseInput):
        return service.create(data)

    @api.get("")
    def history(
        start: date | None = None, end: date | None = None, category: str | None = None
    ):
        try:
            return service.history(start, end, category)
        except ValueError as error:
            raise HTTPException(422, str(error)) from error

    @api.get("/{identifier}")
    def get(identifier: int):
        item = service.get(identifier)
        if item is None:
            raise HTTPException(404, "Expense not found")
        return item

    @api.put("/{identifier}")
    def update(identifier: int, data: ExpenseInput):
        item = service.update(identifier, data)
        if item is None:
            raise HTTPException(404, "Expense not found")
        return item

    @api.delete("/{identifier}", status_code=204)
    def delete(identifier: int):
        if not service.delete(identifier):
            raise HTTPException(404, "Expense not found")

    return api
