# =====================================================================
#  CAIE COURSE - ASSIGNMENT 4: BASIC FASTAPI APP
#  Built with : Python + FastAPI + Uvicorn
#  How to run : uvicorn main:app --reload
#  Open       : http://127.0.0.1:8000        (root endpoint)
#               http://127.0.0.1:8000/docs   (automatic interactive docs)
#  Test also  : Postman (GET and POST requests)
# =====================================================================


# ---------------------------------------------------------------------
#  SECTION 1: IMPORTS AND APP
# ---------------------------------------------------------------------
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

# "app" is the name used in the run command:  uvicorn main:app --reload
#                                              (file) ^    ^ (variable)
app = FastAPI(
    title="Basic FastAPI App",
    description="My first small API: a welcome message, path and query parameters, and a POST endpoint.",
    version="1.0",
)


# ---------------------------------------------------------------------
#  SECTION 2: ROOT ENDPOINT  ->  GET /
# ---------------------------------------------------------------------
@app.get("/")
def home():
    """Welcome message - proves the API is running."""
    return {"message": "Hello, FastAPI"}


# ---------------------------------------------------------------------
#  SECTION 3: PATH PARAMETER  ->  GET /greet/{name}
# ---------------------------------------------------------------------
# The value is part of the URL itself:  /greet/Kavitha
@app.get("/greet/{name}")
def greet(name: str):
    """Greets the person whose name is in the URL path."""
    return {"message": f"Hello, {name}! Welcome to FastAPI."}


# ---------------------------------------------------------------------
#  SECTION 4: QUERY PARAMETERS  ->  GET /add?a=5&b=3
# ---------------------------------------------------------------------
# Values come after the ? in the URL. The type hint "float" makes FastAPI
# check them: /add?a=abc&b=3 is rejected automatically with error 422.
# Missing a or b? Also a clear 422 error, because both are required.
@app.get("/add")
def add(a: float, b: float):
    """Adds two numbers given as query parameters."""
    return {"a": a, "b": b, "sum": a + b}


# ---------------------------------------------------------------------
#  SECTION 5: OPTIONAL QUERY PARAMETER WITH A DEFAULT  ->  GET /square
# ---------------------------------------------------------------------
# If "number" is missing, the default 2 is used instead of an error.
@app.get("/square")
def square(number: int = Query(2, description="Number to square (default 2)")):
    """Returns the square of a number; uses 2 if none is given."""
    return {"number": number, "square": number * number}


# ---------------------------------------------------------------------
#  SECTION 6: POST WITH A JSON BODY  ->  POST /students
# ---------------------------------------------------------------------
# A POST sends data in the request BODY (as JSON), not in the URL.
# The pydantic model describes and validates the shape of that JSON.
class Student(BaseModel):
    name: str = Field(min_length=1, examples=["Priya"])
    mark: int = Field(ge=0, le=100, examples=[92])     # must be 0 to 100


students = []       # simple in-memory list (cleared when the server restarts)


def get_grade(mark):
    if mark >= 90:
        return "A"
    elif mark >= 80:
        return "B"
    elif mark >= 70:
        return "C"
    elif mark >= 60:
        return "D"
    return "E"


@app.post("/students", status_code=201)
def add_student(student: Student):
    """Adds a student and returns their grade (201 = created)."""
    record = {"id": len(students) + 1, "name": student.name,
              "mark": student.mark, "grade": get_grade(student.mark)}
    students.append(record)
    return record


@app.get("/students")
def list_students():
    """Lists every student added so far."""
    return {"count": len(students), "students": students}


@app.get("/students/{student_id}")
def get_student(student_id: int):
    """Returns one student, or a clear 404 error if the id doesn't exist."""
    for s in students:
        if s["id"] == student_id:
            return s
    raise HTTPException(status_code=404, detail=f"Student {student_id} not found")