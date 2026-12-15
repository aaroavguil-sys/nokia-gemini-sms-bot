import os
import requests
from flask import Flask, request, Response
from twilio.twiml.voice_response import VoiceResponse, Gather
from twilio.twiml.messaging_response import MessagingResponse

app = Flask(__name__)

GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
SPEECH_LANG = os.environ.get("SPEECH_LANG", "he-IL")
VOICE = os.environ.get("VOICE", "Google.he-IL-Standard-A")

SYSTEM = (
    "אתה עוזר קולי שמדבר עם אדם בטלפון. ענה בקצרה (עד 3 משפטים), "
    "בשפה שבה המשתמש פונה אליך, בטקסט פשוט בלי כוכביות, רשימות או עיצוב, "
    "כי התשובה מושמעת בקול."
)

# היסטוריית שיחה לפי מזהה שיחה (בזיכרון בלבד, מתאפסת באתחול השרת)
calls = {}


SMS_SYSTEM = (
    "אתה עוזר שעונה בהודעות SMS לאדם עם טלפון פשוט. ענה בקצרה מאוד, "
    "עד 200 תווים, בשפה שבה המשתמש פונה אליך, בטקסט פשוט בלי כוכביות, "
    "רשימות או עיצוב."
)


def ask_gemini(call_sid, text, system=SYSTEM):
    hist = calls.setdefault(call_sid, [])
    hist.append({"role": "user", "parts": [{"text": text}]})
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
    r = requests.post(
        url,
        headers={"x-goog-api-key": GEMINI_API_KEY, "Content-Type": "application/json"},
        json={"systemInstruction": {"parts": [{"text": system}]}, "contents": hist[-20:]},
        timeout=12,
    )
    r.raise_for_status()
    data = r.json()
    reply = "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"]).strip()
    hist.append({"role": "model", "parts": [{"text": reply}]})
    return reply or "לא הצלחתי לענות על זה."


def listen(resp, prompt=None):
    g = Gather(
        input="speech",
        action="/respond",
        method="POST",
        language=SPEECH_LANG,
        speechTimeout="auto",
        timeout=6,
    )
    if prompt:
        g.say(prompt, voice=VOICE, language=SPEECH_LANG)
    resp.append(g)
    # אם לא נאמר כלום, Twilio ממשיך לכאן
    resp.redirect("/noinput", method="POST")


def xml(resp):
    return Response(str(resp), mimetype="text/xml")


@app.route("/voice", methods=["POST"])
def voice():
    resp = VoiceResponse()
    listen(resp, "שלום, אני עוזר חכם. מה תרצה לשאול?")
    return xml(resp)


@app.route("/respond", methods=["POST"])
def respond():
    call_sid = request.form.get("CallSid", "")
    heard = (request.form.get("SpeechResult") or "").strip()
    resp = VoiceResponse()
    if not heard:
        listen(resp, "לא שמעתי, אפשר לחזור על זה?")
        return xml(resp)
    try:
        reply = ask_gemini(call_sid, heard)
    except Exception:
        reply = "הייתה תקלה, נסה שוב."
    listen(resp, reply)
    return xml(resp)


@app.route("/noinput", methods=["POST"])
def noinput():
    resp = VoiceResponse()
    resp.say("לא שמעתי כלום. להתראות.", voice=VOICE, language=SPEECH_LANG)
    resp.hangup()
    return xml(resp)


@app.route("/sms", methods=["POST"])
def sms():
    sender = "sms:" + request.form.get("From", "")
    body = (request.form.get("Body") or "").strip()
    resp = MessagingResponse()
    if not body:
        return Response(str(resp), mimetype="text/xml")
    try:
        reply = ask_gemini(sender, body, system=SMS_SYSTEM)
    except Exception:
        reply = "הייתה תקלה, נסה שוב."
    resp.message(reply[:600])
    return Response(str(resp), mimetype="text/xml")


@app.route("/")
def index():
    return "OK"


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
