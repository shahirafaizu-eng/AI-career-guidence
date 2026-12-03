from flask_wtf import FlaskForm
from wtforms import SelectField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length


class AssessmentForm(FlaskForm):
    education = StringField("Education", validators=[DataRequired(), Length(max=255)])
    interests = TextAreaField("Interests", validators=[DataRequired(), Length(min=10, max=1500)])
    skills = TextAreaField("Skills", validators=[DataRequired(), Length(min=2, max=1500)])
    experience_level = SelectField(
        "Experience level",
        choices=[
            ("beginner", "Beginner"),
            ("intermediate", "Intermediate"),
            ("advanced", "Advanced"),
        ],
        validators=[DataRequired()],
    )
    career_goals = TextAreaField("Career goals", validators=[DataRequired(), Length(min=10, max=1500)])
    submit = SubmitField("Get career guidance")
