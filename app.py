"""Book Alchemy: a Flask and SQLAlchemy digital library."""

import hmac
import os
import secrets
from datetime import date
from pathlib import Path

from flask import Flask, abort, flash, redirect, render_template, request, session, url_for
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

from data_models import Author, Book, db


def csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(32)
    return session["csrf_token"]


def parse_date(value, label, required=False):
    if not value:
        if required:
            raise ValueError(f"{label} is required.")
        return None
    try:
        result = date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"Please enter a valid {label.lower()}.") from exc
    if result > date.today():
        raise ValueError(f"{label} cannot be in the future.")
    return result


def parse_rating(value):
    if not value:
        return None
    try:
        rating = int(value)
    except ValueError as exc:
        raise ValueError("Rating must be a whole number from 1 to 10.") from exc
    if not 1 <= rating <= 10:
        raise ValueError("Rating must be a whole number from 1 to 10.")
    return rating


def create_app(test_config=None):
    application = Flask(__name__)
    basedir = Path(__file__).resolve().parent
    application.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
        SQLALCHEMY_DATABASE_URI=f"sqlite:///{(basedir / 'data/library.sqlite').as_posix()}",
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        MAX_CONTENT_LENGTH=64 * 1024,
    )
    if test_config:
        application.config.update(test_config)
    (basedir / "data").mkdir(exist_ok=True)
    db.init_app(application)
    application.jinja_env.globals["csrf_token"] = csrf_token

    @application.before_request
    def protect_forms():
        if request.method == "POST":
            expected = session.get("csrf_token", "")
            actual = request.form.get("csrf_token", "")
            if not expected or not hmac.compare_digest(expected, actual):
                abort(400, description="This form has expired. Reload the page and try again.")

    @application.get("/")
    def home():
        query = request.args.get("search", "").strip()
        sort = request.args.get("sort", "title")
        statement = db.select(Book).join(Author).options(joinedload(Book.author))
        if query:
            statement = statement.where(Book.title.icontains(query, autoescape=True))
        if sort == "author":
            statement = statement.order_by(func.lower(Author.name), func.lower(Book.title), Book.id)
        else:
            sort = "title"
            statement = statement.order_by(func.lower(Book.title), Book.id)
        books = db.session.scalars(statement).all()
        authors = db.session.scalars(db.select(Author).order_by(func.lower(Author.name))).all()
        total_books = db.session.scalar(db.select(func.count()).select_from(Book))
        return render_template("home.html", books=books, authors=authors, search=query,
                               sort=sort, total_books=total_books)

    @application.route("/add_author", methods=["GET", "POST"])
    def add_author():
        if request.method == "POST":
            try:
                name = request.form.get("name", "").strip()
                if not name or len(name) > 200:
                    raise ValueError("Enter an author name of 1 to 200 characters.")
                birth = parse_date(request.form.get("birthdate", ""), "Birth date", required=True)
                death = parse_date(request.form.get("date_of_death", ""), "Date of death")
                if death and death < birth:
                    raise ValueError("Date of death cannot be before birth date.")
                author = Author(name=name, birth_date=birth, date_of_death=death)
                db.session.add(author)
                db.session.commit()
                flash(f'Author "{name}" added successfully.', "success")
                return redirect(url_for("add_author"))
            except ValueError as exc:
                flash(str(exc), "error")
                return render_template("add_author.html", values=request.form), 400
        return render_template("add_author.html", values={})

    @application.route("/add_book", methods=["GET", "POST"])
    def add_book():
        authors = db.session.scalars(db.select(Author).order_by(func.lower(Author.name))).all()
        if request.method == "POST":
            try:
                title = request.form.get("title", "").strip()
                if not title or len(title) > 300:
                    raise ValueError("Enter a book title of 1 to 300 characters.")
                isbn = request.form.get("isbn", "").replace("-", "").replace(" ", "").upper()
                if not ((len(isbn) == 13 and isbn.isascii() and isbn.isdigit()) or
                        (len(isbn) == 10 and isbn[:9].isascii() and isbn[:9].isdigit()
                         and (isbn[-1].isdigit() or isbn[-1] == "X"))):
                    raise ValueError("ISBN must contain 10 or 13 digits (ISBN-10 may end in X).")
                try:
                    year = int(request.form.get("publication_year", ""))
                except ValueError as exc:
                    raise ValueError("Enter a valid publication year.") from exc
                if not 1 <= year <= date.today().year + 1:
                    raise ValueError("Enter a valid publication year.")
                try:
                    author_id = int(request.form.get("author_id", ""))
                except ValueError as exc:
                    raise ValueError("Please select an existing author.") from exc
                if db.session.get(Author, author_id) is None:
                    raise ValueError("Please select an existing author.")
                book = Book(title=title, isbn=isbn, publication_year=year,
                            author_id=author_id, rating=parse_rating(request.form.get("rating", "")))
                db.session.add(book)
                db.session.commit()
                flash(f'Book "{title}" added successfully.', "success")
                return redirect(url_for("add_book"))
            except (ValueError, IntegrityError) as exc:
                db.session.rollback()
                message = "A book with this ISBN already exists." if isinstance(exc, IntegrityError) else str(exc)
                flash(message, "error")
                return render_template("add_book.html", authors=authors, values=request.form), 400
        return render_template("add_book.html", authors=authors, values={})

    @application.get("/book/<int:book_id>")
    def book_detail(book_id):
        return render_template("book_detail.html", book=db.get_or_404(Book, book_id))

    @application.get("/author/<int:author_id>")
    def author_detail(author_id):
        return render_template("author_detail.html", author=db.get_or_404(Author, author_id))

    @application.post("/book/<int:book_id>/delete")
    def delete_book(book_id):
        book = db.get_or_404(Book, book_id)
        title = book.title
        db.session.delete(book)
        db.session.commit()
        flash(f'Book "{title}" deleted successfully.', "success")
        return redirect(url_for("home"))

    @application.post("/author/<int:author_id>/delete")
    def delete_author(author_id):
        author = db.get_or_404(Author, author_id)
        name = author.name
        db.session.delete(author)
        db.session.commit()
        flash(f'Author "{name}" and their books deleted successfully.', "success")
        return redirect(url_for("home"))

    @application.post("/book/<int:book_id>/rate")
    def rate_book(book_id):
        book = db.get_or_404(Book, book_id)
        try:
            book.rating = parse_rating(request.form.get("rating", ""))
        except ValueError as exc:
            flash(str(exc), "error")
            return render_template("book_detail.html", book=book), 400
        db.session.commit()
        flash("Book rating saved.", "success")
        return redirect(url_for("book_detail", book_id=book.id))

    @application.errorhandler(404)
    @application.errorhandler(400)
    def friendly_error(error):
        return render_template("error.html", error=error), error.code

    with application.app_context():
        db.create_all()
    return application


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5002)
