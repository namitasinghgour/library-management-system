from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, IntegerField, SelectField
from wtforms.validators import InputRequired, Length, Email, NumberRange

# --- Auth ---
class LoginForm(FlaskForm):
    username = StringField("Username", validators=[InputRequired(), Length(min=3, max=50)])
    password = PasswordField("Password", validators=[InputRequired(), Length(min=3, max=128)])
    submit = SubmitField("Login")


# --- Books ---
class BookForm(FlaskForm):
    title = StringField("Title", validators=[InputRequired(), Length(min=1, max=150)])
    author = StringField("Author", validators=[InputRequired(), Length(min=1, max=100)])
    category = StringField("Category")
    total_copies = IntegerField("Total Copies", validators=[InputRequired(), NumberRange(min=1)])
    submit = SubmitField("Save")


# --- Members ---
class MemberForm(FlaskForm):
    name = StringField("Name", validators=[InputRequired(), Length(min=1, max=80)])
    email = StringField("Email", validators=[InputRequired(), Email(), Length(max=120)])
    phone = StringField("Phone", validators=[Length(max=20)])
    submit = SubmitField("Save")


# --- Borrow ---
class BorrowForm(FlaskForm):
    book_id = SelectField("Book", coerce=int, validators=[InputRequired()])
    member_id = SelectField("Member", coerce=int, validators=[InputRequired()])
    submit = SubmitField("Borrow")
