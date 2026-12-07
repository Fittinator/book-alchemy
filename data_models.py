"""Database models for the digital library."""

import sqlite3

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import event
from sqlalchemy.engine import Engine

db = SQLAlchemy()


@event.listens_for(Engine, "connect")
def enable_sqlite_foreign_keys(connection, _record):
    if isinstance(connection, sqlite3.Connection):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


class Author(db.Model):
    __tablename__ = "authors"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(200), nullable=False)
    birth_date = db.Column(db.Date, nullable=False)
    date_of_death = db.Column(db.Date)
    books = db.relationship("Book", back_populates="author", cascade="all, delete-orphan")

    def __repr__(self):
        return f"Author(id={self.id}, name={self.name!r})"

    def __str__(self):
        return self.name


class Book(db.Model):
    __tablename__ = "books"
    __table_args__ = (
        db.CheckConstraint("rating IS NULL OR rating BETWEEN 1 AND 10", name="valid_rating"),
        db.CheckConstraint("publication_year > 0", name="positive_year"),
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    isbn = db.Column(db.String(13), unique=True, nullable=False)
    title = db.Column(db.String(300), nullable=False)
    publication_year = db.Column(db.Integer, nullable=False)
    author_id = db.Column(db.Integer, db.ForeignKey("authors.id"), nullable=False)
    rating = db.Column(db.Integer)
    author = db.relationship("Author", back_populates="books")

    @property
    def cover_url(self):
        return f"https://covers.openlibrary.org/b/isbn/{self.isbn}-M.jpg?default=false"

    def __repr__(self):
        return f"Book(id={self.id}, title={self.title!r})"

    def __str__(self):
        return self.title
