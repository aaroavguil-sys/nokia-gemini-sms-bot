import os
from flask import Flask, request, Response
from google import genai
from twilio.twiml.messaging_response import MessagingResponse

app = Flask(__name__)
client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))

@app.route("/sms", methods=["POST"])
def sms_reply():
    incoming_msg = request.form.get("Body", "").strip()
    resp = MessagingResponse()

    if not incoming_msg:
        resp.message("שלח הודעה קצרה ואענה לך.")
        return Response(str(resp), mimetype="application/xml")

    try:
        prompt = (
            "ענה בעברית קצרה, ברורה ופשוטה להודעת SMS לנוקיה. "
            "ללא כוכביות, ללא אימוג'ים כבדים וללא טבלאות. עד 3-4 משפטים.\n\n"
            f"הודעה: {incoming_msg}"
        )
        result = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
        )
        reply_text = (result.text or "לא הצלחתי לייצר תשובה כרגע.").strip()
    except Exception:
        reply_text = "יש תקלה זמנית במערכת, נסה שוב בעוד דקה."

    resp.message(reply_text[:1500])
    return Response(str(resp), mimetype="application/xml")

@app.route("/")
def health():
    return "OK", 200
