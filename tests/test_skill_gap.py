from types import SimpleNamespace

from app.services.skill_gap import analyze_skill_gap


def requirement(name, required_level, priority):
    return SimpleNamespace(
        skill=SimpleNamespace(name=name),
        required_level=required_level,
        priority=priority,
    )


def test_skill_gap_matches_by_proficiency_and_weights_priority():
    result = analyze_skill_gap(
        [
            requirement("Python", 2, 1),
            requirement("SQL", 1, 2),
            requirement("Visualization", 2, 3),
        ],
        {"Python": 2, "SQL": 1, "Visualization": 1},
    )

    assert result["matched"] == [
        {"name": "Python", "proficiency": 2},
        {"name": "SQL", "proficiency": 1},
    ]
    assert result["missing"] == [
        {"name": "Visualization", "required_level": 2, "priority": 3}
    ]
    assert result["percentage"] == 83


def test_empty_career_requirements_have_zero_match():
    assert analyze_skill_gap([], {}) == {"matched": [], "missing": [], "percentage": 0}
