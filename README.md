# Hospital Chatbot — Assignment 14

## Requirements
- Python 3.9+
- Flask

## Run
1. Open a terminal in this folder.
2. Install Flask:
   `python -m pip install flask`
3. Start the application:
   `python app.py`
4. Open: `http://127.0.0.1:8000`

The SQLite database file `hospital.db` is created automatically on first run.

## Features
- Arabic hospital chatbot interface inspired by the provided screenshots.
- Appointment booking through a simple state machine.
- Saves confirmed appointments to SQLite using parameterized `?` placeholders.
- Retrieves upcoming appointments by the patient's phone number.
- `GET /bookings?phone=...` returns appointments as JSON.

## Database table
`appointments(id, patient_name, phone, department_doctor, appointment_date, appointment_time, created_at)`

This is a classroom demo. It does not connect to the hospital's real appointment system and does not verify doctor availability.


## Email confirmation (Outlook / Hotmail)

The chatbot asks for the patient's email and sends a confirmation after the appointment is saved, if SMTP is configured.

For an Outlook/Hotmail sender account, open CMD in this project folder and set these values (replace the examples with your own account details):
```cmd
set MAIL_SERVER=smtp-mail.outlook.com
set MAIL_PORT=587
set MAIL_USERNAME=your_email@hotmail.com
set MAIL_PASSWORD=your_app_password
set MAIL_FROM=your_email@hotmail.com
python app.py
```

Use an app password or an approved SMTP sign-in method if your account requires it. Never share your email password in chat or put it in app.py. For Gmail, use `smtp.gmail.com` and port `587`, with a Google App Password. If SMTP is not configured or sending fails, the appointment is still saved in SQLite.
