import pytest
import sys
import os
from fastapi.testclient import TestClient

# Add the parent directory to Python path so we can import app
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.main import app

client = TestClient(app)

def test_root():
    response = client.get("/")
    assert response.status_code == 200
    assert "message" in response.json()

def test_list_books():
    response = client.get("/books")
    assert response.status_code == 200
    assert "items" in response.json()
    assert "page" in response.json()
    assert "total" in response.json()

def test_list_books_with_query():
    response = client.get("/books?q=orwell")
    assert response.status_code == 200
    data = response.json()
    assert "items" in data

def test_list_books_with_filters():
    response = client.get("/books?min_avg=4.0&year_from=2000")
    assert response.status_code == 200
    data = response.json()
    assert "items" in data

def test_get_book_by_id():
    response = client.get("/books/1")
    assert response.status_code in [200, 404]

def test_get_nonexistent_book():
    response = client.get("/books/999999")
    assert response.status_code == 404

def test_get_book_tags():
    response = client.get("/books/1/tags")
    assert response.status_code == 200
    assert "items" in response.json()

def test_get_books_by_author():
    response = client.get("/authors/George/books")
    assert response.status_code == 200
    assert "items" in response.json()

def test_list_tags():
    response = client.get("/tags")
    assert response.status_code == 200
    assert "items" in response.json()

def test_get_ratings_summary():
    response = client.get("/books/1/ratings/summary")
    assert response.status_code == 200
    data = response.json()
    assert "average_rating" in data
    assert "ratings_count" in data
    assert "histogram" in data

def test_post_rating_unauthorized():
    response = client.post("/ratings", json={
        "user_id": 1,
        "book_id": 1,
        "rating": 5
    })
    assert response.status_code == 401

def test_post_rating_authorized():
    response = client.post(
        "/ratings", 
        json={
            "user_id": 1,
            "book_id": 1,
            "rating": 5
        },
        headers={"x-api-key": "dev-key-123"}
    )
    assert response.status_code in [201, 404]

def test_health_check():
    response = client.get("/healthz")
    assert response.status_code == 200
    data = response.json()
    assert "status" in data