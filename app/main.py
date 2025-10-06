from fastapi import FastAPI, Query, HTTPException, Depends, Request, status
from pydantic import BaseModel, Field
from pymongo import MongoClient
import os
import math
import time
from typing import Optional, List
from bson import ObjectId
import json

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
DB_NAME = os.getenv("DB_NAME", "goodbooks")
API_KEY = os.getenv("API_KEY", "dev-key-123")

client = MongoClient(MONGO_URI)
db = client[DB_NAME]
app = FastAPI(title="GoodBooks API", version="1.0.0")

class JSONEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, ObjectId):
            return str(obj)
        return super().default(obj)

class RatingIn(BaseModel):
    user_id: int
    book_id: int
    rating: int = Field(ge=1, le=5)

class RatingResponse(BaseModel):
    user_id: int
    book_id: int
    rating: int
    upserted: bool
    matched: int

def require_api_key(req: Request):
    api_key = req.headers.get("x-api-key")
    if not api_key or api_key != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid API key")

@app.middleware("http")
async def log_requests(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    process_time = int((time.time() - start_time) * 1000)
    
    log_data = {
        "route": str(request.url.path),
        "query_params": dict(request.query_params),
        "status_code": response.status_code,
        "latency_ms": process_time,
        "client_ip": request.client.host,
        "timestamp": time.time()
    }
    print(json.dumps(log_data, cls=JSONEncoder))
    return response

@app.get("/")
async def root():
    return {"message": "GoodBooks API", "version": "1.0.0"}

@app.get("/books")
async def list_books(
    q: Optional[str] = None,
    tag: Optional[str] = None,
    min_avg: Optional[float] = None,
    year_from: Optional[int] = None,
    year_to: Optional[int] = None,
    sort: str = Query("avg", pattern="^(avg|ratings_count|year|title)$"),
    order: str = Query("desc", pattern="^(asc|desc)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100)
):
    filter_query = {}
    
    if q:
        filter_query["$or"] = [
            {"title": {"$regex": q, "$options": "i"}},
            {"authors": {"$regex": q, "$options": "i"}}
        ]
    
    if min_avg is not None:
        filter_query["average_rating"] = {"$gte": min_avg}
    
    year_filter = {}
    if year_from is not None:
        year_filter["$gte"] = year_from
    if year_to is not None:
        year_filter["$lte"] = year_to
    if year_filter:
        filter_query["original_publication_year"] = year_filter
    
    if tag:
        tag_doc = db.tags.find_one({"tag_name": {"$regex": tag, "$options": "i"}})
        if tag_doc:
            book_tags = list(db.book_tags.find({"tag_id": tag_doc["tag_id"]}))
            goodreads_ids = [bt["goodreads_book_id"] for bt in book_tags]
            filter_query["goodreads_book_id"] = {"$in": goodreads_ids}
    
    sort_map = {
        "avg": "average_rating",
        "ratings_count": "ratings_count", 
        "year": "original_publication_year",
        "title": "title"
    }
    sort_direction = -1 if order == "desc" else 1
    
    total = db.books.count_documents(filter_query)
    skip = (page - 1) * page_size
    
    cursor = db.books.find(filter_query).sort(sort_map[sort], sort_direction).skip(skip).limit(page_size)
    items = list(cursor)
    
    for item in items:
        item["_id"] = str(item["_id"])
    
    return {
        "items": items,
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": math.ceil(total / page_size) if total > 0 else 0
    }

@app.get("/books/{book_id}")
async def get_book(book_id: int):
    book = db.books.find_one({"book_id": book_id})
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")
    
    book["_id"] = str(book["_id"])
    return book

@app.get("/books/{book_id}/tags")
async def get_book_tags(book_id: int):
    book = db.books.find_one({"book_id": book_id})
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")
    
    goodreads_id = book.get("goodreads_book_id")
    if not goodreads_id:
        return {"items": []}
    
    pipeline = [
        {"$match": {"goodreads_book_id": goodreads_id}},
        {"$lookup": {
            "from": "tags",
            "localField": "tag_id", 
            "foreignField": "tag_id",
            "as": "tag_info"
        }},
        {"$unwind": "$tag_info"},
        {"$project": {
            "tag_id": 1,
            "tag_name": "$tag_info.tag_name",
            "count": 1
        }}
    ]
    
    tags = list(db.book_tags.aggregate(pipeline))
    for tag in tags:
        tag["_id"] = str(tag["_id"])
    
    return {"items": tags}

@app.get("/authors/{author_name}/books")
async def get_books_by_author(author_name: str, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100)):
    filter_query = {"authors": {"$regex": author_name, "$options": "i"}}
    
    total = db.books.count_documents(filter_query)
    skip = (page - 1) * page_size
    
    books = list(db.books.find(filter_query).skip(skip).limit(page_size))
    
    for book in books:
        book["_id"] = str(book["_id"])
    
    return {
        "items": books,
        "page": page,
        "page_size": page_size,
        "total": total
    }

@app.get("/tags")
async def list_tags(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100)):
    skip = (page - 1) * page_size
    total = db.tags.count_documents({})
    
    tags = list(db.tags.find().skip(skip).limit(page_size))
    
    for tag in tags:
        book_count = db.book_tags.count_documents({"tag_id": tag["tag_id"]})
        tag["book_count"] = book_count
        tag["_id"] = str(tag["_id"])
    
    return {
        "items": tags,
        "page": page,
        "page_size": page_size,
        "total": total
    }

@app.get("/users/{user_id}/to-read")
async def get_user_to_read(user_id: int, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100)):
    skip = (page - 1) * page_size
    total = db.to_read.count_documents({"user_id": user_id})
    
    to_read_items = list(db.to_read.find({"user_id": user_id}).skip(skip).limit(page_size))
    
    books = []
    for item in to_read_items:
        book = db.books.find_one({"book_id": item["book_id"]})
        if book:
            book["_id"] = str(book["_id"])
            books.append(book)
    
    return {
        "items": books,
        "page": page,
        "page_size": page_size,
        "total": total
    }

@app.get("/books/{book_id}/ratings/summary")
async def get_ratings_summary(book_id: int):
    book = db.books.find_one({"book_id": book_id})
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")
    
    pipeline = [
        {"$match": {"book_id": book_id}},
        {"$group": {
            "_id": "$book_id",
            "average_rating": {"$avg": "$rating"},
            "ratings_count": {"$sum": 1},
            "rating_1": {"$sum": {"$cond": [{"$eq": ["$rating", 1]}, 1, 0]}},
            "rating_2": {"$sum": {"$cond": [{"$eq": ["$rating", 2]}, 1, 0]}},
            "rating_3": {"$sum": {"$cond": [{"$eq": ["$rating", 3]}, 1, 0]}},
            "rating_4": {"$sum": {"$cond": [{"$eq": ["$rating", 4]}, 1, 0]}},
            "rating_5": {"$sum": {"$cond": [{"$eq": ["$rating", 5]}, 1, 0]}}
        }}
    ]
    
    result = list(db.ratings.aggregate(pipeline))
    
    if not result:
        return {
            "book_id": book_id,
            "average_rating": 0,
            "ratings_count": 0,
            "histogram": {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
        }
    
    stats = result[0]
    return {
        "book_id": book_id,
        "average_rating": round(stats["average_rating"], 2),
        "ratings_count": stats["ratings_count"],
        "histogram": {
            1: stats["rating_1"],
            2: stats["rating_2"], 
            3: stats["rating_3"],
            4: stats["rating_4"],
            5: stats["rating_5"]
        }
    }

@app.post("/ratings", response_model=RatingResponse, status_code=status.HTTP_201_CREATED)
async def upsert_rating(rating: RatingIn, _: bool = Depends(require_api_key)):
    book = db.books.find_one({"book_id": rating.book_id})
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")
    
    result = db.ratings.update_one(
        {"user_id": rating.user_id, "book_id": rating.book_id},
        {"$set": rating.dict()},
        upsert=True
    )
    
    return RatingResponse(
        user_id=rating.user_id,
        book_id=rating.book_id,
        rating=rating.rating,
        upserted=result.upserted_id is not None,
        matched=result.matched_count
    )

@app.get("/healthz")
async def health_check():
    try:
        db.command("ping")
        return {"status": "healthy", "database": "connected"}
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Database connection failed: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)