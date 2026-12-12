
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
# 2. QUESTION GENERATION JSON SCHEMA
# ==========================================

QUESTION_SCHEMA = {
    "type": "object",
    "properties": {

        "questions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "question": {
                        "type": "string"
                    },
                    "topic": {
                        "type": "string"
                    },
                    "priority": {
                        "type": "string",
                        "enum": ["high", "medium", "low"]
                    },
                    "reason": {
                        "type": "string"
                    },
                    "related_gap": {
                        "type": "string"
                    }
                },
                "required": [
                    "question",
                    "topic",
                    "priority",
                    "reason",
                    "related_gap"
                ],
                "additionalProperties": False
            }
        },

        "question_summary": {
            "type": "string"
        }
    },

    "required": [
        "questions",
        "question_summary"
    ],

    "additionalProperties": False
}


# ==========================================
# 3. QUESTION GENERATION FUNCTION
# ==========================================

def generate_questions(
    original_request,
    extraction_result,
    gap_result,
    detected_domain=None
):

    if not isinstance(original_request, str) or not original_request.strip():
        raise ValueError("Original request cannot be empty.")

    if not isinstance(extraction_result, dict):
        raise ValueError("Extraction result must be a dictionary.")

    if not isinstance(gap_result, dict):
        raise ValueError("Gap result must be a dictionary.")

    required_gap_fields = [
        "high_priority_gaps",
        "medium_priority_gaps",
        "low_priority_gaps",
        "clarification_needed"
    ]

    for field in required_gap_fields:
        if field not in gap_result:
            raise ValueError(
                f"Missing field in gap analysis: {field}"
            )

    # ======================================
    # 4. COLLECT RELEVANT GAPS
    # ======================================

    gap_groups = [
        ("high_priority_gaps", "high"),
        ("medium_priority_gaps", "medium"),
        ("low_priority_gaps", "low")
    ]

    client_relevant_gaps = []

    for group_name, priority in gap_groups:

        for gap in gap_result[group_name]:

            owner = gap.get("resolution_owner", "client")

            # Only generate client questions when
            # client input or joint decision is needed.
            if owner not in ["client", "either"]:
                continue

            client_relevant_gaps.append({
                "topic": gap["topic"],
                "reason": gap["reason"],
                "category": gap["category"],
                "priority": priority,
                "resolution_owner": owner,
                "related_requirement": gap.get(
                    "related_requirement", ""
                )
            })

    # ======================================
    # 5. COLLECT UNCLEAR REQUIREMENTS
    # ======================================

    clarification_items = gap_result["clarification_needed"]

    # ======================================
    # 6. HANDLE NO-QUESTION CASE
    # ======================================

    if not client_relevant_gaps and not clarification_items:

        return {
            "questions": [],
            "question_summary": (
                "No important client clarification questions "
                "are currently required."
            )
        }

    # ======================================
    # 7. BUILD AI PROMPT
    # ======================================

    prompt = f"""
You are an experienced freelance project manager.

Your job is to generate clear, relevant and useful
clarification questions for a client.

PROJECT DOMAIN:
{detected_domain or "Not specified"}

ORIGINAL CLIENT REQUEST:
{original_request}

EXTRACTED REQUIREMENTS:
{json.dumps(extraction_result, ensure_ascii=False)}

CLIENT-RELEVANT GAPS:
{json.dumps(client_relevant_gaps, ensure_ascii=False)}

UNCLEAR CLIENT STATEMENTS:
{json.dumps(clarification_items, ensure_ascii=False)}

YOUR TASK:

Generate clarification questions that help the freelancer
understand and finalize the project scope.

IMPORTANT QUESTION GENERATION RULES:

1. Generate questions only for gaps that require
   client input or a joint client-freelancer decision.

2. Do not ask about gaps assigned exclusively
   to the freelancer.

3. Never ask something the client has already
   clearly answered in the original request.

4. Do not ask questions that repeat information
   already available in the extracted requirements.

5. Each question must address ONE main topic.

6. Never combine budget and timeline into one question.

7. Avoid duplicate or overlapping questions.

8. Ask questions in simple language that a client
   without technical knowledge can understand.

9. Do not ask clients to choose programming languages,
   frameworks, hosting technologies or technical
   implementation details when the freelancer can
   recommend an appropriate solution.

10. Prioritize questions that materially affect
    project scope, cost or delivery.

11. Use the priority of the related gap.

12. A question must have a clear relationship
    to an identified gap or unclear statement.

13. Do not create questions for optional features
    that are not necessary to define the project.

14. Avoid unnecessary questions.

15. Generate no more than 10 questions.

16. If several gaps can be addressed through one
    clear question, combine them only when they
    genuinely concern the same topic.

QUESTION STYLE EXAMPLES:

Instead of:
"What payment gateway, API and integration
configuration do you require?"

Ask:
"Which payment methods would you like customers
to use on your website?"

Instead of:
"What hosting infrastructure do you prefer?"

Do not ask this if the freelancer can recommend
a suitable hosting solution.

Instead of:
"What is your budget and launch date?"

Ask two separate questions:
"What is your expected project budget?"
"When would you like the project to launch?"

QUESTION PRIORITY:

HIGH:
The answer is important for defining core scope
or making an essential project decision.

MEDIUM:
The answer is useful for planning and refining scope.

LOW:
The answer concerns a non-essential detail
that can be decided later.

RELATED GAP:

The related_gap field must identify the exact topic
from the provided client-relevant gaps or unclear
client statements.

If no question is needed for a particular gap,
do not create one just to cover every gap.

Return only valid JSON matching the required schema.
"""

    # ======================================
    # 8. CALL GROQ API
    # ======================================

    response = client.chat.completions.create(

        model=model_name,

        messages=[
            {
                "role": "system",
                "content": (
                    "You are a professional clarification "
                    "question generator. Ask only useful "
                    "questions that require client input. "
                    "Avoid unnecessary technical questions, "
                    "duplicates and combined topics."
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
                "name": "question_generation",
                "strict": True,
                "schema": QUESTION_SCHEMA
            }
        },

        temperature=0.1
    )

    # ======================================
    # 9. PARSE RESPONSE
    # ======================================

    result = json.loads(
        response.choices[0].message.content
    )

    # ======================================
    # 10. VALIDATE QUESTIONS
    # ======================================

    questions = result["questions"]

    if len(questions) > 10:
        raise ValueError(
            "Question generation exceeded the maximum of 10."
        )

    validated_questions = []

    seen_questions = set()
    seen_topics = set()

    allowed_related_gaps = {
        normalize
        for normalize in (
            gap["topic"].strip().casefold()
            for gap in client_relevant_gaps
        )
    }

    # Also allow the exact original unclear statement
    allowed_related_gaps.update(
        item["original_statement"].strip().casefold()
        for item in clarification_items
    )

    # Allow an unclear statement to be represented
    # by a topic derived from that statement.
    unclear_topics = {
        "modern design": "make it modern",
        "design preferences": "make it modern",
        "design style preferences": "make it modern"
    }

    allowed_related_gaps.update(
        topic.casefold()
        for topic, source in unclear_topics.items()
        if source in allowed_related_gaps
    )

    for item in questions:

        question = item["question"].strip()
        topic = item["topic"].strip()
        reason = item["reason"].strip()
        related_gap = item["related_gap"].strip()

        if not question:
            raise ValueError("Generated question cannot be empty.")

        if not topic:
            raise ValueError("Question topic cannot be empty.")

        if not reason:
            raise ValueError(
                f"Question reason cannot be empty: {question}"
            )

        if not related_gap:
            raise ValueError(
                f"Related gap cannot be empty: {question}"
            )

        # Ensure the question relates to an identified gap
        if related_gap.casefold() not in allowed_related_gaps:
            raise ValueError(
                f"Question refers to an unknown gap: {related_gap}"
            )

        # Normalize questions to remove duplicate punctuation
        normalized_question = re.sub(
            r"[\W_]+",
            " ",
            question.casefold()
        ).strip()

        if normalized_question in seen_questions:
            continue

        # Prevent multiple questions for the same topic
        normalized_topic = topic.casefold()

        if normalized_topic in seen_topics:
            continue

        seen_questions.add(normalized_question)
        seen_topics.add(normalized_topic)

        validated_questions.append({
            "question": question,
            "topic": topic,
            "priority": item["priority"],
            "reason": reason,
            "related_gap": related_gap
        })

    result["questions"] = validated_questions

    # ======================================
    # 11. VALIDATE SUMMARY
    # ======================================

    if not result["question_summary"].strip():
        raise ValueError("Question summary cannot be empty.")

    return result


# ==========================================
# 12. TEST THE QUESTION GENERATION MODULE
# ==========================================

if __name__ == "__main__":

    from requirement_extraction import extract_requirements
    from gap_analysis import analyze_gaps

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

    print("\nQUESTION GENERATION RESULT:\n")

    print(
        json.dumps(
            question_result,
            indent=4,
            ensure_ascii=False
        )
    )

    print("\nGENERATED QUESTIONS:\n")

    for index, item in enumerate(
        question_result["questions"],
        start=1
    ):

        print(f"{index}. {item['question']}")
        print("Topic:", item["topic"])
        print("Priority:", item["priority"])
        print("Reason:", item["reason"])
        print("Related gap:", item["related_gap"])
        print("-" * 50)

    print("\nQUESTION GENERATION TEST COMPLETED.")
