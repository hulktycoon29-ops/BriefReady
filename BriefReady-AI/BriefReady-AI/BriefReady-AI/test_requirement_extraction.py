
from requirement_extraction import extract_requirements
import json

test_requests = [
    {
        "domain": "Graphic Design",
        "request": """
        I need a logo and a promotional brochure for my new
        restaurant. The logo should be simple and modern.
        I want the brochure to include our menu and contact details.
        """
    },
    {
        "domain": "Digital Marketing",
        "request": """
        I want to increase traffic to my business website.
        We need an SEO strategy and social media campaigns.
        I also want to attract more customers through Google.
        """
    },
    {
        "domain": "UI/UX Design",
        "request": """
        I need wireframes and an interactive prototype
        for a food delivery application.
        The design should be easy for users to navigate.
        """
    }
]

for index, test in enumerate(test_requests, start=1):

    print("\n" + "=" * 60)
    print(f"TEST CASE {index}: {test['domain']}")
    print("=" * 60)

    try:
        result = extract_requirements(
            test["request"],
            detected_domain=test["domain"]
        )

        print(json.dumps(
            result,
            indent=4,
            ensure_ascii=False
        ))

        print("\nTEST PASSED")

    except Exception as error:
        print(f"\nTEST FAILED: {error}")
