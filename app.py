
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

app = Flask(__name__)

# --------------------------------
# Load environment variables
# --------------------------------

load_dotenv()

api_key = os.getenv("GOOGLE_API_KEY")

print("API KEY LOADED:", bool(api_key))

if not api_key:
    print("WARNING: GOOGLE_API_KEY is missing in .env file.")


# --------------------------------
# Configure Gemini API
# --------------------------------

client = genai.Client(api_key=api_key) if api_key else None

MODEL_NAME = "gemini-3.8-flash"


# --------------------------------
# Create Medical Prompt
# --------------------------------



def create_medical_prompt(user_input):

    return f"""
You are an expert medical information assistant.
Explain health topics in simple, everyday English.

PATIENT QUERY:
{user_input}

ANSWER REQUIREMENTS:

1. Understand the exact question first. Focus on what the patient
   has actually asked. Do not give an unrelated general introduction.

2. Give enough important information to properly explain the topic.
   Avoid very short answers and avoid unnecessary long essays.

3. Use clear headings, numbered points and bullet points.
   Under each point, write only a short and useful explanation.
   Keep paragraphs short (2 to 4 sentences).

4. For a disease-related question, include relevant information
   from these sections when appropriate:

   - What is the disease?
   - Main causes and risk factors.
   - Common signs and symptoms.
   - How it spreads, if it is an infectious disease.
   - Diagnosis and important medical tests.
   - Available treatment options.
   - Prevention and precautions.
   - When to consult a doctor or seek urgent medical help.

5. If the user asks only about causes and prevention,
   explain those topics in detail and briefly cover related
   essential information. Do not force unrelated sections.

6. For HIV-related questions, accurately explain transmission,
   non-transmission, prevention, testing, PrEP, PEP and treatment
   when relevant. Mention that PEP should be started as soon as
   possible and within 72 hours after a possible exposure.

7. Use very simple English. Explain difficult medical terms
   immediately in everyday language.

8. Do not prescribe medicines or dosages.
   Never invent medical history, test results or symptoms.

9. Do not repeat the same information.
   Do not write a long continuous essay.

10. Finish with a short section called "Important Advice"
    when useful.

11. Give medically responsible and accurate information.
    Do not claim to replace a qualified doctor.

ANSWER STYLE:
- Clear and informative.
- Proper headings.
- Short paragraphs.
- Useful bullet points.
- Disease-specific essential information.
- Simple English.

Give a complete but easy-to-read answer.
"""

# --------------------------------
# Gemini Streaming Response
# --------------------------------

def get_gemini_response(question):

    if client is None:
        raise ValueError("Google API key not found. Check your .env file.")

    max_retries = 3

    for attempt in range(max_retries):

        received_response = False

        try:

            print(f"Gemini request attempt: {attempt + 1}")

            stream = client.models.generate_content_stream(
                model=MODEL_NAME,
                contents=question,
                config=types.GenerateContentConfig(
                    max_output_tokens=1600,
                    temperature=0.4
                )
            )

            for chunk in stream:

                if chunk.text:

                    received_response = True

                    yield chunk.text

            if not received_response:
                raise RuntimeError("Gemini returned an empty response.")

            return

        except Exception as e:

            error = str(e)

            print("Gemini API Error:", error)

            # Retry only if no response has started
            temporary_error = (
                "503" in error or
                "429" in error or
                "UNAVAILABLE" in error or
                "RESOURCE_EXHAUSTED" in error
            )

            if temporary_error and not received_response:

                if attempt < max_retries - 1:

                    wait_time = 2 ** attempt

                    print(
                        f"Gemini is busy. Retrying in {wait_time} seconds..."
                    )

                    time.sleep(wait_time)

                    continue

            raise


# --------------------------------
# Home Page
# --------------------------------

@app.route("/", methods=["GET"])
def index():

    return render_template("index.html")


# --------------------------------
# Streaming API Endpoint
# --------------------------------

@app.route("/stream", methods=["POST"])
def stream_response():

    data = request.get_json(silent=True) or {}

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

    if client is None:

        return jsonify({
            "error": "API key not found. Please check your .env file."
        }), 500

    prompt = create_medical_prompt(user_input)

    @stream_with_context
    def generate():

        try:

            for text in get_gemini_response(prompt):

                yield text

        except Exception as e:

            print("Final Gemini API Error:", str(e))

            error = str(e)

            if "503" in error or "UNAVAILABLE" in error:

                yield (
                    "\n\nGemini server is currently busy. "
                    "Please try again after a little while."
                )

            elif "429" in error or "RESOURCE_EXHAUSTED" in error:

                yield (
                    "\n\nGemini API request limit reached. "
                    "Please wait and try again."
                )

            else:

                yield (
                    "\n\nSorry, an error occurred while generating "
                    "your response. Please check the terminal."
                )

    return Response(
        generate(),
        mimetype="text/plain; charset=utf-8",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive"
        }
    )


# --------------------------------
# Run Flask Application
# --------------------------------

if __name__ == "__main__":

    app.run(
        debug=True,
        threaded=True,
        host="127.0.0.1",
        port=5000
    )
