
import os
from dotenv import load_dotenv
from groq import Groq

# Load environment variables
load_dotenv()

# Read API key
api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    raise ValueError("GROQ_API_KEY not found in .env file")

# Connect to Groq
client = Groq(api_key=api_key)

# Send a test request
response = client.chat.completions.create(
    model=os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"),
    messages=[
        {
            "role": "user",
            "content": "Explain what a project requirement is in two sentences."
        }
    ],
    temperature=0.3
)

print("Groq connection successful!")
print("\nAI Response:")
print(response.choices[0].message.content)
