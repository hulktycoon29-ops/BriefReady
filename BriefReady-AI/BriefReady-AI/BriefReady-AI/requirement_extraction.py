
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
# 2. REQUIREMENT EXTRACTION JSON SCHEMA
# ==========================================

REQUIREMENT_SCHEMA = {
    "type": "object",
    "properties": {
        "project_summary": {
            "type": "string"
        },

        "requirements": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "requirement": {
                        "type": "string"
                    },
                    "status": {
                        "type": "string",
                        "enum": ["stated", "unclear"]
                    },
                    "evidence_quote": {
                        "type": "string"
                    }
                },
                "required": [
                    "requirement",
                    "status",
                    "evidence_quote"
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
        }
    },

    "required": [
        "project_summary",
        "requirements",
        "missing_information"
    ],

    "additionalProperties": False
}


# ==========================================
# 3. EXACT EVIDENCE VALIDATION
# ==========================================

def validate_evidence(quote, original_text):

    if not quote or not isinstance(quote, str):
        return None

    # Normalize whitespace for matching while preserving
    # the original substring returned from the request.
    words = quote.split()

    if not words:
        return None

    pattern = r"\s+".join(
        re.escape(word) for word in words
    )

    match = re.search(
        pattern,
        original_text,
        flags=re.IGNORECASE
    )

    if match:
        return match.group(0)

    return None


# ==========================================
# 4. REQUIREMENT EXTRACTION FUNCTION
# ==========================================

def extract_requirements(request_text, detected_domain=None):

    if not isinstance(request_text, str) or not request_text.strip():
        raise ValueError("Client request cannot be empty.")

    prompt = f"""
You are an expert project requirements analyst.

Analyze the client's original project request carefully.

ORIGINAL CLIENT REQUEST:
{request_text}

PROJECT DOMAIN:
{detected_domain or "Not specified"}

YOUR TASK:

Identify:
1. Explicitly stated requirements.
2. Requirements or preferences that are mentioned
   but lack sufficient detail.
3. Important project information that the client
   has not provided.

CLASSIFICATION RULES:

A. STATED:

Use "stated" when the client clearly expresses
a requirement or preference.

Examples:
- "I need a website."
- "Customers should browse products."
- "The website must be mobile-friendly."

B. UNCLEAR:

Use "unclear" when the client mentions a requirement
or preference but its meaning or details are ambiguous.

Examples:
- "Make it modern."
- "I want an attractive design."
- "The website should be user-friendly."

An unclear requirement is still something the client
mentioned. Preserve its original meaning.

C. MISSING INFORMATION:

Use this category for important project information
that the client has not mentioned at all.

Examples:
- Payment methods
- Shipping arrangements
- Project budget
- Launch date

STRICT RULES:

1. Never invent client requirements.

2. Every requirement must have an exact evidence quote
   taken from the original client request.

3. Do not classify something as missing if the client
   has already mentioned it.

4. Do not classify an explicitly mentioned preference
   as completely missing just because its details
   are unclear.

5. Do not repeat the same requirement.

6. Only identify missing information relevant to
   the detected project domain.

7. Do not assume optional features are necessary.

8. Keep missing information concise and relevant.

9. Do not turn technical implementation suggestions
   into client requirements.

10. Keep the project summary faithful to the original
    client request.

Return only valid JSON matching the required schema.
"""

    # ======================================
    # 5. CALL GROQ API
    # ======================================

    response = client.chat.completions.create(
        model=model_name,

        messages=[
            {
                "role": "system",
                "content": (
                    "You are a precise project requirements "
                    "analyst. Distinguish stated, unclear, "
                    "and missing information carefully. "
                    "Never invent requirements."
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
                "name": "requirement_extraction",
                "strict": True,
                "schema": REQUIREMENT_SCHEMA
            }
        },

        temperature=0.1
    )

    # ======================================
    # 6. PARSE JSON RESPONSE
    # ======================================

    result = json.loads(
        response.choices[0].message.content
    )

    # ======================================
    # 7. VALIDATE REQUIREMENTS
    # ======================================

    if not result["project_summary"].strip():
        raise ValueError("Project summary cannot be empty.")

    validated_requirements = []

    seen_requirements = set()

    for item in result["requirements"]:

        requirement = item["requirement"].strip()

        if not requirement:
            raise ValueError("Empty requirement detected.")

        normalized_requirement = requirement.casefold()

        # Prevent duplicate requirements
        if normalized_requirement in seen_requirements:
            continue

        seen_requirements.add(normalized_requirement)

        # Validate exact evidence against original request
        actual_quote = validate_evidence(
            item["evidence_quote"],
            request_text
        )

        if actual_quote is None:
            raise ValueError(
                f"Invalid evidence quote for requirement: {requirement}"
            )

        item["requirement"] = requirement
        item["evidence_quote"] = actual_quote

        validated_requirements.append(item)

    result["requirements"] = validated_requirements

    # ======================================
    # 8. VALIDATE MISSING INFORMATION
    # ======================================

    validated_missing = []

    seen_missing = set()

    for item in result["missing_information"]:

        topic = item["topic"].strip()
        reason = item["reason"].strip()

        if not topic:
            raise ValueError("Missing information topic cannot be empty.")

        if not reason:
            raise ValueError(
                f"Missing information reason cannot be empty: {topic}"
            )

        normalized_topic = topic.casefold()

        if normalized_topic in seen_missing:
            continue

        seen_missing.add(normalized_topic)

        validated_missing.append({
            "topic": topic,
            "reason": reason
        })

    result["missing_information"] = validated_missing

    return result


# ==========================================
# 9. TEST THE MODULE
# ==========================================

if __name__ == "__main__":

    client_request = """
    I need a website for my clothing business.
    Customers should browse products and order online.
    Make it modern and mobile-friendly.
    """

    detected_domain = "Web Development"

    print("\nStarting requirement extraction...\n")

    result = extract_requirements(
        client_request,
        detected_domain
    )

    print("\nREQUIREMENT EXTRACTION RESULT:\n")

    print(
        json.dumps(
            result,
            indent=4,
            ensure_ascii=False
        )
    )

    print("\nEVIDENCE VALIDATION:\n")

    for item in result["requirements"]:

        print("Requirement:", item["requirement"])
        print("Status:", item["status"])
        print("Evidence:", item["evidence_quote"])
        print("-" * 50)

    print("\nMissing Information:\n")

    for item in result["missing_information"]:

        print("Topic:", item["topic"])
        print("Reason:", item["reason"])
        print("-" * 50)

    print("\nREQUIREMENT EXTRACTION TEST COMPLETED.")
