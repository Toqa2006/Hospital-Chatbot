
from flask import Flask, render_template, request, jsonify
import sqlite3
import os
import re
import smtplib
import requests
from email.message import EmailMessage
from datetime import date, datetime
from pathlib import Path

app = Flask(__name__)

DB_PATH = Path(__file__).with_name("hospital.db")
sessions = {}

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

TELEGRAM_API_URL = "https://api.telegram.org/bot{token}/sendMessage"


# ================= DATABASE =================

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS appointments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_name TEXT NOT NULL,
            phone TEXT NOT NULL,
            email TEXT NOT NULL DEFAULT '',
            department_doctor TEXT NOT NULL,
            appointment_date TEXT NOT NULL,
            appointment_time TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)

    columns = [
        row["name"]
        for row in conn.execute(
            "PRAGMA table_info(appointments)"
        ).fetchall()
    ]

    if "email" not in columns:
        conn.execute(
            "ALTER TABLE appointments ADD COLUMN email TEXT NOT NULL DEFAULT ''"
        )

    conn.commit()
    conn.close()


def save_appointment(patient_name, phone, email,
                     department_doctor, appointment_date,
                     appointment_time):

    conn = get_db()

    conn.execute("""
        INSERT INTO appointments
        (patient_name, phone, email, department_doctor,
         appointment_date, appointment_time)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        patient_name,
        phone,
        email,
        department_doctor,
        appointment_date,
        appointment_time
    ))

    conn.commit()
    conn.close()


# ================= EMAIL =================

def send_confirmation_email(email, patient_name,
                            department_doctor,
                            appointment_date,
                            appointment_time):

    server = os.getenv("MAIL_SERVER", "smtp-mail.outlook.com")
    port = int(os.getenv("MAIL_PORT", "587"))
    username = os.getenv("MAIL_USERNAME", "")
    password = os.getenv("MAIL_PASSWORD", "")
    sender = os.getenv("MAIL_FROM", username)

    if not username or not password or not sender:
        return False

    msg = EmailMessage()

    msg["Subject"] = "تأكيد موعدك - المستشفى الأهلي"
    msg["From"] = sender
    msg["To"] = email

    msg.set_content(f"""
مرحبًا {patient_name}،

تم تسجيل موعدك بنجاح في نظام مساعد المستشفى الأهلي.

القسم / الطبيب: {department_doctor}
التاريخ: {appointment_date}
الوقت: {appointment_time}

مع تمنياتنا لكم بالسلامة،
المستشفى الأهلي
""")

    with smtplib.SMTP(server, port, timeout=20) as smtp:
        smtp.starttls()
        smtp.login(username, password)
        smtp.send_message(msg)

    return True


# ================= APPOINTMENTS =================

def get_upcoming_appointments(phone):

    conn = get_db()

    rows = conn.execute("""
        SELECT patient_name, department_doctor,
               appointment_date, appointment_time
        FROM appointments
        WHERE phone = ? AND appointment_date >= ?
        ORDER BY appointment_date, appointment_time
    """, (
        phone,
        date.today().isoformat()
    )).fetchall()

    conn.close()

    return [dict(row) for row in rows]


# ================= CHATBOT LOGIC =================

def next_state(state, message, context):

    message = message.strip()

    if state == "START":

        if message in ("حجز موعد", "احجز", "حجز"):
            return "ASK_NAME", "أهلًا بك 🌷 ما اسم المريض؟"

        if message in ("مواعيدي", "عرض المواعيد", "مواعيد"):
            return "ASK_LOOKUP_PHONE", "لإظهار مواعيدك القادمة، أدخل رقم الهاتف المستخدم عند الحجز."

        return "START", "مرحبًا بك في مساعد المستشفى الأهلي.\nاختر حجز موعد أو مواعيدي."

    if state == "ASK_NAME":

        if len(message) < 2:
            return state, "يرجى إدخال اسم المريض بشكل صحيح."

        context["patient_name"] = message

        return "ASK_PHONE", "أدخل رقم الهاتف للتواصل وتأكيد الحجز."

    if state == "ASK_PHONE":

        digits = "".join(ch for ch in message if ch.isdigit())

        if len(digits) < 7:
            return state, "أدخل رقم هاتف يحتوي على 7 أرقام على الأقل."

        context["phone"] = digits

        return "ASK_EMAIL", "أدخل بريدك الإلكتروني لإرسال رسالة تأكيد الموعد."

    if state == "ASK_EMAIL":

        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", message):
            return state, "البريد الإلكتروني غير صحيح. أدخل بريدًا مثل name@example.com."

        context["email"] = message

        return "ASK_DEPARTMENT", "ما القسم أو اسم الطبيب الذي ترغب بالحجز لديه؟ مثال: الباطني أو د. أحمد."

    if state == "ASK_DEPARTMENT":

        if len(message) < 2:
            return state, "اكتب اسم القسم أو الطبيب من فضلك."

        context["department_doctor"] = message

        return "ASK_DATE", "ما تاريخ الموعد؟ استخدم الصيغة YYYY-MM-DD، مثال: 2026-12-25."

    if state == "ASK_DATE":

        try:
            chosen = datetime.strptime(message, "%Y-%m-%d").date()

            if chosen < date.today():
                return state, "هذا التاريخ مضى. أدخل تاريخًا اليوم أو بعد اليوم بصيغة YYYY-MM-DD."

        except ValueError:
            return state, "صيغة التاريخ غير صحيحة. استخدم YYYY-MM-DD."

        context["appointment_date"] = message

        return "ASK_TIME", "ما الوقت المناسب لك؟ مثال: 10:30 صباحًا أو 14:00."

    if state == "ASK_TIME":

        if len(message) < 2:
            return state, "أدخل الوقت المطلوب، مثال: 10:30 صباحًا."

        context["appointment_time"] = message

        summary = (
            f"يرجى تأكيد بيانات الحجز:\n"
            f"الاسم: {context['patient_name']}\n"
            f"الهاتف: {context['phone']}\n"
            f"البريد الإلكتروني: {context['email']}\n"
            f"القسم/الطبيب: {context['department_doctor']}\n"
            f"التاريخ: {context['appointment_date']}\n"
            f"الوقت: {context['appointment_time']}\n\n"
            "اكتب نعم للحفظ أو لا لإلغاء العملية."
        )

        return "CONFIRM", summary

    if state == "CONFIRM":

        if message.lower() in ("نعم", "اه", "أه", "yes", "y"):

            save_appointment(
                context["patient_name"],
                context["phone"],
                context["email"],
                context["department_doctor"],
                context["appointment_date"],
                context["appointment_time"]
            )

            try:
                sent = send_confirmation_email(
                    context["email"],
                    context["patient_name"],
                    context["department_doctor"],
                    context["appointment_date"],
                    context["appointment_time"]
                )
            except Exception:
                sent = False

            if sent:
                return "START", "تم حفظ موعدك بنجاح ✅ وأرسلنا رسالة تأكيد إلى بريدك الإلكتروني."

            return "START", "تم حفظ موعدك بنجاح ✅ لكن تعذّر إرسال البريد. تحققي من إعدادات SMTP."

        if message.lower() in ("لا", "الغاء", "إلغاء", "no", "n"):
            return "START", "تم إلغاء الحجز ولم يتم حفظه."

        return state, "اكتب نعم لتأكيد الحجز أو لا لإلغائه."

    if state == "ASK_LOOKUP_PHONE":

        digits = "".join(ch for ch in message if ch.isdigit())

        if len(digits) < 7:
            return state, "أدخل رقم الهاتف المستخدم عند الحجز (7 أرقام على الأقل)."

        rows = get_upcoming_appointments(digits)

        if not rows:
            return "START", "لم أجد مواعيد قادمة مرتبطة بهذا الرقم."

        lines = ["هذه مواعيدك القادمة:"]

        for i, row in enumerate(rows, 1):
            lines.append(
                f"{i}) {row['department_doctor']} — "
                f"{row['appointment_date']}، "
                f"{row['appointment_time']} "
                f"(الاسم: {row['patient_name']})"
            )

        return "START", "\n".join(lines)

    return "START", "لنبدأ من جديد. اختر حجز موعد أو مواعيدي."


# ================= TELEGRAM FUNCTIONS =================

def extract_message(update):

    message = update.get("message", {})

    chat_id = message.get("chat", {}).get("id")

    text = message.get("text", "")

    return chat_id, text


def send_telegram_reply(token, chat_id, text):

    url = TELEGRAM_API_URL.format(token=token)

    payload = {
        "chat_id": chat_id,
        "text": text
    }

    return requests.post(
        url,
        json=payload,
        timeout=20
    )


# ================= WEBSITE =================

@app.route("/")
def home():
    return render_template("index.html")


@app.route("/api/chat", methods=["POST"])
def chat():

    data = request.get_json(silent=True) or {}

    session_id = str(data.get("session_id", "default"))

    message = str(data.get("message", "")).strip()

    if not message:
        return jsonify({"reply": "اكتب رسالتك أولًا."})

    state, context = sessions.get(session_id, ("START", {}))

    new_state, reply = next_state(state, message, context)

    sessions[session_id] = (new_state, context)

    return jsonify({
        "reply": reply,
        "state": new_state
    })


# ================= TELEGRAM WEBHOOK =================

@app.route("/webhook", methods=["POST"])
def telegram_webhook():

    if not TELEGRAM_BOT_TOKEN:
        return jsonify({"error": "Bot token is missing"}), 500

    update = request.get_json(silent=True) or {}

    chat_id, message = extract_message(update)

    if not chat_id or not message:
        return jsonify({"ok": True})

    session_id = str(chat_id)

    state, context = sessions.get(session_id, ("START", {}))

    new_state, reply = next_state(state, message, context)

    sessions[session_id] = (new_state, context)

    send_telegram_reply(
        TELEGRAM_BOT_TOKEN,
        chat_id,
        reply
    )

    return jsonify({"ok": True})


# ================= BOOKINGS API =================

@app.route("/bookings", methods=["GET"])
def bookings():

    phone = request.args.get("phone", "")

    return jsonify({
        "appointments": get_upcoming_appointments(phone)
    })


# ================= RUN =================

if __name__ == "__main__":

    init_db()

    app.run(debug=True, port=8000)
