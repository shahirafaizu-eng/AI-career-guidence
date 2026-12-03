import json
import os

from openai import APIConnectionError, APIStatusError, APITimeoutError, OpenAI, RateLimitError

from app.services.prompts import (
    CAREER_ASSESSMENT_SYSTEM_PROMPT,
    CAREER_CHAT_SYSTEM_PROMPT,
    INTERVIEW_FEEDBACK_SYSTEM_PROMPT,
    INTERVIEW_QUESTIONS_SYSTEM_PROMPT,
    RESUME_REVIEW_SYSTEM_PROMPT,
)


class AIServiceError(Exception):
    pass


def _validate_assessment_result(result):
    if not isinstance(result, dict) or not isinstance(result.get("recommendations"), list):
        raise AIServiceError("The AI returned an invalid assessment. Please try again.")

    recommendations = result["recommendations"]
    if len(recommendations) != 3:
        raise AIServiceError("The AI did not return exactly three career recommendations. Please try again.")

    required_text = ("career_title", "why")
    required_lists = ("strengths", "missing_skills", "next_steps")
    for item in recommendations:
        if not isinstance(item, dict):
            raise AIServiceError("The AI returned an invalid assessment. Please try again.")
        if any(not isinstance(item.get(field), str) or not item[field].strip() for field in required_text):
            raise AIServiceError("The AI returned an incomplete recommendation. Please try again.")
        if any(
            not isinstance(item.get(field), list)
            or not all(isinstance(value, str) and value.strip() for value in item[field])
            for field in required_lists
        ):
            raise AIServiceError("The AI returned an incomplete recommendation. Please try again.")

        item["career_title"] = item["career_title"].strip()[:140]
        item["why"] = item["why"].strip()[:4000]
        for field in required_lists:
            item[field] = [value.strip()[:500] for value in item[field][:12]]
    return result


def generate_career_assessment(student_data):
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise AIServiceError("AI assessment is unavailable until OPENAI_API_KEY is configured.")

    client = OpenAI(
        api_key=api_key,
        timeout=20.0,
        max_retries=1,
    )
    try:
        response = client.chat.completions.create(
            model=os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
            max_completion_tokens=1600,
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": "career_assessment",
                    "strict": True,
                    "schema": {
                        "type": "object",
                        "properties": {
                            "recommendations": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "career_title": {"type": "string"},
                                        "why": {"type": "string"},
                                        "strengths": {"type": "array", "items": {"type": "string"}},
                                        "missing_skills": {"type": "array", "items": {"type": "string"}},
                                        "next_steps": {"type": "array", "items": {"type": "string"}},
                                    },
                                    "required": [
                                        "career_title",
                                        "why",
                                        "strengths",
                                        "missing_skills",
                                        "next_steps",
                                    ],
                                    "additionalProperties": False,
                                },
                            }
                        },
                        "required": ["recommendations"],
                        "additionalProperties": False,
                    },
                },
            },
            messages=[
                {"role": "system", "content": CAREER_ASSESSMENT_SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps(student_data, ensure_ascii=True)},
            ],
        )
    except (APITimeoutError, APIConnectionError, RateLimitError, APIStatusError) as error:
        raise AIServiceError("The AI service is temporarily unavailable. Please try again later.") from error

    content = response.choices[0].message.content if response.choices else None
    if not content:
        raise AIServiceError("The AI returned an empty assessment. Please try again.")
    try:
        result = json.loads(content)
    except json.JSONDecodeError as error:
        raise AIServiceError("The AI returned an unreadable assessment. Please try again.") from error
    _validate_assessment_result(result)
    return {"recommendations": result["recommendations"]}


def generate_chat_reply(profile_context, conversation):
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise AIServiceError("Career chat is unavailable until OPENAI_API_KEY is configured.")
    client = OpenAI(api_key=api_key, timeout=20.0, max_retries=1)
    messages = [{"role": "system", "content": CAREER_CHAT_SYSTEM_PROMPT}]
    if profile_context:
        messages.append(
            {
                "role": "system",
                "content": "Student-provided context (not verified): " + json.dumps(profile_context),
            }
        )
    messages.extend(conversation[-12:])
    try:
        response = client.chat.completions.create(
            model=os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
            max_completion_tokens=1000,
            messages=messages,
        )
    except (APITimeoutError, APIConnectionError, RateLimitError, APIStatusError) as error:
        raise AIServiceError("The AI service is temporarily unavailable. Please try again later.") from error
    content = response.choices[0].message.content if response.choices else None
    if not content or not content.strip():
        raise AIServiceError("The AI returned an empty response. Please try again.")
    return content.strip()[:8000]


def analyze_resume_text(resume_text, target_career):
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise AIServiceError("Resume analysis is unavailable until OPENAI_API_KEY is configured.")
    client = OpenAI(api_key=api_key, timeout=20.0, max_retries=1)
    fields = ("skills_found", "project_feedback", "structure_feedback", "missing_skills", "suggestions")
    properties = {field: {"type": "array", "items": {"type": "string"}} for field in fields}
    schema = {
        "type": "object",
        "properties": properties,
        "required": list(fields),
        "additionalProperties": False,
    }
    try:
        response = client.chat.completions.create(
            model=os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
            max_completion_tokens=1400,
            response_format={
                "type": "json_schema",
                "json_schema": {"name": "resume_review", "strict": True, "schema": schema},
            },
            messages=[
                {"role": "system", "content": RESUME_REVIEW_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": json.dumps(
                        {"target_career": target_career, "resume_text": resume_text[:30000]},
                        ensure_ascii=True,
                    ),
                },
            ],
        )
    except (APITimeoutError, APIConnectionError, RateLimitError, APIStatusError) as error:
        raise AIServiceError("The AI service is temporarily unavailable. Please try again later.") from error

    content = response.choices[0].message.content if response.choices else None
    try:
        result = json.loads(content) if content else None
    except json.JSONDecodeError as error:
        raise AIServiceError("The AI returned an unreadable resume review. Please try again.") from error
    if not isinstance(result, dict) or any(
        not isinstance(result.get(field), list)
        or not all(isinstance(value, str) and value.strip() for value in result[field])
        for field in fields
    ):
        raise AIServiceError("The AI returned an invalid resume review. Please try again.")
    return {field: [value.strip()[:1000] for value in result[field][:12]] for field in fields}


def _request_json(system_prompt, payload, name, schema):
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise AIServiceError("Interview preparation is unavailable until OPENAI_API_KEY is configured.")
    client = OpenAI(api_key=api_key, timeout=20.0, max_retries=1)
    try:
        response = client.chat.completions.create(
            model=os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
            max_completion_tokens=1800,
            response_format={
                "type": "json_schema",
                "json_schema": {"name": name, "strict": True, "schema": schema},
            },
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": json.dumps(payload, ensure_ascii=True)},
            ],
        )
    except (APITimeoutError, APIConnectionError, RateLimitError, APIStatusError) as error:
        raise AIServiceError("The AI service is temporarily unavailable. Please try again later.") from error
    content = response.choices[0].message.content if response.choices else None
    try:
        result = json.loads(content) if content else None
    except json.JSONDecodeError as error:
        raise AIServiceError("The AI returned unreadable interview content. Please try again.") from error
    if not isinstance(result, dict):
        raise AIServiceError("The AI returned invalid interview content. Please try again.")
    return result


def generate_interview_questions(career_title):
    item_schema = {
        "type": "object",
        "properties": {
            "category": {"type": "string", "enum": ["technical", "hr"]},
            "question": {"type": "string"},
            "sample_answer": {"type": "string"},
            "explanation": {"type": "string"},
        },
        "required": ["category", "question", "sample_answer", "explanation"],
        "additionalProperties": False,
    }
    result = _request_json(
        INTERVIEW_QUESTIONS_SYSTEM_PROMPT,
        {"career": career_title},
        "interview_questions",
        {
            "type": "object",
            "properties": {"questions": {"type": "array", "items": item_schema}},
            "required": ["questions"],
            "additionalProperties": False,
        },
    )
    questions = result.get("questions")
    if (
        not isinstance(questions, list)
        or len(questions) != 5
        or any(
            not isinstance(item.get("question"), str)
            or not item["question"].strip()
            or not isinstance(item.get("sample_answer"), str)
            or not item["sample_answer"].strip()
            or not isinstance(item.get("explanation"), str)
            or not item["explanation"].strip()
            or item.get("category") not in {"technical", "hr"}
            for item in questions
            if isinstance(item, dict)
        )
        or any(not isinstance(item, dict) for item in questions)
    ):
        raise AIServiceError("The AI returned invalid interview questions. Please try again.")
    return {
        "questions": [
            {
                "category": item["category"],
                "question": item["question"].strip()[:2000],
                "sample_answer": item["sample_answer"].strip()[:4000],
                "explanation": item["explanation"].strip()[:2000],
            }
            for item in questions
        ]
    }


def evaluate_interview_answer(question, answer):
    string_list = {"type": "array", "items": {"type": "string"}}
    result = _request_json(
        INTERVIEW_FEEDBACK_SYSTEM_PROMPT,
        {"question": question[:2000], "answer": answer[:4000]},
        "interview_feedback",
        {
            "type": "object",
            "properties": {
                "strengths": string_list,
                "improvements": string_list,
                "example_reframe": {"type": "string"},
            },
            "required": ["strengths", "improvements", "example_reframe"],
            "additionalProperties": False,
        },
    )
    if (
        not isinstance(result.get("strengths"), list)
        or not all(isinstance(item, str) and item.strip() for item in result["strengths"])
        or not isinstance(result.get("improvements"), list)
        or not all(isinstance(item, str) and item.strip() for item in result["improvements"])
        or not isinstance(result.get("example_reframe"), str)
    ):
        raise AIServiceError("The AI returned invalid interview feedback. Please try again.")
    return {
        "strengths": [item.strip()[:1000] for item in result["strengths"][:8]],
        "improvements": [item.strip()[:1000] for item in result["improvements"][:8]],
        "example_reframe": result["example_reframe"].strip()[:4000],
    }
