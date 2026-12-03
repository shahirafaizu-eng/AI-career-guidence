def create_roadmap_steps(career, student_levels):
    requirements = sorted(career.skills, key=lambda item: (item.priority, item.skill.name))
    foundation = []
    practice = []
    for requirement in requirements:
        proficiency = student_levels.get(requirement.skill.name, 0)
        if proficiency >= requirement.required_level:
            continue
        item = {
            "skill_name": requirement.skill.name,
            "title": f"Build {requirement.skill.name} skills",
            "description": (
                f"Study the core concepts of {requirement.skill.name}, then complete guided exercises "
                f"that build toward level {requirement.required_level}."
            ),
        }
        (foundation if requirement.priority == 1 else practice).append(item)

    steps = []
    for item in foundation:
        steps.append({"stage": 1, **item})
    for item in practice:
        steps.append({"stage": 2, **item})
    steps.append(
        {
            "stage": 3,
            "skill_name": None,
            "title": f"Create a {career.title} portfolio project",
            "description": (
                f"Build a small, original project that demonstrates your current skills for "
                f"{career.title}. Document your decisions and what you learned."
            ),
        }
    )
    return steps
