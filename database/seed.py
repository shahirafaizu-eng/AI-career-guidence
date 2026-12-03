from app import create_app
from app.models import Career, CareerSkill, LearningResource, Skill
from extensions import db


CAREER_DATA = (
    (
        "Data Analyst",
        "Data and Analytics",
        "Turn data into clear findings that support product and business decisions.",
        {
            "SQL": (2, 1),
            "Python": (2, 1),
            "Data visualization": (2, 1),
            "Statistics": (2, 2),
        },
    ),
    (
        "Backend Developer",
        "Software Engineering",
        "Design and build the server-side systems that power web and mobile applications.",
        {
            "Python": (2, 1),
            "REST APIs": (2, 1),
            "SQL": (2, 1),
            "Git": (1, 2),
        },
    ),
    (
        "Frontend Developer",
        "Software Engineering",
        "Create accessible, responsive interfaces for web applications.",
        {
            "HTML and CSS": (2, 1),
            "JavaScript": (2, 1),
            "Accessibility": (1, 2),
            "Git": (1, 2),
        },
    ),
    (
        "Cybersecurity Analyst",
        "Security",
        "Help organizations identify, investigate, and reduce security risks.",
        {
            "Networking": (2, 1),
            "Linux": (2, 1),
            "Security fundamentals": (2, 1),
            "Python": (1, 2),
        },
    ),
    (
        "UX Designer",
        "Design",
        "Research user needs and shape useful, understandable digital experiences.",
        {
            "User research": (2, 1),
            "Prototyping": (2, 1),
            "Accessibility": (1, 2),
            "Visual design": (2, 2),
        },
    ),
)

RESOURCE_DATA = (
    (
        "Python Tutorial",
        "https://docs.python.org/3/tutorial/",
        "The official Python tutorial and language reference.",
        "Programming",
        "Python",
    ),
    (
        "PostgreSQL SQL Tutorial",
        "https://www.postgresql.org/docs/current/tutorial.html",
        "Official PostgreSQL introduction to relational databases and SQL.",
        "Data and Databases",
        "SQL",
    ),
    (
        "MDN JavaScript Guide",
        "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide",
        "A detailed guide to the JavaScript language.",
        "Web Development",
        "JavaScript",
    ),
    (
        "OWASP Top 10",
        "https://owasp.org/www-project-top-ten/",
        "An awareness document for common web application security risks.",
        "Security",
        "Security fundamentals",
    ),
    (
        "W3C Web Accessibility Initiative",
        "https://www.w3.org/WAI/fundamentals/",
        "Foundational guidance on making web content accessible.",
        "Design",
        "Accessibility",
    ),
)


def seed_database():
    for title, category, summary, required_skills in CAREER_DATA:
        career = db.session.scalar(db.select(Career).where(Career.title == title))
        if career is None:
            career = Career(title=title, category=category, summary=summary)
            db.session.add(career)
            db.session.flush()

        for skill_name, (required_level, priority) in required_skills.items():
            skill = db.session.scalar(db.select(Skill).where(Skill.name == skill_name))
            if skill is None:
                skill = Skill(name=skill_name)
                db.session.add(skill)
                db.session.flush()

            link = db.session.get(CareerSkill, (career.id, skill.id))
            if link is None:
                db.session.add(
                    CareerSkill(
                        career_id=career.id,
                        skill_id=skill.id,
                        required_level=required_level,
                        priority=priority,
                    )
                )

    for title, url, description, category, skill_name in RESOURCE_DATA:
        resource = db.session.scalar(
            db.select(LearningResource).where(LearningResource.url == url)
        )
        if resource is None:
            skill = db.session.scalar(db.select(Skill).where(Skill.name == skill_name))
            db.session.add(
                LearningResource(
                    title=title,
                    url=url,
                    description=description,
                    category=category,
                    skill=skill,
                )
            )

    db.session.commit()


if __name__ == "__main__":
    app = create_app()
    with app.app_context():
        seed_database()
