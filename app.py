
import os
import time

from dotenv import load_dotenv
from google import genai
from google.genai import types

from flask import (
    Flask,
    render_template,
    request,
    Response,
    stream_with_context,
    jsonify
)


# ==========================================
# FLASK APPLICATION
# ==========================================

app = Flask(__name__)

load_dotenv()

api_key = os.getenv("GOOGLE_API_KEY")

print("====================================")
print("AI MEDICAL ASSISTANT")
print("API KEY LOADED:", bool(api_key))
print("====================================")

if not api_key:
    print("WARNING: GOOGLE_API_KEY missing in .env")


# ==========================================
# GEMINI CONFIGURATION
# ==========================================

client = genai.Client(api_key=api_key) if api_key else None

MODEL_NAME = "gemini-3.8-flash"

MAX_QUERY_LENGTH = 5000
MAX_OUTPUT_TOKENS = 1400
MAX_RETRIES = 2


# ==========================================
# MEDICAL PROMPT
# ==========================================

def create_medical_prompt(user_input):

    return f"""
You are a reliable AI medical information assistant.

Your job is to explain medical information in very simple,
clear and everyday English.

PATIENT QUERY:
{user_input}

IMPORTANT INSTRUCTIONS:

1. Understand the exact question before answering.

2. Give a direct answer without unnecessary introductions.

3. Use clear headings, numbered points and bullet points.

4. Keep paragraphs short, usually 2 to 4 sentences.

5. Avoid long essay-style answers.

6. Use simple English that an ordinary person can understand.

7. Explain difficult medical terms in simple words.

8. Do not repeat information.

DISEASE-RELATED QUESTIONS:

When the user asks about a disease, include relevant details:

- What is the disease?
- Main causes and risk factors.
- Common signs and symptoms.
- How it spreads, if infectious.
- Diagnosis and important medical tests.
- Available treatment options.
- Prevention and precautions.
- When to consult a doctor.

QUESTION-SPECIFIC ANSWERS:

If the user asks only about symptoms, causes,
prevention or treatment, focus mainly on that topic.

Do not force unrelated sections into the answer.

HIV-RELATED QUESTIONS:

When relevant, accurately explain:

- HIV transmission.
- Activities that do not spread HIV.
- HIV testing.
- Prevention methods.
- PrEP and PEP.
- HIV treatment.

Mention that PEP should be started as soon as possible
and within 72 hours after possible exposure.

MEDICAL SAFETY:

- Never prescribe medicines or dosages.
- Never invent patient history or test results.
- Do not provide an uncertain diagnosis as fact.
- Mention emergency warning signs when relevant.
- Encourage consultation with a qualified doctor.
- Never claim to replace a medical professional.

FINAL ANSWER FORMAT:

Use a suitable heading for each important section.
Use numbered points and bullet points.
Keep explanations short, useful and informative.

Finish with Important Advice when appropriate.

Provide complete but easy-to-understand information.
"""


# ==========================================
# GEMINI STREAMING FUNCTION
# ==========================================

def get_gemini_response(prompt):

    if client is None:
        raise ValueError(
            "Google API key not found. Check your .env file."
        )

    for attempt in range(MAX_RETRIES):

        received_response = False

        try:

            print(
                f"Gemini request attempt: {attempt + 1}"
            )

            stream = client.models.generate_content_stream(

                model=MODEL_NAME,

                contents=prompt,

                config=types.GenerateContentConfig(

                    temperature=0.3,

                    max_output_tokens=MAX_OUTPUT_TOKENS

                )

            )

            for chunk in stream:

                if chunk.text:

                    received_response = True

                    yield chunk.text

            if not received_response:

                raise RuntimeError(
                    "Gemini returned an empty response."
                )

            print("Gemini response completed.")

            return

        except Exception as error:

            error_message = str(error)

            print(
                "Gemini API Error:",
                error_message
            )

            temporary_error = any(

                code in error_message

                for code in (
                    "503",
                    "429",
                    "500",
                    "UNAVAILABLE",
                    "RESOURCE_EXHAUSTED",
                    "INTERNAL"
                )

            )

            # Retry only before sending response chunks.
            # Never restart a partially delivered answer.

            if temporary_error and not received_response:

                if attempt < MAX_RETRIES - 1:

                    wait_time = 1

                    print(
                        f"Retrying after {wait_time} second..."
                    )

                    time.sleep(wait_time)

                    continue

            raise


# ==========================================
# HOME PAGE
# ==========================================

@app.route("/", methods=["GET"])
def index():

    return render_template("index.html")


# ==========================================
# HEALTH CHECK
# ==========================================

@app.route("/health", methods=["GET"])
def health():

    return jsonify({

        "status": "running",

        "application": "AI Medical Assistant",

        "gemini_configured": client is not None

    })


# ==========================================
# STREAMING RESPONSE ENDPOINT
# ==========================================

@app.route("/stream", methods=["POST"])
def stream_response():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):

        return jsonify({

            "error": "Invalid request format."

        }), 400


    user_input = data.get("user_input", "")

    if not isinstance(user_input, str):

        return jsonify({

            "error": "Invalid medical query."

        }), 400


    user_input = user_input.strip()


    if not user_input:

        return jsonify({

            "error": "Please enter your medical query."

        }), 400


    if len(user_input) > MAX_QUERY_LENGTH:

        return jsonify({

            "error": "Medical query is too long. Maximum 5000 characters."

        }), 400


    if client is None:

        return jsonify({

            "error": "Google API key not configured. Check your .env file."

        }), 500


    prompt = create_medical_prompt(user_input)


    @stream_with_context
    def generate():

        try:

            for text in get_gemini_response(prompt):

                yield text

        except Exception as error:

            error_message = str(error)

            print(
                "FINAL GEMINI ERROR:",
                error_message
            )

            if (
                "503" in error_message
                or "UNAVAILABLE" in error_message
            ):

                yield (
                    "\n\n**Temporary Error:** "
                    "Gemini server is currently busy. "
                    "Please try again shortly."
                )

            elif (
                "429" in error_message
                or "RESOURCE_EXHAUSTED" in error_message
            ):

                yield (
                    "\n\n**API Limit Reached:** "
                    "Please wait before submitting another query."
                )

            elif "404" in error_message:

                yield (
                    "\n\n**Model Error:** "
                    "The configured Gemini model was not found. "
                    "Check the model name in app.py."
                )

            else:

                yield (
                    "\n\n**Error:** "
                    "Unable to generate the medical answer. "
                    "Please check the Flask terminal."
                )


    return Response(

        generate(),

        mimetype="text/plain; charset=utf-8",

        headers={

            "Cache-Control": "no-cache, no-transform",

            "X-Accel-Buffering": "no"

        }

    )


# ==========================================
# RUN APPLICATION
# ==========================================

if __name__ == "__main__":

    print("\nStarting AI Medical Assistant...")

    app.run(

        host="127.0.0.1",

        port=5000,

        debug=True,

        threaded=True,

        use_reloader=False

    )
