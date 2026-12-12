
import os
import json
import re
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq


# ==========================================
# 1. LOAD ENVIRONMENT VARIABLES
# ==========================================

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")

api_key = os.getenv("GROQ_API_KEY")
model_name = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")

if not api_key:
    raise ValueError("GROQ_API_KEY not found in .env file")

client = Groq(api_key=api_key)


# ==========================================
# 2. BRIEF GENERATION JSON SCHEMA
# ==========================================

BRIEF_SCHEMA = {
    "type": "object",
    "properties": {

        "project_title": {
            "type": "string"
        },

        "project_overview": {
            "type": "string"
        },

        "project_domain": {
            "type": "string"
        },

        "client_requirements": {
            "type": "array",
            "items": {
                "type": "string"
            }
        },

        "requirement_evidence": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "requirement": {
                        "type": "string"
                    },
                    "evidence_quote": {
                        "type": "string"
                    }
                },
                "required": [
                    "requirement",
                    "evidence_quote"
                ],
                "additionalProperties": False
            }
        },

        "unclear_requirements": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "requirement": {
                        "type": "string"
                    },
                    "clarification_needed": {
                        "type": "string"
                    }
                },
                "required": [
                    "requirement",
                    "clarification_needed"
                ],
                "additionalProperties": False
            }
        },

        "missing_information": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "topic": {
                        "type": "string"
                    },
                    "reason": {
                        "type": "string"
                    }
                },
                "required": [
                    "topic",
                    "reason"
                ],
                "additionalProperties": False
            }
        },

        "proposed_deliverables": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string"
                    },
                    "description": {
                        "type": "string"
                    },
                    "status": {
                        "type": "string",
                        "enum": ["proposed"]
                    }
                },
                "required": [
                    "name",
                    "description",
                    "status"
                ],
                "additionalProperties": False
            }
        },

        "clarification_questions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "question": {
                        "type": "string"
                    },
                    "priority": {
                        "type": "string",
                        "enum": ["high", "medium", "low"]
                    }
                },
                "required": [
                    "question",
                    "priority"
                ],
                "additionalProperties": False
            }
        },

        "unresolved_decisions": {
            "type": "array",
            "items": {
                "type": "string"
            }
        },

        "scope_notes": {
            "type": "array",
            "items": {
                "type": "string"
            }
        },

        "project_status": {
            "type": "string",
            "enum": [
                "ready_for_confirmation",
                "needs_clarification"
            ]
        }
    },

    "required": [
        "project_title",
        "project_overview",
        "project_domain",
        "client_requirements",
        "requirement_evidence",
        "unclear_requirements",
        "missing_information",
        "proposed_deliverables",
        "clarification_questions",
        "unresolved_decisions",
        "scope_notes",
        "project_status"
    ],

    "additionalProperties": False
}


# ==========================================
# 3. HELPER FUNCTIONS
# ==========================================

def normalize_text(value):
    """Normalize text for comparison."""
    return " ".join(str(value).casefold().split())


def is_valid_evidence(quote, original_text):
    """
    Check whether evidence exists in the original request.
    Allows differences in whitespace and capitalization.
    """

    if not quote or not original_text:
        return False

    return (
        normalize_text(quote)
        in normalize_text(original_text)
    )


def clean_string_list(values, field_name):
    """Validate and clean lists of strings."""

    if not isinstance(values, list):
        raise ValueError(f"{field_name} must be a list.")

    cleaned = []
    seen = set()

    for value in values:

        if not isinstance(value, str):
            raise ValueError(
                f"Items in {field_name} must be strings."
            )

        value = value.strip()

        if not value:
            continue

        normalized = normalize_text(value)

        if normalized not in seen:
            cleaned.append(value)
            seen.add(normalized)

    return cleaned


# ==========================================
# 4. MAIN BRIEF GENERATION FUNCTION
# ==========================================

def generate_brief(
    original_request,
    extraction_result,
    gap_result,
    question_result,
    deliverable_result,
    detected_domain=None
):

    # ======================================
    # 4A. INPUT VALIDATION
    # ======================================

    if not isinstance(original_request, str) or not original_request.strip():
        raise ValueError("Original request cannot be empty.")

    if not isinstance(extraction_result, dict):
        raise ValueError("Extraction result must be a dictionary.")

    if not isinstance(gap_result, dict):
        raise ValueError("Gap result must be a dictionary.")

    if not isinstance(question_result, dict):
        raise ValueError("Question result must be a dictionary.")

    if not isinstance(deliverable_result, dict):
        raise ValueError("Deliverable result must be a dictionary.")

    required_extraction_fields = [
        "requirements",
        "missing_information"
    ]

    for field in required_extraction_fields:

        if field not in extraction_result:
            raise ValueError(
                f"Missing extraction field: {field}"
            )

    if "questions" not in question_result:
        raise ValueError("Questions missing from question result.")

    if "deliverables" not in deliverable_result:
        raise ValueError("Deliverables missing from deliverable result.")

    # ======================================
    # 5. PREPARE REQUIREMENTS
    # ======================================

    stated_requirements = []
    unclear_requirements = []

    for item in extraction_result["requirements"]:

        if not isinstance(item, dict):
            continue

        requirement = item.get("requirement", "").strip()
        evidence_quote = item.get("evidence_quote", "")
        status = item.get("status", "").lower()

        if not requirement:
            continue

        if status == "stated":

            stated_requirements.append({
                "requirement": requirement,
                "evidence_quote": evidence_quote
            })

        elif status == "unclear":

            unclear_requirements.append({
                "requirement": requirement,
                "evidence_quote": evidence_quote
            })

    # ======================================
    # 6. VALIDATE ORIGINAL EVIDENCE
    # ======================================

    valid_requirement_evidence = []

    for item in stated_requirements:

        quote = item["evidence_quote"]

        if not quote:
            raise ValueError(
                "A stated requirement is missing its evidence quote: "
                + item["requirement"]
            )

        if not is_valid_evidence(quote, original_request):

            raise ValueError(
                "Evidence quote does not match the original request: "
                + quote
            )

        valid_requirement_evidence.append({
            "requirement": item["requirement"],
            "evidence_quote": quote
        })

    # ======================================
    # 7. PREPARE MISSING INFORMATION
    # ======================================

    missing_information = []

    for item in extraction_result["missing_information"]:

        if not isinstance(item, dict):
            continue

        topic = item.get("topic", "").strip()
        reason = item.get("reason", "").strip()

        if topic:

            missing_information.append({
                "topic": topic,
                "reason": reason
            })

    # ======================================
    # 8. PREPARE PROPOSED DELIVERABLES
    # ======================================

    proposed_deliverables = []

    for item in deliverable_result["deliverables"]:

        if item.get("status") != "proposed":
            continue

        proposed_deliverables.append({
            "name": item.get("name", ""),
            "description": item.get("description", ""),
            "status": "proposed"
        })

    # ======================================
    # 9. PREPARE QUESTIONS
    # ======================================

    clarification_questions = []

    for item in question_result["questions"]:

        question = item.get("question", "").strip()
        priority = item.get("priority", "medium")

        if question:

            clarification_questions.append({
                "question": question,
                "priority": priority
            })

    # ======================================
    # 10. PREPARE PROJECT GAPS
    # ======================================

    project_gaps = []

    for group_name in [
        "high_priority_gaps",
        "medium_priority_gaps",
        "low_priority_gaps"
    ]:

        for gap in gap_result.get(group_name, []):

            project_gaps.append({
                "topic": gap.get("topic", ""),
                "reason": gap.get("reason", ""),
                "category": gap.get("category", ""),
                "resolution_owner": gap.get("resolution_owner", "")
            })

    # ======================================
    # 11. PREPARE DELIVERABLE INFORMATION
    # ======================================

    deliverables_for_prompt = []

    for item in deliverable_result["deliverables"]:

        deliverables_for_prompt.append({
            "name": item.get("name", ""),
            "description": item.get("description", ""),
            "status": item.get("status", ""),
            "related_requirement": item.get("related_requirement", ""),
            "acceptance_criteria": item.get("acceptance_criteria", []),
            "unresolved_details": item.get("unresolved_details", [])
        })

    # ======================================
    # 12. BUILD AI PROMPT
    # ======================================

    prompt = f"""
You are a professional freelance project manager
and project documentation specialist.

Your task is to generate a clear, accurate and
professional project brief.

PROJECT DOMAIN:
{detected_domain or "Not specified"}

ORIGINAL CLIENT REQUEST:
{original_request}

EXTRACTED REQUIREMENTS:
{json.dumps(extraction_result, ensure_ascii=False)}

VALIDATED STATED REQUIREMENTS AND EVIDENCE:
{json.dumps(valid_requirement_evidence, ensure_ascii=False)}

UNCLEAR REQUIREMENTS:
{json.dumps(unclear_requirements, ensure_ascii=False)}

MISSING INFORMATION:
{json.dumps(missing_information, ensure_ascii=False)}

PROJECT GAPS:
{json.dumps(project_gaps, ensure_ascii=False)}

CLARIFICATION QUESTIONS:
{json.dumps(clarification_questions, ensure_ascii=False)}

GENERATED DELIVERABLES:
{json.dumps(deliverables_for_prompt, ensure_ascii=False)}

DELIVERABLE SCOPE NOTES:
{json.dumps(deliverable_result.get("scope_notes", []), ensure_ascii=False)}


========================================
RULE 1: PROJECT OVERVIEW
========================================

1. Write a concise overview of the requested project.

2. Preserve the client's original intent.

3. Do not introduce features that the client
   never requested.

4. Do not describe the project as completed.

5. Do not claim that the client has approved
   the generated brief.


========================================
RULE 2: CLIENT REQUIREMENTS
========================================

6. Include only requirements whose extraction
   status is "stated".

7. Do not include unclear or missing information
   as confirmed client requirements.

8. Use concise, clear descriptions.

9. Do not add implementation assumptions.


========================================
RULE 3: REQUIREMENT EVIDENCE
========================================

10. Preserve the exact evidence quotes provided
    in VALIDATED STATED REQUIREMENTS AND EVIDENCE.

11. Do not rewrite, paraphrase or invent evidence.

12. Every evidence quote must come from
    the original client request.


========================================
RULE 4: UNCLEAR REQUIREMENTS
========================================

13. Include requirements that need further
    clarification.

14. Explain what needs clarification.

15. Do not present unclear statements as confirmed
    project decisions.

16. Do not mix unclear requirements with
    missing information.


========================================
RULE 5: MISSING INFORMATION
========================================

17. Include information that the client has
    not supplied.

18. Keep missing information separate from
    unclear requirements.

19. Do not invent answers for missing information.

20. Do not assume that every missing technical
    decision must be answered by the client.


========================================
RULE 6: PROPOSED DELIVERABLES
========================================

21. Include only deliverables whose status is
    "proposed".

22. Never present a proposed deliverable as
    client-approved work.

23. Keep descriptions concise.

24. Do not add new proposed deliverables.


========================================
RULE 7: CLARIFICATION QUESTIONS
========================================

25. Use the supplied clarification questions.

26. Preserve their priority.

27. Do not create additional questions.

28. Do not combine separate topics such as
    budget and launch timeline.

29. Do not repeat questions that ask the same thing.


========================================
RULE 8: UNRESOLVED DECISIONS
========================================

30. Include important decisions that remain
    unresolved based on project gaps and deliverables.

31. Do not include decisions that are already
    clearly stated in the original request.

32. Do not treat freelancer-owned technical
    decisions as client obligations.

33. Avoid duplicate decisions.


========================================
RULE 9: SCOPE NOTES
========================================

34. Include relevant scope notes from the
    deliverables and gap analysis.

35. Do not introduce unrelated scope items.

36. Keep notes short and practical.

37. Avoid repeating the same unresolved issue.


========================================
RULE 10: PROJECT STATUS
========================================

38. Use "needs_clarification" when important
    scope decisions or unclear requirements remain.

39. Use "ready_for_confirmation" only when
    the important project requirements are
    sufficiently clear and no important
    clarification is outstanding.

40. A generated brief is never automatically
    client-approved.

41. Return only valid JSON matching the schema.
"""

    # ======================================
    # 13. CALL GROQ API
    # ======================================

    response = client.chat.completions.create(

        model=model_name,

        messages=[
            {
                "role": "system",
                "content": (
                    "You are a precise project brief generator. "
                    "Preserve original client requirements, "
                    "separate stated, unclear and missing information, "
                    "and never present AI recommendations as approved."
                )
            },
            {
                "role": "user",
                "content": prompt
            }
        ],

        response_format={
            "type": "json_schema",
            "json_schema": {
                "name": "project_brief",
                "strict": True,
                "schema": BRIEF_SCHEMA
            }
        },

        temperature=0.1
    )

    # ======================================
    # 14. PARSE RESPONSE
    # ======================================

    result = json.loads(
        response.choices[0].message.content
    )

    # ======================================
    # 15. VALIDATE PROJECT TITLE AND OVERVIEW
    # ======================================

    result["project_title"] = result["project_title"].strip()
    result["project_overview"] = result["project_overview"].strip()

    if not result["project_title"]:
        raise ValueError("Project title cannot be empty.")

    if not result["project_overview"]:
        raise ValueError("Project overview cannot be empty.")

    # Keep the detected domain as the authoritative
    # domain supplied to the function.
    if detected_domain:
        result["project_domain"] = detected_domain

    result["project_domain"] = result["project_domain"].strip()

    # ======================================
    # 16. VALIDATE CLIENT REQUIREMENTS
    # ======================================

    result["client_requirements"] = clean_string_list(
        result["client_requirements"],
        "Client requirements"
    )

    allowed_requirements = {
        normalize_text(item["requirement"]): item["requirement"]
        for item in stated_requirements
    }

    for requirement in result["client_requirements"]:

        if normalize_text(requirement) not in allowed_requirements:

            raise ValueError(
                "Brief contains a requirement that was not "
                "classified as stated: " + requirement
            )

    # ======================================
    # 17. VALIDATE REQUIREMENT EVIDENCE
    # ======================================

    validated_evidence = []
    seen_evidence = set()

    for item in result["requirement_evidence"]:

        requirement = item["requirement"].strip()
        quote = item["evidence_quote"].strip()

        normalized_requirement = normalize_text(requirement)

        if normalized_requirement not in allowed_requirements:
            raise ValueError(
                "Evidence refers to an unknown stated requirement: "
                + requirement
            )

        if not is_valid_evidence(quote, original_request):
            raise ValueError(
                "Invalid evidence quote in final brief: " + quote
            )

        key = (
            normalized_requirement,
            normalize_text(quote)
        )

        if key in seen_evidence:
            continue

        seen_evidence.add(key)

        validated_evidence.append({
            "requirement": allowed_requirements[normalized_requirement],
            "evidence_quote": quote
        })

    result["requirement_evidence"] = validated_evidence

    # Ensure every stated requirement has evidence
    evidence_requirements = {
        normalize_text(item["requirement"])
        for item in validated_evidence
    }

    for requirement in result["client_requirements"]:

        if normalize_text(requirement) not in evidence_requirements:

            raise ValueError(
                "Missing original evidence for requirement: "
                + requirement
            )

    # ======================================
    # 18. VALIDATE UNCLEAR REQUIREMENTS
    # ======================================

    validated_unclear = []

    allowed_unclear = {
        normalize_text(item["requirement"]): item["requirement"]
        for item in unclear_requirements
    }

    seen_unclear = set()

    for item in result["unclear_requirements"]:

        requirement = item["requirement"].strip()
        clarification = item["clarification_needed"].strip()

        key = normalize_text(requirement)

        if key not in allowed_unclear:
            raise ValueError(
                "Brief contains an unknown unclear requirement: "
                + requirement
            )

        if not clarification:
            raise ValueError(
                "Clarification explanation cannot be empty."
            )

        if key in seen_unclear:
            continue

        seen_unclear.add(key)

        validated_unclear.append({
            "requirement": allowed_unclear[key],
            "clarification_needed": clarification
        })

    result["unclear_requirements"] = validated_unclear

    # ======================================
    # 19. VALIDATE MISSING INFORMATION
    # ======================================

    allowed_missing = {
        normalize_text(item["topic"]): item
        for item in missing_information
    }

    validated_missing = []
    seen_missing = set()

    for item in result["missing_information"]:

        topic = item["topic"].strip()
        reason = item["reason"].strip()

        key = normalize_text(topic)

        if key not in allowed_missing:
            raise ValueError(
                "Brief contains an unknown missing-information topic: "
                + topic
            )

        if key in seen_missing:
            continue

        seen_missing.add(key)

        validated_missing.append({
            "topic": allowed_missing[key]["topic"],
            "reason": reason or allowed_missing[key]["reason"]
        })

    result["missing_information"] = validated_missing

    # ======================================
    # 20. VALIDATE PROPOSED DELIVERABLES
    # ======================================

    allowed_proposals = {
        normalize_text(item["name"]): item
        for item in proposed_deliverables
    }

    validated_proposals = []
    seen_proposals = set()

    for item in result["proposed_deliverables"]:

        name = item["name"].strip()
        description = item["description"].strip()

        key = normalize_text(name)

        if key not in allowed_proposals:
            raise ValueError(
                "Brief contains an unapproved proposed deliverable: "
                + name
            )

        if key in seen_proposals:
            continue

        seen_proposals.add(key)

        validated_proposals.append({
            "name": allowed_proposals[key]["name"],
            "description": description or allowed_proposals[key]["description"],
            "status": "proposed"
        })

    result["proposed_deliverables"] = validated_proposals

    # ======================================
    # 21. VALIDATE QUESTIONS
    # ======================================

    allowed_questions = {
        normalize_text(item["question"]): item
        for item in clarification_questions
    }

    validated_questions = []
    seen_questions = set()

    for item in result["clarification_questions"]:

        question = item["question"].strip()
        key = normalize_text(question)

        if key not in allowed_questions:
            raise ValueError(
                "Brief contains an unknown clarification question: "
                + question
            )

        if key in seen_questions:
            continue

        seen_questions.add(key)

        validated_questions.append({
            "question": allowed_questions[key]["question"],
            "priority": allowed_questions[key]["priority"]
        })

    result["clarification_questions"] = validated_questions

    # ======================================
    # 22. VALIDATE UNRESOLVED DECISIONS
    # ======================================

    result["unresolved_decisions"] = clean_string_list(
        result["unresolved_decisions"],
        "Unresolved decisions"
    )

    # ======================================
    # 23. VALIDATE SCOPE NOTES
    # ======================================

    result["scope_notes"] = clean_string_list(
        result["scope_notes"],
        "Scope notes"
    )

    # ======================================
    # 24. VALIDATE PROJECT STATUS
    # ======================================

    important_gaps = [
        gap for gap in project_gaps
        if gap.get("resolution_owner") in ["client", "either"]
        and gap.get("topic")
    ]

    has_unclear_requirements = len(unclear_requirements) > 0

    has_important_gaps = len(important_gaps) > 0

    has_questions = len(clarification_questions) > 0

    # A conservative status rule:
    # important unresolved decisions mean clarification is needed.
    if (
        has_unclear_requirements
        or has_important_gaps
        or has_questions
        or missing_information
    ):

        result["project_status"] = "needs_clarification"

    else:

        result["project_status"] = "ready_for_confirmation"

    return result


# ==========================================
# 25. TEST THE COMPLETE BRIEF PIPELINE
# ==========================================

if __name__ == "__main__":

    from requirement_extraction import extract_requirements
    from gap_analysis import analyze_gaps
    from question_generation import generate_questions
    from deliverables_generation import generate_deliverables

    client_request = """
    I need a website for my clothing business.
    Customers should browse products and order online.
    Make it modern and mobile-friendly.
    """

    detected_domain = "Web Development"

    print("\nSTEP 1: Extracting requirements...\n")

    extraction_result = extract_requirements(
        client_request,
        detected_domain
    )

    print("\nSTEP 2: Analyzing project gaps...\n")

    gap_result = analyze_gaps(
        extraction_result,
        client_request
    )

    print("\nSTEP 3: Generating clarification questions...\n")

    question_result = generate_questions(
        original_request=client_request,
        extraction_result=extraction_result,
        gap_result=gap_result,
        detected_domain=detected_domain
    )

    print("\nSTEP 4: Generating deliverables...\n")

    deliverable_result = generate_deliverables(
        original_request=client_request,
        extraction_result=extraction_result,
        gap_result=gap_result,
        question_result=question_result,
        detected_domain=detected_domain
    )

    print("\nSTEP 5: Generating final project brief...\n")

    brief_result = generate_brief(
        original_request=client_request,
        extraction_result=extraction_result,
        gap_result=gap_result,
        question_result=question_result,
        deliverable_result=deliverable_result,
        detected_domain=detected_domain
    )

    print("\nFINAL PROJECT BRIEF:\n")

    print(
        json.dumps(
            brief_result,
            indent=4,
            ensure_ascii=False
        )
    )

    # ======================================
    # DISPLAY BRIEF SECTIONS
    # ======================================

    print("\n" + "=" * 60)
    print("BRIEFREADY - PROJECT BRIEF")
    print("=" * 60)

    print("\nPROJECT TITLE:")
    print(brief_result["project_title"])

    print("\nPROJECT DOMAIN:")
    print(brief_result["project_domain"])

    print("\nPROJECT OVERVIEW:")
    print(brief_result["project_overview"])

    print("\nCLIENT REQUIREMENTS:")

    for item in brief_result["client_requirements"]:
        print("-", item)

    print("\nORIGINAL REQUIREMENT EVIDENCE:")

    for item in brief_result["requirement_evidence"]:
        print("-", item["requirement"])
        print("  Original quote:", item["evidence_quote"])

    print("\nUNCLEAR REQUIREMENTS:")

    for item in brief_result["unclear_requirements"]:
        print("-", item["requirement"])
        print("  Clarification needed:", item["clarification_needed"])

    print("\nMISSING INFORMATION:")

    for item in brief_result["missing_information"]:
        print("-", item["topic"])
        print("  Reason:", item["reason"])

    print("\nPROPOSED DELIVERABLES:")

    for item in brief_result["proposed_deliverables"]:
        print("-", item["name"])
        print("  Status:", item["status"])
        print("  Description:", item["description"])

    print("\nCLARIFICATION QUESTIONS:")

    for index, item in enumerate(
        brief_result["clarification_questions"],
        start=1
    ):
        print(
            f"{index}. {item['question']} "
            f"[{item['priority']}]"
        )

    print("\nUNRESOLVED DECISIONS:")

    for item in brief_result["unresolved_decisions"]:
        print("-", item)

    print("\nSCOPE NOTES:")

    for item in brief_result["scope_notes"]:
        print("-", item)

    print("\nPROJECT STATUS:")
    print(brief_result["project_status"])

    print("\n" + "=" * 60)
    print("BRIEF GENERATION TEST COMPLETED")
    print("=" * 60)
