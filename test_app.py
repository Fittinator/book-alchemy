"""Integration tests use a fresh, isolated in-memory database for each test."""

import re
import unittest

from sqlalchemy.exc import IntegrityError

from app import create_app
from data_models import Author, Book, db
from seed_data import seed_library


class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app({
            "TESTING": True, "SECRET_KEY": "test-only-key",
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        })
        self.client = self.app.test_client()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.engine.dispose()

    def post(self, url, values, form_url=None, follow=True):
        page = self.client.get(form_url or url).get_data(as_text=True)
        token = re.search(r'name="csrf_token" value="([a-f0-9]+)"', page)
        self.assertIsNotNone(token, page)
        return self.client.post(url, data={**values, "csrf_token": token.group(1)},
                                follow_redirects=follow)

    def author(self, name="Example Author"):
        response = self.post("/add_author", {"name": name, "birthdate": "1900-01-01"})
        self.assertEqual(response.status_code, 200)
        with self.app.app_context():
            return db.session.scalar(db.select(Author.id).where(Author.name == name))

    def book(self, author_id, title="A Book", isbn="9780141439518", year="2000"):
        response = self.post("/add_book", {
            "title": title, "isbn": isbn, "publication_year": year,
            "author_id": str(author_id),
        })
        self.assertEqual(response.status_code, 200, response.get_data(as_text=True))
        with self.app.app_context():
            return db.session.scalar(db.select(Book.id).where(Book.isbn == isbn))

    def count(self, model):
        with self.app.app_context():
            return db.session.scalar(db.select(db.func.count()).select_from(model))

    def test_empty_library_and_author_required_hint(self):
        self.assertIn(b"Your next chapter starts here", self.client.get("/").data)
        self.assertIn(b"Add an author first", self.client.get("/add_book").data)

    def test_author_create_dates_and_success_message(self):
        response = self.post("/add_author", {
            "name": "Test Writer", "birthdate": "1900-01-01", "date_of_death": "1980-12-31",
        })
        self.assertIn(b"added successfully", response.data)
        with self.app.app_context():
            author = db.session.scalar(db.select(Author))
            self.assertEqual(author.birth_date.isoformat(), "1900-01-01")
            self.assertEqual(author.date_of_death.isoformat(), "1980-12-31")
            self.assertIn("Test Writer", repr(author))

    def test_author_invalid_dates_names_and_lifetimes(self):
        for values in [
            {"name": " ", "birthdate": "1900-01-01"},
            {"name": "Writer", "birthdate": "invalid"},
            {"name": "Writer", "birthdate": "2999-01-01"},
            {"name": "Writer", "birthdate": "1900-01-01", "date_of_death": "1800-01-01"},
        ]:
            with self.subTest(values=values):
                self.assertEqual(self.post("/add_author", values).status_code, 400)
        self.assertEqual(self.count(Author), 0)

    def test_add_book_relationship_cover_and_details(self):
        author_id = self.author()
        book_id = self.book(author_id, isbn="978-0-141-43951-8")
        # ISBN normalization removes formatting in the stored value.
        with self.app.app_context():
            book = db.session.scalar(db.select(Book))
            book_id = book.id
            self.assertEqual(book.author.name, "Example Author")
            self.assertEqual(book.isbn, "9780141439518")
            self.assertIn("covers.openlibrary.org/b/isbn/9780141439518", book.cover_url)
        self.assertIn(b"A Book", self.client.get(f"/book/{book_id}").data)
        self.assertIn(b"A Book", self.client.get(f"/author/{author_id}").data)

    def test_invalid_isbn_year_rating_or_author_rejected(self):
        author_id = self.author()
        valid = {"title": "Book", "isbn": "9780141439518", "publication_year": "2000",
                 "author_id": str(author_id)}
        for patch in [
            {"isbn": "abc"}, {"publication_year": "x"}, {"publication_year": "0"},
            {"publication_year": "9999"}, {"author_id": "999"}, {"author_id": ""},
            {"rating": "11"}, {"rating": "2.5"}, {"title": " "},
        ]:
            with self.subTest(patch=patch):
                self.assertEqual(self.post("/add_book", {**valid, **patch}).status_code, 400)
        self.assertEqual(self.count(Book), 0)

    def test_duplicate_isbn_does_not_create_book(self):
        author_id = self.author()
        self.book(author_id)
        response = self.post("/add_book", {
            "title": "Duplicate", "isbn": "9780141439518", "publication_year": "2000",
            "author_id": str(author_id),
        })
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"ISBN already exists", response.data)
        self.assertEqual(self.count(Book), 1)

    def test_title_and_author_sorting(self):
        author_z = self.author("Zoe")
        author_a = self.author("Alice")
        self.book(author_z, "Alpha", "9780141439518")
        self.book(author_a, "Zebra", "9780451524935")
        page = self.client.get("/?sort=title").get_data(as_text=True)
        self.assertLess(page.index(">Alpha</a>"), page.index(">Zebra</a>"))
        page = self.client.get("/?sort=author").get_data(as_text=True)
        self.assertLess(page.index(">Zebra</a>"), page.index(">Alpha</a>"))

    def test_case_insensitive_search_and_no_results(self):
        self.book(self.author(), "The Hobbit")
        page = self.client.get("/?search=HOBbit&sort=author").get_data(as_text=True)
        self.assertIn(">The Hobbit</a>", page)
        self.assertIn('value="author" selected', page)
        self.assertIn(b"No books match your search", self.client.get("/?search=zzz").data)
        self.assertIn(b"No books match your search", self.client.get("/?search=%25").data)

    def test_saved_html_is_escaped(self):
        self.book(self.author(), "<script>alert(1)</script>")
        page = self.client.get("/").get_data(as_text=True)
        self.assertIn("&lt;script&gt;", page)
        self.assertNotIn("<script>alert(1)</script>", page)

    def test_delete_book_preserves_other_books_and_author(self):
        author_id = self.author()
        first = self.book(author_id)
        second = self.book(author_id, "Second", "9780451524935")
        self.assertEqual(self.client.get(f"/book/{first}/delete").status_code, 405)
        response = self.post(f"/book/{first}/delete", {}, form_url="/")
        self.assertIn(b"deleted successfully", response.data)
        self.assertEqual(self.count(Book), 1)
        self.assertEqual(self.count(Author), 1)
        self.assertEqual(self.client.get(f"/book/{second}").status_code, 200)

    def test_author_delete_cascades_only_their_books(self):
        first_author = self.author("One")
        second_author = self.author("Two")
        self.book(first_author)
        self.book(first_author, "Second", "9780451524935")
        other_book = self.book(second_author, "Other", "9780547928227")
        self.assertEqual(self.client.get(f"/author/{first_author}/delete").status_code, 405)
        self.post(f"/author/{first_author}/delete", {}, form_url="/")
        self.assertEqual(self.count(Author), 1)
        self.assertEqual(self.count(Book), 1)
        self.assertEqual(self.client.get(f"/book/{other_book}").status_code, 200)

    def test_ratings_boundaries_rejection_and_removal(self):
        book_id = self.book(self.author())
        url = f"/book/{book_id}"
        for rating in ["1", "10"]:
            self.assertEqual(self.post(url + "/rate", {"rating": rating}, url).status_code, 200)
        for rating in ["0", "11", "1.5"]:
            self.assertEqual(self.post(url + "/rate", {"rating": rating}, url).status_code, 400)
        with self.app.app_context():
            self.assertEqual(db.session.get(Book, book_id).rating, 10)
        self.post(url + "/rate", {"rating": ""}, url)
        with self.app.app_context():
            self.assertIsNone(db.session.get(Book, book_id).rating)

    def test_unknown_details_and_delete_are_404(self):
        self.author()
        self.assertEqual(self.client.get("/book/999").status_code, 404)
        self.assertEqual(self.client.get("/author/999").status_code, 404)
        self.assertEqual(self.post("/book/999/delete", {}, form_url="/").status_code, 404)

    def test_post_requires_form_token(self):
        response = self.client.post("/add_author", data={"name": "Unsafe", "birthdate": "1900-01-01"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.count(Author), 0)

    def test_foreign_key_constraint_is_enforced(self):
        with self.app.app_context():
            db.session.add(Book(title="Orphan", isbn="9780141439518", publication_year=2000,
                                author_id=999))
            with self.assertRaises(IntegrityError):
                db.session.commit()
            db.session.rollback()

    def test_seed_uses_routes_and_is_repeatable(self):
        seed_library(self.app)
        seed_library(self.app)
        self.assertEqual(self.count(Author), 6)
        self.assertEqual(self.count(Book), 8)


if __name__ == "__main__":
    unittest.main()
