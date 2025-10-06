import os
import pandas as pd
from pymongo import MongoClient, UpdateOne
from dotenv import load_dotenv
from tqdm import tqdm

load_dotenv()

MONGO_URI = os.getenv("MONGO_URI")
DB_NAME = os.getenv("DB_NAME")

client = MongoClient(MONGO_URI)
db = client[DB_NAME]
BOOKS_URL = "https://raw.githubusercontent.com/zygmuntz/goodbooks-10k/master/samples/books.csv"
RATINGS_URL = "https://raw.githubusercontent.com/zygmuntz/goodbooks-10k/master/samples/ratings.csv"
TAGS_URL = "https://raw.githubusercontent.com/zygmuntz/goodbooks-10k/master/samples/tags.csv"
BOOK_TAGS_URL = "https://raw.githubusercontent.com/zygmuntz/goodbooks-10k/master/samples/book_tags.csv"
TO_READ_URL = "https://raw.githubusercontent.com/zygmuntz/goodbooks-10k/master/samples/to_read.csv"

def ingest_books():
    print("Ingesting books...")
    books = pd.read_csv(BOOKS_URL)
    records = books.to_dict("records")

    ops = []
    for b in tqdm(records):
        ops.append(UpdateOne({"book_id": b["book_id"]}, {"$set": b}, upsert=True))
    if ops:
        db.books.bulk_write(ops, ordered=False)
    print(f" Books inserted/updated: {db.books.count_documents({})}")

def ingest_ratings():
    print(" Ingesting ratings...")
    ratings = pd.read_csv(RATINGS_URL)
    records = ratings.to_dict("records")

    ops = []
    for r in tqdm(records):
        ops.append(UpdateOne(
            {"user_id": r["user_id"], "book_id": r["book_id"]},
            {"$set": r},
            upsert=True
        ))
    if ops:
        db.ratings.bulk_write(ops, ordered=False)
    print(f" Ratings inserted/updated: {db.ratings.count_documents({})}")

def ingest_tags():
    print(" Ingesting tags...")
    tags = pd.read_csv(TAGS_URL)
    records = tags.to_dict("records")

    ops = []
    for t in tqdm(records):
        ops.append(UpdateOne({"tag_id": t["tag_id"]}, {"$set": t}, upsert=True))
    if ops:
        db.tags.bulk_write(ops, ordered=False)
    print(f" Tags inserted/updated: {db.tags.count_documents({})}")

def ingest_book_tags():
    print(" Ingesting book tags...")
    book_tags = pd.read_csv(BOOK_TAGS_URL)
    records = book_tags.to_dict("records")

    ops = []
    for bt in tqdm(records):
        ops.append(UpdateOne(
            {"goodreads_book_id": bt["goodreads_book_id"], "tag_id": bt["tag_id"]},
            {"$set": bt},
            upsert=True
        ))
    if ops:
        db.book_tags.bulk_write(ops, ordered=False)
    print(f" Book tags inserted/updated: {db.book_tags.count_documents({})}")

def ingest_to_read():
    print(" Ingesting to-read list...")
    to_read = pd.read_csv(TO_READ_URL)
    records = to_read.to_dict("records")

    ops = []
    for tr in tqdm(records):
        ops.append(UpdateOne(
            {"user_id": tr["user_id"], "book_id": tr["book_id"]},
            {"$set": tr},
            upsert=True
        ))
    if ops:
        db.to_read.bulk_write(ops, ordered=False)
    print(f" To-read items inserted/updated: {db.to_read.count_documents({})}")

def create_indexes():
    print(" Creating indexes...")
    
    db.books.create_index("book_id", unique=True)
    db.books.create_index("title")
    db.books.create_index("authors")
    db.books.create_index("average_rating")
    db.books.create_index("original_publication_year")
 
    db.ratings.create_index("book_id")
    db.ratings.create_index("user_id")
    db.ratings.create_index([("user_id", 1), ("book_id", 1)], unique=True)
    
    db.tags.create_index("tag_id", unique=True)
    db.tags.create_index("tag_name")
    
    db.book_tags.create_index("tag_id")
    db.book_tags.create_index("goodreads_book_id")
    
   
    db.to_read.create_index([("user_id", 1), ("book_id", 1)], unique=True)
    
    print(" Indexes created.")

if __name__ == "__main__":
    create_indexes()
    ingest_books()
    ingest_ratings()
    ingest_tags()
    ingest_book_tags()
    ingest_to_read()
    print(" All data ingestion complete!")