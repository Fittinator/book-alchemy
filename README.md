# Book Alchemy

A personal digital library built with Flask, Flask-SQLAlchemy and SQLite for the
Masterschool Book Alchemy assignment.

## Features

- Add authors with birth and optional death dates.
- Add books with an ISBN, publication year, existing author and optional rating.
- Display book covers using the Open Library Covers API, with a local fallback.
- Search book titles and sort by title or author name.
- View book and author detail pages.
- Delete books using POST requests. Authors are retained when a single book is deleted.
- Delete an author and all their books through a separate POST action.
- Add, update or remove a rating from 1 to 10.
- Validate forms and protect POST requests with session-based CSRF tokens.

Bonus exercises 1–4 are implemented. The optional AI recommendation service
(bonus 5) is not connected; it requires a separately configured AI API account.

## Installation

Python 3.10 or newer:

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
python -m pip install -r requirements.txt
python seed_data.py
python -m flask --app app run --host=0.0.0.0 --port=5002
```

Open `http://localhost:5002`. In Codio, use **Open Website in Browser**.
The database is created automatically at `data/library.sqlite` using an absolute
path derived from the app location.

On Windows systems which cannot load the optional SQLAlchemy binary extension,
use its officially supported pure Python installation:

```powershell
$env:DISABLE_SQLALCHEMY_CEXT = '1'
python -m pip install --no-binary=SQLAlchemy -r requirements.txt
```

Set the `SECRET_KEY` environment variable to a persistent random secret when
running a shared deployment. Without it, each app process generates a random key.
Do not commit a real secret or a personal database. `.env` and SQLite data files
are ignored by Git.

## Sample library and tests

`python seed_data.py` creates six authors and eight books through `/add_author`
and `/add_book`, including valid form tokens. It preserves existing data and
can be run repeatedly without duplicating the sample records.

```bash
python -m unittest -v
```

The integration tests use separate in-memory databases and do not modify the
saved library. They cover forms, validation, sorting, literal title search,
escaped HTML, ratings, POST-only deletion, cascading author deletion and seeding.

## Project files

- `app.py`: app factory, routes and form validation.
- `data_models.py`: Author/Book models and relationships.
- `templates/`, `static/`: responsive interface and cover fallback.
- `seed_data.py`: repeatable sample data via routes.
- `test_app.py`: integration tests.

## References

- [Flask-SQLAlchemy quickstart](https://flask-sqlalchemy.palletsprojects.com/en/stable/quickstart/)
- [Open Library Covers API](https://openlibrary.org/dev/docs/api/covers)
- [SQLAlchemy installation options](https://docs.sqlalchemy.org/en/21/intro.html)
