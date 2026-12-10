# =====================================================================
#  FASTAPI PRACTICE 2: LIBRARY BOOKS API (full CRUD for Postman)
#  Built with : Python + FastAPI + Uvicorn
#  How to run : uvicorn books_api:app --reload --port 8001
#  Open       : http://127.0.0.1:8001/docs
#
#  WHAT YOU PRACTISE IN POSTMAN
#    GET     read data (with query filters)
#    POST    create        -> 201 Created
#    PUT     replace all fields
#    PATCH   change only some fields
#    DELETE  remove (needs a HEADER: x-api-key)
#    Errors  400, 401, 404, 409, 422
# =====================================================================


# ---------------------------------------------------------------------
#  SECTION 1: IMPORTS AND APP
# ---------------------------------------------------------------------
from typing import Optional

from fastapi import FastAPI, Header, HTTPException, Query
from pydantic import BaseModel, Field

app = FastAPI(title="Library Books API", version="1.0",
              description="Practice API: CRUD, query filters, headers and status codes.")

API_KEY = "secret123"     # needed in the x-api-key header to DELETE a book


# ---------------------------------------------------------------------
#  SECTION 2: DATA SHAPES (pydantic models)
# ---------------------------------------------------------------------
class BookIn(BaseModel):
    """Body for POST and PUT: every field is required."""
    title: str = Field(min_length=1, examples=["Wings of Fire"])
    author: str = Field(min_length=1, examples=["A. P. J. Abdul Kalam"])
    year: int = Field(ge=1000, le=2100, examples=[1999])
    price: float = Field(gt=0, examples=[299.0])


class BookPatch(BaseModel):
    """Body for PATCH: every field is optional, send only what changes."""
    title: Optional[str] = Field(default=None, min_length=1)
    author: Optional[str] = Field(default=None, min_length=1)
    year: Optional[int] = Field(default=None, ge=1000, le=2100)
    price: Optional[float] = Field(default=None, gt=0)


# ---------------------------------------------------------------------
#  SECTION 3: IN-MEMORY "DATABASE" (resets when the server restarts)
# ---------------------------------------------------------------------
books = {
    1: {"id": 1, "title": "Ponniyin Selvan", "author": "Kalki", "year": 1955, "price": 450.0, "available": True},
    2: {"id": 2, "title": "Wings of Fire", "author": "A. P. J. Abdul Kalam", "year": 1999, "price": 299.0, "available": True},
    3: {"id": 3, "title": "Thirukkural", "author": "Thiruvalluvar", "year": 1000, "price": 150.0, "available": False},
}
next_id = 4


def find_book(book_id: int) -> dict:
    """Return the book or raise a clear 404 error."""
    if book_id not in books:
        raise HTTPException(status_code=404, detail=f"Book {book_id} not found")
    return books[book_id]


# ---------------------------------------------------------------------
#  SECTION 4: READ (GET)
# ---------------------------------------------------------------------
@app.get("/")
def home():
    return {"message": "Welcome to the Library Books API", "docs": "/docs"}


@app.get("/books")
def list_books(
    author: Optional[str] = Query(None, description="Filter by author (part of the name is fine)"),
    available: Optional[bool] = Query(None, description="true = only books on the shelf"),
    sort_by: str = Query("id", description="id, title, year or price"),
):
    """List books with optional filters, e.g. /books?available=true&sort_by=price"""
    if sort_by not in ("id", "title", "year", "price"):
        raise HTTPException(status_code=400, detail="sort_by must be id, title, year or price")

    result = list(books.values())
    if author:
        result = [b for b in result if author.lower() in b["author"].lower()]
    if available is not None:
        result = [b for b in result if b["available"] == available]
    result.sort(key=lambda b: b[sort_by])
    return {"count": len(result), "books": result}


@app.get("/books/{book_id}")
def get_book(book_id: int):
    return find_book(book_id)


@app.get("/stats")
def stats():
    """Summary numbers about the library."""
    all_books = list(books.values())
    if not all_books:
        return {"total": 0}
    prices = [b["price"] for b in all_books]
    return {
        "total": len(all_books),
        "available": sum(b["available"] for b in all_books),
        "borrowed": sum(not b["available"] for b in all_books),
        "average_price": round(sum(prices) / len(prices), 2),
    }


# ---------------------------------------------------------------------
#  SECTION 5: CREATE (POST)
# ---------------------------------------------------------------------
@app.post("/books", status_code=201)
def create_book(book: BookIn):
    global next_id
    new_book = {"id": next_id, **book.model_dump(), "available": True}
    books[next_id] = new_book
    next_id += 1
    return new_book


# ---------------------------------------------------------------------
#  SECTION 6: UPDATE (PUT = replace everything, PATCH = change some)
# ---------------------------------------------------------------------
@app.put("/books/{book_id}")
def replace_book(book_id: int, book: BookIn):
    old = find_book(book_id)
    books[book_id] = {"id": book_id, **book.model_dump(), "available": old["available"]}
    return books[book_id]


@app.patch("/books/{book_id}")
def update_book(book_id: int, changes: BookPatch):
    book = find_book(book_id)
    updates = changes.model_dump(exclude_unset=True)   # only fields actually sent
    if not updates:
        raise HTTPException(status_code=400, detail="Send at least one field to change")
    book.update(updates)
    return book


# ---------------------------------------------------------------------
#  SECTION 7: ACTIONS (borrow / return) -> 409 Conflict if not possible
# ---------------------------------------------------------------------
@app.post("/books/{book_id}/borrow")
def borrow_book(book_id: int):
    book = find_book(book_id)
    if not book["available"]:
        raise HTTPException(status_code=409, detail=f"'{book['title']}' is already borrowed")
    book["available"] = False
    return {"message": f"You borrowed '{book['title']}'", "book": book}


@app.post("/books/{book_id}/return")
def return_book(book_id: int):
    book = find_book(book_id)
    if book["available"]:
        raise HTTPException(status_code=409, detail=f"'{book['title']}' was not borrowed")
    book["available"] = True
    return {"message": f"Thanks for returning '{book['title']}'", "book": book}


# ---------------------------------------------------------------------
#  SECTION 8: DELETE (protected by a header)
# ---------------------------------------------------------------------
@app.delete("/books/{book_id}")
def delete_book(book_id: int, x_api_key: Optional[str] = Header(None)):
    """Needs the header  x-api-key: secret123  (401 without it)."""
    if x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="Missing or wrong x-api-key header")
    book = find_book(book_id)
    del books[book_id]
    return {"message": f"Deleted '{book['title']}'"}