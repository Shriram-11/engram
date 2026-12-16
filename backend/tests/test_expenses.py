from fastapi.testclient import TestClient

from engram.main import create_app


def expense(amount="12.34", category="Food", date="2026-01-01"):

    return {
        "amount": amount,
        "category": category,
        "description": "Lunch",
        "expense_date": date,
    }


def test_persistence_and_failed_write(tmp_path):

    path = tmp_path / "test.db"

    with TestClient(create_app(path)) as client:
        saved = client.post("/api/expenses", json=expense()).json()

        assert saved["amount_minor"] == 1234 and saved["currency"] == "INR"

        assert client.post("/api/expenses", json=expense("1.234")).status_code == 422

    with TestClient(create_app(path)) as client:
        assert client.get(f"/api/expenses/{saved['id']}").json() == saved

        assert len(client.get("/api/expenses").json()["expenses"]) == 1


def test_update_delete_and_filters(tmp_path):

    with TestClient(create_app(tmp_path / "test.db")) as client:
        a = client.post(
            "/api/expenses", json=expense("1.10", "Food", "2026-01-01")
        ).json()

        b = client.post(
            "/api/expenses", json=expense("2.20", "Travel", "2026-01-31")
        ).json()

        client.post("/api/expenses", json=expense("3.30", "food", "2026-02-01"))

        assert (
            client.put(f"/api/expenses/{a['id']}", json=expense("0")).status_code == 422
        )

        assert client.get(f"/api/expenses/{a['id']}").json() == a

        assert client.put("/api/expenses/999", json=expense()).status_code == 404

        assert (
            client.put(f"/api/expenses/{a['id']}", json=expense("4.40")).json()[
                "amount_minor"
            ]
            == 440
        )

        result = client.get(
            "/api/expenses", params={"start": "2026-01-01", "end": "2026-01-31"}
        ).json()

        assert [x["id"] for x in result["expenses"]] == [b["id"], a["id"]]

        assert result["total_minor"] == 660 and result["by_month"] == {"2026-01": 660}

        assert client.get("/api/expenses", params={"category": "FOOD"}).json()[
            "by_category"
        ] == {"food": 770}

        assert (
            client.get("/api/expenses", params={"start": "2027-01-01"}).json()[
                "total_minor"
            ]
            == 0
        )

        assert (
            client.get(
                "/api/expenses", params={"start": "2027-01-01", "end": "2026-01-01"}
            ).status_code
            == 422
        )

        assert client.delete(f"/api/expenses/{b['id']}").status_code == 204

        assert client.delete(f"/api/expenses/{b['id']}").status_code == 404


def test_unicode_category_matching(tmp_path):

    with TestClient(create_app(tmp_path / "unicode.db")) as client:
        client.post("/api/expenses", json=expense("1.00", "Straße"))

        client.post("/api/expenses", json=expense("2.00", "STRASSE"))

        result = client.get("/api/expenses", params={"category": "strasse"}).json()

        assert result["total_minor"] == 300

        assert result["by_category"] == {"strasse": 300}
