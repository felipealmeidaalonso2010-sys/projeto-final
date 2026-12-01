def register_and_login(client):
    response = client.post("/api/auth/register", json={
        "name": "Pessoa Teste",
        "email": "teste@example.com",
        "password": "senha-teste-123",
    })
    assert response.status_code == 201
    login = client.post("/api/auth/login", json={
        "email": "teste@example.com",
        "password": "senha-teste-123",
    })
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.get_json()['access_token']}"}


def test_health_endpoint(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.get_json()["status"] == "ok"


def test_register_point_review_and_average(client):
    headers = register_and_login(client)
    create = client.post("/api/points", headers=headers, json={
        "name": "Parque de Teste",
        "description": "Um parque usado no teste automatizado.",
        "uf": "SP",
        "city": "Bauru",
        "latitude": -22.3145,
        "longitude": -49.0587,
        "category_ids": [1],
    })
    assert create.status_code == 201
    point_id = create.get_json()["point"]["id"]

    review = client.post(f"/api/points/{point_id}/reviews", headers=headers, json={
        "stars": 5,
        "comment": "Ótimo lugar!",
    })
    assert review.status_code == 201

    points = client.get("/api/points").get_json()
    assert len(points) == 1
    assert points[0]["average_rating"] == 5.0
    assert points[0]["review_count"] == 1

    duplicate = client.post(f"/api/points/{point_id}/reviews", headers=headers, json={"stars": 4})
    assert duplicate.status_code == 409
