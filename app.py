import os
from datetime import date
from flask import Flask, render_template, redirect, url_for, request, flash
from flask_login import login_user, login_required, logout_user, current_user
from extensions import db, login_manager
from models import User, Book, Member, Transaction
from forms import LoginForm, BookForm, MemberForm, BorrowForm

def create_app():
    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-secret-change-me")
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///library.db"
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

    db.init_app(app)
    login_manager.init_app(app)

    with app.app_context():
        db.create_all()

    # -------- Routes --------
    @app.route("/")
    def index():
        if current_user.is_authenticated:
            return redirect(url_for("dashboard"))
        return render_template("index.html")

    # Auth
    @app.route("/login", methods=["GET", "POST"])
    def login():
        form = LoginForm()
        if form.validate_on_submit():
            user = User.query.filter_by(username=form.username.data).first()
            if user and user.check_password(form.password.data):
                login_user(user)
                flash("Welcome back!", "success")
                return redirect(url_for("dashboard"))
            flash("Invalid username or password", "danger")
        return render_template("login.html", form=form)

    @app.route("/logout")
    @login_required
    def logout():
        logout_user()
        flash("Logged out.", "info")
        return redirect(url_for("login"))

    # Dashboard
    @app.route("/dashboard")
    @login_required
    def dashboard():
        total_books = db.session.query(db.func.sum(Book.total_copies)).scalar() or 0
        available_books = db.session.query(db.func.sum(Book.available_copies)).scalar() or 0
        member_count = Member.query.count()
        borrowed_count = Transaction.query.filter_by(status="Borrowed").count()
        recent_tx = (
            Transaction.query.order_by(Transaction.id.desc()).limit(10).all()
        )
        return render_template(
            "dashboard.html",
            total_books=total_books,
            available_books=available_books,
            member_count=member_count,
            borrowed_count=borrowed_count,
            recent_tx=recent_tx,
        )

    # ----- Books -----
    @app.route("/books")
    @login_required
    def books_list():
        q = request.args.get("q", "").strip()
        query = Book.query
        if q:
            like = f"%{q}%"
            query = query.filter(
                db.or_(Book.title.ilike(like), Book.author.ilike(like), Book.category.ilike(like))
            )
        books = query.order_by(Book.title.asc()).all()
        return render_template("books/list.html", books=books, q=q)

    @app.route("/books/add", methods=["GET", "POST"])
    @login_required
    def books_add():
        form = BookForm()
        if form.validate_on_submit():
            b = Book(
                title=form.title.data,
                author=form.author.data,
                category=form.category.data or None,
                total_copies=form.total_copies.data,
                available_copies=form.total_copies.data,
            )
            db.session.add(b)
            db.session.commit()
            flash("Book added.", "success")
            return redirect(url_for("books_list"))
        return render_template("books/form.html", form=form, mode="Add")

    @app.route("/books/<int:book_id>/edit", methods=["GET", "POST"])
    @login_required
    def books_edit(book_id):
        book = Book.query.get_or_404(book_id)
        form = BookForm(obj=book)
        if form.validate_on_submit():
            delta = form.total_copies.data - book.total_copies
            # Adjust available copies by change in total (don't go below 0)
            book.available_copies = max(0, book.available_copies + delta)
            book.title = form.title.data
            book.author = form.author.data
            book.category = form.category.data or None
            book.total_copies = form.total_copies.data
            db.session.commit()
            flash("Book updated.", "success")
            return redirect(url_for("books_list"))
        return render_template("books/form.html", form=form, mode="Edit")

    @app.route("/books/<int:book_id>/delete", methods=["POST"])
    @login_required
    def books_delete(book_id):
        book = Book.query.get_or_404(book_id)
        if Transaction.query.filter_by(book_id=book.id, status="Borrowed").first():
            flash("Cannot delete: book currently borrowed.", "warning")
            return redirect(url_for("books_list"))
        db.session.delete(book)
        db.session.commit()
        flash("Book deleted.", "info")
        return redirect(url_for("books_list"))

    # ----- Members -----
    @app.route("/members")
    @login_required
    def members_list():
        q = request.args.get("q", "").strip()
        query = Member.query
        if q:
            like = f"%{q}%"
            query = query.filter(
                db.or_(Member.name.ilike(like), Member.email.ilike(like), Member.phone.ilike(like))
            )
        members = query.order_by(Member.name.asc()).all()
        return render_template("members/list.html", members=members, q=q)

    @app.route("/members/add", methods=["GET", "POST"])
    @login_required
    def members_add():
        form = MemberForm()
        if form.validate_on_submit():
            m = Member(name=form.name.data, email=form.email.data, phone=form.phone.data or None)
            db.session.add(m)
            db.session.commit()
            flash("Member added.", "success")
            return redirect(url_for("members_list"))
        return render_template("members/form.html", form=form, mode="Add")

    @app.route("/members/<int:member_id>/edit", methods=["GET", "POST"])
    @login_required
    def members_edit(member_id):
        member = Member.query.get_or_404(member_id)
        form = MemberForm(obj=member)
        if form.validate_on_submit():
            member.name = form.name.data
            member.email = form.email.data
            member.phone = form.phone.data or None
            db.session.commit()
            flash("Member updated.", "success")
            return redirect(url_for("members_list"))
        return render_template("members/form.html", form=form, mode="Edit")

    @app.route("/members/<int:member_id>/delete", methods=["POST"])
    @login_required
    def members_delete(member_id):
        member = Member.query.get_or_404(member_id)
        if Transaction.query.filter_by(member_id=member.id, status="Borrowed").first():
            flash("Cannot delete: member has borrowed books.", "warning")
            return redirect(url_for("members_list"))
        db.session.delete(member)
        db.session.commit()
        flash("Member deleted.", "info")
        return redirect(url_for("members_list"))

    # ----- Transactions (Borrow/Return) -----
    @app.route("/transactions", methods=["GET", "POST"])
    @login_required
    def transactions_list():
        form = BorrowForm()
        # choices: only books with available copies; all members
        form.book_id.choices = [
            (b.id, f"{b.title} — {b.author} (Avail: {b.available_copies})")
            for b in Book.query.filter(Book.available_copies > 0).order_by(Book.title.asc()).all()
        ]
        form.member_id.choices = [
            (m.id, f"{m.name} ({m.email})") for m in Member.query.order_by(Member.name.asc()).all()
        ]

        if form.validate_on_submit():
            book = Book.query.get(form.book_id.data)
            member = Member.query.get(form.member_id.data)
            if not book or not member:
                flash("Invalid selection.", "danger")
            elif book.available_copies <= 0:
                flash("Book not available.", "warning")
            else:
                book.available_copies -= 1
                tx = Transaction(book_id=book.id, member_id=member.id, status="Borrowed")
                db.session.add(tx)
                db.session.commit()
                flash("Book borrowed.", "success")
                return redirect(url_for("transactions_list"))

        txs = (
            Transaction.query.order_by(Transaction.id.desc()).all()
        )
        return render_template("transactions/list.html", form=form, transactions=txs)

    @app.route("/transactions/<int:tx_id>/return", methods=["POST"])
    @login_required
    def transactions_return(tx_id):
        tx = Transaction.query.get_or_404(tx_id)
        if tx.status == "Returned":
            flash("Already returned.", "info")
            return redirect(url_for("transactions_list"))
        book = Book.query.get(tx.book_id)
        tx.status = "Returned"
        tx.return_date = date.today()
        if book:
            book.available_copies += 1
        db.session.commit()
        flash("Book returned.", "success")
        return redirect(url_for("transactions_list"))

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(debug=True)
