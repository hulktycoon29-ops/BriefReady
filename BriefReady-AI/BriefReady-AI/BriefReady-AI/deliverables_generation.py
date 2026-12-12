
import os
import json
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
# 2. DELIVERABLE JSON SCHEMA
# ==========================================

DELIVERABLE_SCHEMA = {
    "type": "object",
    "properties": {
        "deliverables": {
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
                        "enum": ["stated", "proposed"]
                    },
                    "related_requirement": {
                        "type": "string"
                    },
                    "acceptance_criteria": {
                        "type": "array",
                        "items": {
                            "type": "string"
                        }
                    },
                    "unresolved_details": {
                        "type": "array",
                        "items": {
                            "type": "string"
                        }
                    }
                },
                "required": [
                    "name",
                    "description",
                    "status",
                    "related_requirement",
                    "acceptance_criteria",
                    "unresolved_details"
                ],
                "additionalProperties": False
            }
        },
        "scope_notes": {
            "type": "array",
            "items": {
                "type": "string"
            }
        },
        "overall_summary": {
            "type": "string"
        }
    },
    "required": [
        "deliverables",
        "scope_notes",
        "overall_summary"
    ],
    "additionalProperties": False
}


# ==========================================
# 3. HELPER FUNCTIONS
# ==========================================

def normalize_text(value):
    """Normalize text for comparison and duplicate checking."""
    return " ".join(str(value).casefold().split())


def clean_string_list(values, field_name):
    """Validate and clean a list of non-empty strings."""

    if not isinstance(values, list):
        raise ValueError(f"{field_name} must be a list.")

    cleaned = []

    for value in values:

        if not isinstance(value, str):
            raise ValueError(
                f"Every item in {field_name} must be a string."
            )

        value = value.strip()

        if value and value not in cleaned:
            cleaned.append(value)

    return cleaned


# ==========================================
# 4. MAIN DELIVERABLE GENERATION FUNCTION
# ==========================================

def generate_deliverables(
    original_request,
    extraction_result,
    gap_result,
    question_result,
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

    if "requirements" not in extraction_result:
        raise ValueError("Requirements are missing from extraction result.")

    if "missing_information" not in extraction_result:
        raise ValueError("Missing information is absent from extraction result.")

    if "questions" not in question_result:
        raise ValueError("Questions are missing from question result.")

    if not isinstance(extraction_result["requirements"], list):
        raise ValueError("Requirements must be a list.")

    if not isinstance(extraction_result["missing_information"], list):
        raise ValueError("Missing information must be a list.")

    if not isinstance(question_result["questions"], list):
        raise ValueError("Questions must be a list.")

    # ======================================
    # 5. SEPARATE STATED AND UNCLEAR REQUIREMENTS
    # ======================================

    stated_requirements = []
    unclear_requirements = []

    for item in extraction_result["requirements"]:

        if not isinstance(item, dict):
            continue

        requirement = item.get("requirement", "").strip()
        status = item.get("status", "").lower()
        evidence_quote = item.get("evidence_quote", "")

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

    if not stated_requirements:
        raise ValueError(
            "No stated requirements were found. "
            "Cannot generate stated deliverables."
        )

    # Only exact extracted requirement labels can support
    # a deliverable marked as stated.
    allowed_stated_requirements = {
        normalize_text(item["requirement"]): item["requirement"]
        for item in stated_requirements
    }

    # ======================================
    # 6. PREPARE PROJECT GAPS
    # ======================================

    gap_information = []

    gap_groups = [
        "high_priority_gaps",
        "medium_priority_gaps",
        "low_priority_gaps"
    ]

    for group_name in gap_groups:

        for gap in gap_result.get(group_name, []):

            if not isinstance(gap, dict):
                continue

            gap_information.append({
                "topic": gap.get("topic", ""),
                "reason": gap.get("reason", ""),
                "category": gap.get("category", ""),
                "resolution_owner": gap.get("resolution_owner", "")
            })

    clarification_information = gap_result.get(
        "clarification_needed", []
    )

    # ======================================
    # 7. PREPARE QUESTIONS
    # ======================================

    clarification_questions = []

    for item in question_result["questions"]:

        if not isinstance(item, dict):
            continue

        clarification_questions.append({
            "question": item.get("question", ""),
            "topic": item.get("topic", ""),
            "priority": item.get("priority", "")
        })

    # ======================================
    # 8. BUILD THE PROMPT
    # ======================================

    prompt = f"""
You are an experienced freelance project manager
and project scope analyst.

Your job is to generate a carefully controlled list
of project deliverables.

PROJECT DOMAIN:
{detected_domain or "Not specified"}

ORIGINAL CLIENT REQUEST:
{original_request}

STATED REQUIREMENTS:
{json.dumps(stated_requirements, ensure_ascii=False)}

UNCLEAR REQUIREMENTS:
{json.dumps(unclear_requirements, ensure_ascii=False)}

MISSING INFORMATION:
{json.dumps(extraction_result["missing_information"], ensure_ascii=False)}

PROJECT GAPS:
{json.dumps(gap_information, ensure_ascii=False)}

UNCLEAR STATEMENTS:
{json.dumps(clarification_information, ensure_ascii=False)}

CLIENT CLARIFICATION QUESTIONS:
{json.dumps(clarification_questions, ensure_ascii=False)}


========================================
RULE 1: STATED DELIVERABLES
========================================

1. A stated deliverable must be directly supported
   by a stated requirement.

2. Use the exact requirement text from the stated
   requirements in related_requirement.

3. Do not treat an unclear requirement as a confirmed
   deliverable.

4. Do not invent additional functionality.

5. Multiple closely related requirements may be
   grouped into one logical deliverable.

6. Do not create unnecessary separate deliverables
   for every sentence.


========================================
RULE 2: PROPOSED DELIVERABLES
========================================

7. Proposed deliverables are optional recommendations
   made by the AI, not client-approved work.

8. Generate zero, one or at most TWO proposed
   deliverables.

9. Only recommend additions that are genuinely useful
   for this particular project.

10. Do not propose generic extras just to fill the list.

11. Examples of features that must not be assumed
    include:
    - Search engine optimization
    - Analytics
    - Customer accounts
    - Admin dashboards
    - Content management systems
    - Payment gateway integrations
    - Shipping integrations
    - Inventory management systems
    - Maintenance contracts

12. These may be proposed only when there is a
    clear reason to recommend them. They must
    remain clearly labelled proposed.

13. For every proposed deliverable, related_requirement
    must be an empty string.


========================================
RULE 3: ACCEPTANCE CRITERIA
========================================

14. Acceptance criteria must describe observable
    outcomes that can be checked after completion.

15. Include a criterion only when the original
    request provides enough information to support it.

16. Do not invent:
    - Numerical targets
    - Screen dimensions
    - Performance benchmarks
    - Testing standards
    - Technical implementation details
    - Unrequested functionality

17. Do not turn a general description into a
    detailed technical specification.

18. If a requirement is too vague for objective
    testing, return an empty acceptance_criteria array.

19. For example:

    Client says:
    "Customers should browse products and order online."

    Reasonable criteria:
    - Customers can browse products.
    - Customers can place orders online.

    Do not add:
    - Customer account registration
    - Credit card payment integration
    - Shipping automation
    - Inventory synchronization

20. A mobile-friendly requirement does not specify
    exact screen sizes or breakpoints. Do not invent them.


========================================
RULE 4: UNRESOLVED DETAILS
========================================

21. Include only decisions relevant to the deliverable
    that have not yet been specified.

22. Keep implementation decisions separate from
    the requested outcome.

23. Online ordering remains a stated outcome even
    when payment methods and shipping arrangements
    are unknown.

24. Do not mark an explicitly requested outcome
    as unresolved simply because implementation
    details are missing.


========================================
RULE 5: SCOPE NOTES
========================================

25. Scope notes should contain important unresolved
    project decisions.

26. Use actual project gaps and unclear requirements
    as the source of these notes.

27. Avoid unrelated recommendations.

28. Do not include SEO, maintenance or analytics
    decisions unless they are relevant to an identified
    project requirement or gap.

29. Avoid repeating the same issue in different words.

30. Keep scope notes concise and useful.


========================================
RULE 6: OUTPUT QUALITY
========================================

31. Preserve the client's actual intent.

32. Use simple and professional language.

33. Avoid duplicate deliverables.

34. Do not claim that proposed work has been approved.

35. Do not create a deliverable for a missing feature
    merely because it is common in this domain.

36. Return only valid JSON matching the required schema.
"""

    # ======================================
    # 9. CALL GROQ API
    # ======================================

    response = client.chat.completions.create(

        model=model_name,

        messages=[
            {
                "role": "system",
                "content": (
                    "You are a conservative project scope analyst. "
                    "Preserve client intent, avoid invented features, "
                    "and distinguish stated requirements from "
                    "optional AI recommendations."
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
                "name": "deliverable_generation",
                "strict": True,
                "schema": DELIVERABLE_SCHEMA
            }
        },

        temperature=0.1
    )

    # ======================================
    # 10. PARSE RESPONSE
    # ======================================

    result = json.loads(
        response.choices[0].message.content
    )

    # ======================================
    # 11. VALIDATE RESPONSE STRUCTURE
    # ======================================

    if not isinstance(result.get("deliverables"), list):
        raise ValueError("Deliverables must be a list.")

    if not isinstance(result.get("scope_notes"), list):
        raise ValueError("Scope notes must be a list.")

    if not isinstance(result.get("overall_summary"), str):
        raise ValueError("Overall summary must be a string.")

    # ======================================
    # 12. VALIDATE INDIVIDUAL DELIVERABLES
    # ======================================

    validated_deliverables = []

    seen_names = set()

    for item in result["deliverables"]:

        name = item["name"].strip()
        description = item["description"].strip()
        status = item["status"]
        related_requirement = item["related_requirement"].strip()

        if not name:
            raise ValueError("Deliverable name cannot be empty.")

        if not description:
            raise ValueError(
                f"Deliverable description cannot be empty: {name}"
            )

        if status not in ["stated", "proposed"]:
            raise ValueError(
                f"Invalid deliverable status: {status}"
            )

        # Remove duplicate deliverable names
        normalized_name = normalize_text(name)

        if normalized_name in seen_names:
            continue

        seen_names.add(normalized_name)

        # ==================================
        # 12A. VALIDATE STATED DELIVERABLES
        # ==================================

        if status == "stated":

            normalized_requirement = normalize_text(
                related_requirement
            )

            if normalized_requirement not in allowed_stated_requirements:

                raise ValueError(
                    f"Stated deliverable '{name}' is not linked "
                    "to an extracted stated requirement."
                )

            # Restore the exact original extracted requirement
            related_requirement = allowed_stated_requirements[
                normalized_requirement
            ]

        # ==================================
        # 12B. VALIDATE PROPOSED DELIVERABLES
        # ==================================

        elif status == "proposed":

            if related_requirement:
                raise ValueError(
                    f"Proposed deliverable '{name}' must not "
                    "claim to be linked to a client-approved requirement."
                )

        # ==================================
        # 12C. VALIDATE ACCEPTANCE CRITERIA
        # ==================================

        acceptance_criteria = clean_string_list(
            item["acceptance_criteria"],
            f"Acceptance criteria for {name}"
        )

        # ==================================
        # 12D. VALIDATE UNRESOLVED DETAILS
        # ==================================

        unresolved_details = clean_string_list(
            item["unresolved_details"],
            f"Unresolved details for {name}"
        )

        validated_deliverables.append({
            "name": name,
            "description": description,
            "status": status,
            "related_requirement": related_requirement,
            "acceptance_criteria": acceptance_criteria,
            "unresolved_details": unresolved_details
        })

    result["deliverables"] = validated_deliverables

    # ======================================
    # 13. LIMIT PROPOSED DELIVERABLES
    # ======================================

    proposed_count = sum(
        1
        for item in validated_deliverables
        if item["status"] == "proposed"
    )

    if proposed_count > 2:
        raise ValueError(
            "More than 2 proposed deliverables were generated. "
            "Please review the AI output."
        )

    # ======================================
    # 14. CLEAN SCOPE NOTES
    # ======================================

    result["scope_notes"] = clean_string_list(
        result["scope_notes"],
        "Scope notes"
    )

    if len(result["scope_notes"]) > 8:
        result["scope_notes"] = result["scope_notes"][:8]

    result["overall_summary"] = result["overall_summary"].strip()

    if not result["overall_summary"]:
        raise ValueError("Overall summary cannot be empty.")

    return result


# ==========================================
# 15. TEST THE COMPLETE DELIVERABLE PIPELINE
# ==========================================

if __name__ == "__main__":

    from requirement_extraction import extract_requirements
    from gap_analysis import analyze_gaps
    from question_generation import generate_questions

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

    print("\nSTEP 4: Generating project deliverables...\n")

    deliverable_result = generate_deliverables(
        original_request=client_request,
        extraction_result=extraction_result,
        gap_result=gap_result,
        question_result=question_result,
        detected_domain=detected_domain
    )

    print("\nDELIVERABLE GENERATION RESULT:\n")

    print(
        json.dumps(
            deliverable_result,
            indent=4,
            ensure_ascii=False
        )
    )

    print("\nDELIVERABLE SUMMARY:\n")

    for index, item in enumerate(
        deliverable_result["deliverables"],
        start=1
    ):

        print(f"{index}. {item['name']}")
        print("Status:", item["status"])
        print("Description:", item["description"])
        print("Related requirement:", item["related_requirement"])

        print("\nAcceptance criteria:")

        if item["acceptance_criteria"]:

            for criterion in item["acceptance_criteria"]:
                print(" -", criterion)

        else:
            print(" - Not yet defined")

        print("\nUnresolved details:")

        if item["unresolved_details"]:

            for detail in item["unresolved_details"]:
                print(" -", detail)

        else:
            print(" - None")

        print("-" * 55)

    print("\nSCOPE NOTES:")

    for note in deliverable_result["scope_notes"]:
        print("-", note)

    print("\nDELIVERABLE GENERATION TEST COMPLETED.")
