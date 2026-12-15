from datetime import date, timedelta

from tests.conftest import API, make_child, register


def test_create_and_get_child_with_age(client, parent):
    dob = date.today() - timedelta(days=800)
    r = client.post(f"{API}/children", json={"display_name": "  Keza ", "date_of_birth": dob.isoformat(),
                                             "gender": "female"}, headers=parent)
    assert r.status_code == 201
    child = r.json()
    assert child["display_name"] == "Keza" and child["is_owner"] and child["access_level"] == "manage"
    assert 25 <= child["age"]["months"] <= 27 and child["age"]["years"] == 2
    got = client.get(f"{API}/children/{child['id']}", headers=parent).json()
    assert got["id"] == child["id"]


def test_multiple_children_listed(client, parent):
    make_child(client, parent, name="A")
    make_child(client, parent, name="B")
    page = client.get(f"{API}/children", headers=parent).json()
    assert page["total"] == 2 and [c["display_name"] for c in page["items"]] == ["A", "B"]


def test_validation_future_birth_date(client, parent):
    r = client.post(f"{API}/children", json={"display_name": "X",
                                             "date_of_birth": (date.today() + timedelta(days=1)).isoformat()},
                    headers=parent)
    assert r.status_code == 422


def test_update_child(client, parent):
    child = make_child(client, parent)
    r = client.put(f"{API}/children/{child['id']}", json={"display_name": "Keza M.", "date_of_birth": "2022-03-01",
                                                          "notes": "allergic to peanuts"}, headers=parent)
    assert r.status_code == 200 and r.json()["display_name"] == "Keza M." and r.json()["notes"]


def test_other_parent_cannot_access_child(client, parent):
    child = make_child(client, parent)
    other, _ = register(client, "parent")
    for method in ("get", "put", "delete"):
        kwargs = {"json": {"display_name": "x", "date_of_birth": "2022-01-01"}} if method == "put" else {}
        r = getattr(client, method)(f"{API}/children/{child['id']}", headers=other, **kwargs)
        assert r.status_code == 404  # existence is not revealed
    assert client.get(f"{API}/children", headers=other).json()["total"] == 0


def test_explicit_access_for_teacher_and_chw(client, parent):
    child = make_child(client, parent)
    teacher, t = register(client, "teacher")
    chw, c = register(client, "chw")
    assert client.get(f"{API}/children/{child['id']}", headers=teacher).status_code == 404

    r = client.post(f"{API}/children/{child['id']}/access", json={"email": t["user"]["email"]}, headers=parent)
    assert r.status_code == 201 and r.json()["access_level"] == "view"
    client.post(f"{API}/children/{child['id']}/access", json={"email": c["user"]["email"], "access_level": "manage"},
                headers=parent)

    got = client.get(f"{API}/children/{child['id']}", headers=teacher)
    assert got.status_code == 200 and got.json()["access_level"] == "view"
    # view-only users cannot edit
    r = client.put(f"{API}/children/{child['id']}", json={"display_name": "x", "date_of_birth": "2022-01-01"},
                   headers=teacher)
    assert r.status_code == 403
    # managers can edit, but only the owner can share or delete
    r = client.put(f"{API}/children/{child['id']}", json={"display_name": "Keza", "date_of_birth": "2022-01-01"},
                   headers=chw)
    assert r.status_code == 200
    assert client.post(f"{API}/children/{child['id']}/access", json={"email": t["user"]["email"]},
                       headers=chw).status_code == 403
    assert client.delete(f"{API}/children/{child['id']}", headers=chw).status_code == 403

    client.delete(f"{API}/children/{child['id']}/access/{t['user']['id']}", headers=parent)
    assert client.get(f"{API}/children/{child['id']}", headers=teacher).status_code == 404


def test_deactivate_child(client, parent):
    child = make_child(client, parent)
    assert client.delete(f"{API}/children/{child['id']}", headers=parent).status_code == 204
    assert client.get(f"{API}/children/{child['id']}", headers=parent).status_code == 404
    assert client.get(f"{API}/children", headers=parent).json()["total"] == 0
