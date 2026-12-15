from tests.conftest import API


def test_catalogue_contains_initial_foods(client, parent):
    foods = client.get(f"{API}/foods", headers=parent).json()
    codes = {f["code"] for f in foods}
    assert {"ubugari", "isombe", "ibishyimbo", "ibijumba", "dodo"} <= codes
    beans = next(f for f in foods if f["code"] == "ibishyimbo")
    assert beans["name_rw"] == "Ibishyimbo" and beans["category"]["code"] == "protein"
    assert "g" in beans["portion_units"] and "serving" in beans["portion_units"]
    assert beans["has_nutrition_data"]


def test_categories_and_detail(client, parent):
    cats = client.get(f"{API}/foods/categories", headers=parent).json()
    assert [c["code"] for c in cats][:2] == ["staple", "protein"]
    foods = client.get(f"{API}/foods?category=vegetable", headers=parent).json()
    assert {f["code"] for f in foods} >= {"isombe", "dodo"}
    detail = client.get(f"{API}/foods/{foods[0]['id']}", headers=parent).json()
    assert detail["nutrition"]["reference_quantity"] == 100
    assert detail["nutrition"]["source"]["verification_status"] == "unverified"


def test_search(client, parent):
    found = client.get(f"{API}/foods?q=beans", headers=parent).json()
    assert [f["code"] for f in found] == ["ibishyimbo"]


def test_requires_authentication(client):
    assert client.get(f"{API}/foods").status_code == 401


def test_admin_manages_catalogue(client, admin_headers, parent):
    r = client.post(f"{API}/admin/foods", headers=admin_headers, json={
        "code": "imyumbati", "name_en": "Cassava", "name_rw": "Imyumbati", "category_code": "staple"})
    assert r.status_code == 201
    food = r.json()
    assert food["nutrition"] is None and not food["has_nutrition_data"]
    src = client.post(f"{API}/admin/nutrition-sources", headers=admin_headers, json={
        "code": "rw-fct-test", "name": "Test composition table", "verification_status": "verified"}).json()
    r = client.post(f"{API}/admin/foods/{food['id']}/nutrition", headers=admin_headers, json={
        "source_id": src["id"], "energy_kcal": 160, "protein_g": 1.4, "carbohydrate_g": 38})
    assert r.status_code == 201
    detail = client.get(f"{API}/foods/{food['id']}", headers=parent).json()
    assert detail["nutrition"]["energy_kcal"] == 160 and detail["nutrition"]["fat_g"] is None
    # codes are immutable (they are model class labels); availability can change
    r = client.put(f"{API}/admin/foods/{food['id']}", headers=admin_headers, json={"is_available": False})
    assert r.status_code == 200
    assert "imyumbati" not in {f["code"] for f in client.get(f"{API}/foods", headers=parent).json()}
    # non-admins cannot edit
    assert client.post(f"{API}/admin/foods", headers=parent, json={
        "code": "x_y", "name_en": "X", "category_code": "staple"}).status_code == 403
