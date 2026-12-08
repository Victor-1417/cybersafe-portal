import re

from flask_wtf import FlaskForm
from wtforms import BooleanField, EmailField, PasswordField, StringField, SubmitField
from wtforms.validators import DataRequired, Email, EqualTo, Length, ValidationError

from ..models import User


class RegisterForm(FlaskForm):
    name = StringField("Full name", validators=[DataRequired(), Length(min=2, max=120)])
    email = EmailField("Email address", validators=[DataRequired(), Email(), Length(max=255)])
    password = PasswordField("Password", validators=[DataRequired(), Length(min=8, max=128)])
    confirm = PasswordField("Confirm password", validators=[
        DataRequired(), EqualTo("password", message="Passwords don't match.")])
    submit = SubmitField("Create account")

    def validate_email(self, field):
        existing = User.query.filter_by(email=field.data.strip().lower()).first()
        if existing and existing.email_verified:
            raise ValidationError("An account with this email already exists.")

    def validate_password(self, field):
        if not re.search(r"[A-Za-z]", field.data) or not re.search(r"\d", field.data):
            raise ValidationError("Use at least one letter and one number.")


class LoginForm(FlaskForm):
    email = EmailField("Email address", validators=[DataRequired(), Email()])
    password = PasswordField("Password", validators=[DataRequired()])
    remember = BooleanField("Keep me logged in")
    submit = SubmitField("Log in")


class ForgotForm(FlaskForm):
    email = EmailField("Email address", validators=[DataRequired(), Email(), Length(max=255)])
    submit = SubmitField("Send reset link")


class ResetForm(FlaskForm):
    password = PasswordField("New password", validators=[DataRequired(), Length(min=8, max=128)])
    confirm = PasswordField("Confirm new password", validators=[
        DataRequired(), EqualTo("password", message="Passwords don't match.")])
    submit = SubmitField("Set new password")

    def validate_password(self, field):
        if not re.search(r"[A-Za-z]", field.data) or not re.search(r"\d", field.data):
            raise ValidationError("Use at least one letter and one number.")


class VerifyForm(FlaskForm):
    code = StringField("6-digit code", validators=[DataRequired(), Length(min=6, max=7)])
    submit = SubmitField("Verify email")
