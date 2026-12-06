import os
import json

from dotenv import load_dotenv
from openai import OpenAI


# =========================================================
# LOAD ENVIRONMENT VARIABLES
# =========================================================

load_dotenv()


# =========================================================
# OPENAI CLIENT
# =========================================================

api_key = os.getenv("OPENAI_API_KEY")

if not api_key:
    raise RuntimeError(
        "OPENAI_API_KEY was not found in the .env file."
    )


client = OpenAI(
    api_key=api_key
)


# =========================================================
# AI MEDICAL REPORT ANALYSIS
# =========================================================

def analyze_medical_report(report_text):

    """
    Analyze a medical report and identify:
    - abnormal/problematic findings
    - normal findings
    - summary
    - medical terms
    - general guidance
    """

    # -----------------------------------------------------
    # EMPTY REPORT CHECK
    # -----------------------------------------------------

    if not report_text or not report_text.strip():

        return {

            "summary":
                "No readable medical report text was found.",

            "health_status":
                "Unable to Determine",

            "status_level":
                "unknown",

            "problems": [],

            "normal_findings": [],

            "terms": [],

            "guidance": []

        }


    # -----------------------------------------------------
    # LIMIT EXTREMELY LARGE TEXT
    # -----------------------------------------------------

    # This keeps the first version of the application
    # reasonably efficient.

    report_text = report_text[:50000]


    # =====================================================
    # AI PROMPT
    # =====================================================

    prompt = f"""
You are MediExplain AI.

Your job is to carefully explain a medical report
in simple language.

The user wants to understand:

1. What is normal?
2. What is abnormal?
3. What could the abnormal result mean?
4. Which results deserve attention?
5. What medical terms are difficult to understand?

IMPORTANT MEDICAL SAFETY RULES:

- Do NOT diagnose the patient.
- Do NOT say the patient definitely has a disease.
- Do NOT replace a doctor.
- Do NOT invent test values.
- Do NOT invent reference ranges.
- Use the reference range printed in the report whenever available.
- If a reference range is not available, clearly say that.
- Do not assume that a value is abnormal only from general medical knowledge
  when the report provides no reference range.
- Explain possible meanings carefully using words such as
  "may", "can", "could", or "can sometimes be associated with".
- Consider the patient's context only when it is actually present in the report.
- Do not make emergency claims unless the report itself clearly contains
  an extremely concerning result. Even then, advise professional medical review.
- Always recommend consulting a qualified healthcare professional
  for diagnosis and treatment decisions.

VERY IMPORTANT:

You must distinguish between:

A) ABNORMAL / POTENTIALLY IMPORTANT RESULTS
B) NORMAL RESULTS

For every abnormal result, provide:

- test name
- result
- reference range if available
- status
- simple explanation
- possible significance

For every normal result, provide:

- test name
- result
- reference range if available
- simple explanation

Return ONLY valid JSON.

Use exactly this JSON structure:

{{
    "summary": "Simple overall summary of the report",

    "health_status": "Generally Reassuring / Mostly Normal / Needs Attention / Unable to Determine",

    "status_level": "good / moderate / attention / unknown",

    "problems": [
        {{
            "test": "Test name",
            "result": "Reported result",
            "reference_range": "Reference range from report",
            "status": "High / Low / Abnormal / Outside Range",
            "explanation": "Explain in simple language",
            "possible_significance": "Careful explanation of what this result may be associated with"
        }}
    ],

    "normal_findings": [
        {{
            "test": "Test name",
            "result": "Reported result",
            "reference_range": "Reference range from report",
            "explanation": "Simple explanation"
        }}
    ],

    "terms": [
        {{
            "term": "Medical term",
            "meaning": "Simple meaning"
        }}
    ],

    "guidance": [
        "General guidance point"
    ]
}}

MEDICAL REPORT:

{report_text}
"""


    # =====================================================
    # CALL AI
    # =====================================================

    try:

        response = client.responses.create(

            model="gpt-5.6-luna",

            instructions=(
                "You are MediExplain AI, a careful medical "
                "report explanation assistant. "
                "You explain results without diagnosing."
            ),

            input=prompt

        )


        # -------------------------------------------------
        # GET AI TEXT
        # -------------------------------------------------

        result_text = response.output_text


        # -------------------------------------------------
        # CONVERT JSON TEXT TO PYTHON DICTIONARY
        # -------------------------------------------------

        result = json.loads(
            result_text
        )


        # -------------------------------------------------
        # ENSURE REQUIRED FIELDS EXIST
        # -------------------------------------------------

        result.setdefault(
            "summary",
            "No summary available."
        )

        result.setdefault(
            "health_status",
            "Unable to Determine"
        )

        result.setdefault(
            "status_level",
            "unknown"
        )

        result.setdefault(
            "problems",
            []
        )

        result.setdefault(
            "normal_findings",
            []
        )

        result.setdefault(
            "terms",
            []
        )

        result.setdefault(
            "guidance",
            []
        )


        return result


    # =====================================================
    # AI ERROR
    # =====================================================

    except Exception as error:

        print(
            "AI ANALYSIS ERROR:",
            error
        )


        return {

            "summary":
                "The AI could not complete the analysis.",

            "health_status":
                "Unable to Determine",

            "status_level":
                "unknown",

            "problems": [],

            "normal_findings": [],

            "terms": [],

            "guidance": [

                "Please try analyzing the report again.",

                "If the problem continues, review the report "
                "with a qualified healthcare professional."

            ]

        }