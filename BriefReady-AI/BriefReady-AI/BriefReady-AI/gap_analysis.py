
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
# 2. GAP ANALYSIS JSON SCHEMA
# ==========================================

GAP_SCHEMA = {
    "type": "object",
    "properties": {

        "high_priority_gaps": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "topic": {"type": "string"},
                    "reason": {"type": "string"},
                    "category": {
                        "type": "string",
                        "enum": [
                            "functional",
                            "design",
                            "business",
                            "technical",
                            "operational"
                        ]
                    },
                    "resolution_owner": {
                        "type": "string",
                        "enum": [
                            "client",
                            "freelancer",
                            "either"
                        ]
                    },
                    "related_requirement": {
                        "type": "string"
                    }
                },
                "required": [
                    "topic",
                    "reason",
                    "category",
                    "resolution_owner",
                    "related_requirement"
                ],
                "additionalProperties": False
            }
        },

        "medium_priority_gaps": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "topic": {"type": "string"},
                    "reason": {"type": "string"},
                    "category": {
                        "type": "string",
                        "enum": [
                            "functional",
                            "design",
                            "business",
                            "technical",
                            "operational"
                        ]
                    },
                    "resolution_owner": {
                        "type": "string",
                        "enum": [
                            "client",
                            "freelancer",
                            "either"
                        ]
                    },
                    "related_requirement": {
                        "type": "string"
                    }
                },
                "required": [
                    "topic",
                    "reason",
                    "category",
                    "resolution_owner",
                    "related_requirement"
                ],
                "additionalProperties": False
            }
        },

        "low_priority_gaps": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "topic": {"type": "string"},
                    "reason": {"type": "string"},
                    "category": {
                        "type": "string",
                        "enum": [
                            "functional",
                            "design",
                            "business",
                            "technical",
                            "operational"
                        ]
                    },
                    "resolution_owner": {
                        "type": "string",
                        "enum": [
                            "client",
                            "freelancer",
                            "either"
                        ]
                    },
                    "related_requirement": {
                        "type": "string"
                    }
                },
                "required": [
                    "topic",
                    "reason",
                    "category",
                    "resolution_owner",
                    "related_requirement"
                ],
                "additionalProperties": False
            }
        },

        "clarification_needed": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "original_statement": {
                        "type": "string"
                    },
                    "reason": {
                        "type": "string"
                    }
                },
                "required": [
                    "original_statement",
                    "reason"
                ],
                "additionalProperties": False
            }
        },

        "overall_assessment": {
            "type": "string"
        }
    },

    "required": [
        "high_priority_gaps",
        "medium_priority_gaps",
        "low_priority_gaps",
        "clarification_needed",
        "overall_assessment"
    ],

    "additionalProperties": False
}


# ==========================================
# 3. GAP ANALYSIS FUNCTION
# ==========================================

def analyze_gaps(extraction_result, original_request):

    if not isinstance(original_request, str) or not original_request.strip():
        raise ValueError("Original request cannot be empty.")

    if not isinstance(extraction_result, dict):
        raise ValueError("Extraction result must be a dictionary.")

    if "requirements" not in extraction_result:
        raise ValueError("Requirements are missing from extraction result.")

    if "missing_information" not in extraction_result:
        raise ValueError("Missing information is absent from extraction result.")

    prompt = f"""
You are an experienced project analyst.

Your job is to identify important gaps in a client's
project request.

ORIGINAL CLIENT REQUEST:
{original_request}

REQUIREMENT EXTRACTION:
{json.dumps(extraction_result, ensure_ascii=False)}

YOUR TASK:

Analyze the extracted requirements and identify
information that is still needed to define the project.

CATEGORIZE EACH GAP INTO ONE OF THESE CATEGORIES:

1. FUNCTIONAL:
   Features, actions and functionality the project needs.

2. DESIGN:
   Visual appearance, layout, branding and user experience.

3. BUSINESS:
   Budget, business objectives, target audience and deadlines.

4. TECHNICAL:
   Technology, platform, integrations and technical choices.

5. OPERATIONAL:
   Hosting, maintenance, content management and ongoing operations.

PRIORITY RULES:

HIGH PRIORITY:
Information that is essential to understand the core scope
or make an important project decision.

MEDIUM PRIORITY:
Information that is useful for planning but does not
necessarily block initial project definition.

LOW PRIORITY:
Optional details or improvements that can be decided later.

RESOLUTION OWNER RULES:

CLIENT:
Use when the decision depends on the client's business needs,
preferences, budget or approval.

FREELANCER:
Use when the freelancer can reasonably recommend or decide
the implementation approach.

EITHER:
Use when the client and freelancer should decide together.

IMPORTANT RULES:

1. Do not treat every missing detail as a critical gap.

2. Do not assume optional features are necessary.

3. Do not automatically require the client to choose
   programming languages, frameworks or hosting providers.
   These can often be recommended by the freelancer.

4. Do not invent requirements or features.

5. Do not repeat the same gap in multiple priority categories.

6. Link each gap to a relevant extracted requirement
   or missing-information topic whenever possible.
   If there is no direct connection, use an empty string.

7. Use clarification_needed only for statements that
   the client actually mentioned but left ambiguous.

8. Every original_statement in clarification_needed
   must be an exact quotation from the original request.

9. Do not put completely unmentioned information
   inside clarification_needed.

10. Avoid excessive gaps. Include only useful information
    that can materially affect project scope or planning.

11. Do not create a gap just because an optional feature
    could be added to the project.

12. If the request is sufficiently clear in an area,
    do not create an unnecessary gap for that area.

13. Keep reasons concise and understandable.

Return only valid JSON matching the required schema.
"""

    # ======================================
    # 4. CALL GROQ API
    # ======================================

    response = client.chat.completions.create(

        model=model_name,

        messages=[
            {
                "role": "system",
                "content": (
                    "You are a careful project gap analyst. "
                    "Identify relevant project uncertainties, "
                    "categorize them correctly, and distinguish "
                    "client decisions from freelancer decisions."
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
                "name": "gap_analysis",
                "strict": True,
                "schema": GAP_SCHEMA
            }
        },

        temperature=0.1
    )

    # ======================================
    # 5. PARSE RESPONSE
    # ======================================

    result = json.loads(
        response.choices[0].message.content
    )

    # ======================================
    # 6. VALIDATE GAP RESULTS
    # ======================================

    priority_groups = [
        "high_priority_gaps",
        "medium_priority_gaps",
        "low_priority_gaps"
    ]

    seen_gaps = set()

    for group_name in priority_groups:

        validated_gaps = []

        for gap in result[group_name]:

            topic = gap["topic"].strip()
            reason = gap["reason"].strip()

            if not topic:
                raise ValueError(
                    f"Empty gap topic in {group_name}."
                )

            if not reason:
                raise ValueError(
                    f"Empty gap reason for: {topic}"
                )

            normalized_topic = topic.casefold()

            # Remove duplicate gap topics across all priorities
            if normalized_topic in seen_gaps:
                continue

            seen_gaps.add(normalized_topic)

            gap["topic"] = topic
            gap["reason"] = reason
            gap["related_requirement"] = (
                gap["related_requirement"].strip()
            )

            validated_gaps.append(gap)

        result[group_name] = validated_gaps

    # ======================================
    # 7. VALIDATE UNCLEAR STATEMENTS
    # ======================================

    validated_clarifications = []
    seen_statements = set()

    for item in result["clarification_needed"]:

        statement = item["original_statement"].strip()
        reason = item["reason"].strip()

        if not statement:
            raise ValueError(
                "Clarification statement cannot be empty."
            )

        if not reason:
            raise ValueError(
                f"Clarification reason cannot be empty: {statement}"
            )

        # The statement must exist in the original request
        if statement not in original_request:
            raise ValueError(
                f"Invalid original statement: {statement}"
            )

        normalized_statement = statement.casefold()

        if normalized_statement in seen_statements:
            continue

        seen_statements.add(normalized_statement)

        validated_clarifications.append({
            "original_statement": statement,
            "reason": reason
        })

    result["clarification_needed"] = validated_clarifications

    # ======================================
    # 8. VALIDATE OVERALL ASSESSMENT
    # ======================================

    if not result["overall_assessment"].strip():
        raise ValueError("Overall assessment cannot be empty.")

    return result


# ==========================================
# 9. TEST THE GAP ANALYSIS MODULE
# ==========================================

if __name__ == "__main__":

    from requirement_extraction import extract_requirements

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

    print("\nGAP ANALYSIS RESULT:\n")

    print(
        json.dumps(
            gap_result,
            indent=4,
            ensure_ascii=False
        )
    )

    print("\nGAP ANALYSIS SUMMARY:\n")

    for priority in [
        "high_priority_gaps",
        "medium_priority_gaps",
        "low_priority_gaps"
    ]:

        print("\n", priority.upper())

        for gap in gap_result[priority]:

            print("Topic:", gap["topic"])
            print("Reason:", gap["reason"])
            print("Category:", gap["category"])
            print("Resolution owner:", gap["resolution_owner"])
            print("Related requirement:", gap["related_requirement"])
            print("-" * 50)

    print("\nCLARIFICATION NEEDED:\n")

    for item in gap_result["clarification_needed"]:

        print("Original statement:", item["original_statement"])
        print("Reason:", item["reason"])
        print("-" * 50)

    print("\nGAP ANALYSIS TEST COMPLETED.")
