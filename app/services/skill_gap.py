def analyze_skill_gap(requirements, student_levels):
    matched = []
    missing = []
    total_weight = 0
    matched_weight = 0

    for requirement in requirements:
        skill_name = requirement.skill.name
        required_level = requirement.required_level
        weight = {1: 3, 2: 2}.get(requirement.priority, 1)
        proficiency = student_levels.get(skill_name)
        is_matched = proficiency is not None and proficiency >= required_level
        total_weight += weight
        if is_matched:
            matched_weight += weight
            matched.append({"name": skill_name, "proficiency": proficiency})
        else:
            missing.append(
                {
                    "name": skill_name,
                    "required_level": required_level,
                    "priority": requirement.priority,
                }
            )

    percentage = round(matched_weight * 100 / total_weight) if total_weight else 0
    return {"matched": matched, "missing": missing, "percentage": percentage}
