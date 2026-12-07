"""Add six authors and eight books through the application's form routes."""

import re

from app import app
from data_models import Author, Book, db

AUTHORS = [
    ("Jane Austen", "1775-12-16", "1817-07-18"),
    ("George Orwell", "1903-06-25", "1950-01-21"),
    ("J. R. R. Tolkien", "1892-01-03", "1973-09-02"),
    ("Mary Shelley", "1797-08-30", "1851-02-01"),
    ("Franz Kafka", "1883-07-03", "1924-06-03"),
    ("Virginia Woolf", "1882-01-25", "1941-03-28"),
]
BOOKS = [
    ("Pride and Prejudice", "9780141439518", 1813, "Jane Austen", 9),
    ("Emma", "9780141439587", 1815, "Jane Austen", 8),
    ("1984", "9780451524935", 1949, "George Orwell", 10),
    ("Animal Farm", "9780451526342", 1945, "George Orwell", 9),
    ("The Hobbit", "9780547928227", 1937, "J. R. R. Tolkien", 10),
    ("Frankenstein", "9780141439471", 1818, "Mary Shelley", 8),
    ("The Trial", "9780805209990", 1925, "Franz Kafka", 8),
    ("Mrs Dalloway", "9780156628709", 1925, "Virginia Woolf", 9),
]


def form_post(client, path, values):
    page = client.get(path).get_data(as_text=True)
    token = re.search(r'name="csrf_token" value="([a-f0-9]+)"', page)
    if token is None:
        raise RuntimeError(f"Form token missing on {path}")
    response = client.post(path, data={**values, "csrf_token": token.group(1)})
    if response.status_code != 302:
        raise RuntimeError(f"Could not seed {path}: HTTP {response.status_code}")


def seed_library(application=app):
    with application.test_client() as client:
        for name, birth, death in AUTHORS:
            with application.app_context():
                exists = db.session.scalar(db.select(Author.id).where(Author.name == name))
            if not exists:
                form_post(client, "/add_author", {
                    "name": name, "birthdate": birth, "date_of_death": death,
                })
        for title, isbn, year, author_name, rating in BOOKS:
            with application.app_context():
                exists = db.session.scalar(db.select(Book.id).where(Book.isbn == isbn))
                author_id = db.session.scalar(db.select(Author.id).where(Author.name == author_name))
            if not exists:
                form_post(client, "/add_book", {
                    "title": title, "isbn": isbn, "publication_year": str(year),
                    "author_id": str(author_id), "rating": str(rating),
                })
    print("Demo library ready: six authors and eight books (existing records preserved).")


if __name__ == "__main__":
    seed_library()
