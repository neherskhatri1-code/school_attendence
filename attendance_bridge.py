
import serial
import requests
import smtplib
import time
import os
import pygame
import threading

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart


# ==================================================
# CONFIGURATION
# ==================================================

COM_PORT = "COM3"
BAUD = 9600

GOOGLE_URL = "https://script.google.com/macros/s/AKfycbz0TYaA15QFVDUt4_oxGv-8Y0cljg9CEEy5VhSFH4u7fAPsHs_OG8OT3W_fiQDB0un7/exec"

SENDER_EMAIL = "nehers928@gmail.com"
APP_PASSWORD = ""  # Enter your NEW Gmail App Password

TEST_PARENT_EMAIL = "nehers928@gmail.com"


# ==================================================
# STUDENT DATABASE
# ==================================================

STUDENTS = {
    "7AE14801": {
        "name": "Nehers",
        "parent_email": "nehers928@gmail.com"
    },

    "6E7EB405": {
        "name": "Utkarsh",
        "parent_email": "nehers928@gmail.com"
    }
}


# ==================================================
# FAST AUDIO SYSTEM
# ==================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

AUDIO_FILES = [
    "startup.mp3",
    "initialized.mp3",
    "present.mp3",
    "already_present.mp3",
    "error.mp3"
]

sounds = {}
audio_channel = None
AUDIO_ENABLED = False

try:
    pygame.mixer.init(
        frequency=44100,
        size=-16,
        channels=2,
        buffer=256
    )

    audio_channel = pygame.mixer.Channel(0)

    for filename in AUDIO_FILES:

        path = os.path.join(BASE_DIR, filename)

        if os.path.isfile(path):
            sounds[filename] = pygame.mixer.Sound(path)
            print("Loaded:", filename)
        else:
            print("Missing MP3:", filename)

    AUDIO_ENABLED = True
    print("Fast audio system ready!")

except Exception as error:
    print("Audio initialization error:", error)


def play_voice(filename, wait=False):

    if not AUDIO_ENABLED:
        return

    sound = sounds.get(filename)

    if sound is None:
        print("Audio not loaded:", filename)
        return

    try:

        audio_channel.stop()
        audio_channel.play(sound)

        if wait:
            while audio_channel.get_busy():
                time.sleep(0.02)

    except Exception as error:
        print("Audio playback error:", error)


# ==================================================
# EMAIL FUNCTION
# ==================================================

def send_parent_email(student_name, uid, parent_email):

    now = datetime.now()

    date_str = now.strftime("%d/%m/%Y")
    time_str = now.strftime("%I:%M:%S %p")

    subject = f"Attendance Notification - {student_name}"

    body = (
        f"Dear Parent,\n\n"
        f"Your child has successfully arrived at school.\n\n"
        f"Student Name: {student_name}\n"
        f"Card UID: {uid}\n"
        f"Attendance: PRESENT\n"
        f"Date: {date_str}\n"
        f"Time: {time_str}\n\n"
        f"Thank you,\n"
        f"Smart School Attendance System"
    )

    msg = MIMEMultipart()

    msg["From"] = SENDER_EMAIL
    msg["To"] = parent_email
    msg["Subject"] = subject

    msg.attach(MIMEText(body, "plain"))

    try:

        with smtplib.SMTP_SSL(
            "smtp.gmail.com",
            465,
            timeout=15
        ) as server:

            server.login(
                SENDER_EMAIL,
                APP_PASSWORD
            )

            server.sendmail(
                SENDER_EMAIL,
                parent_email,
                msg.as_string()
            )

        print("Email sent successfully!")

    except Exception as error:
        print("Email error:", error)


# ==================================================
# GOOGLE SHEETS FUNCTION
# ==================================================

def google_request(action, uid=None):

    params = {"action": action}

    if uid:
        params["uid"] = uid

    response = requests.get(
        GOOGLE_URL,
        params=params,
        timeout=(5, 15)
    )

    response.raise_for_status()

    return response.text.strip()


# ==================================================
# BACKGROUND ATTENDANCE PROCESSING
# ==================================================

executor = ThreadPoolExecutor(max_workers=3)

processed_uids = set()
uid_lock = threading.Lock()


def process_attendance(uid, student_info):

    student_name = student_info["name"]

    try:

        print("Updating Google Sheets:", student_name)

        reply = google_request("mark", uid)

        print("Google Sheets:", reply)

        if reply.startswith("SUCCESS:"):

            print(student_name, "marked PRESENT!")

            # Email runs in background worker
            send_parent_email(
                student_name,
                uid,
                student_info["parent_email"]
            )

        elif "already Present" in reply:

            print(student_name, "was already PRESENT.")

            play_voice("already_present.mp3")

        else:

            print("Google Sheets error:", reply)

            play_voice("error.mp3")

    except Exception as error:

        print("Attendance processing error:", error)

        play_voice("error.mp3")


# ==================================================
# MAIN SYSTEM
# ==================================================

bt = None
system_initialized = False

print("\n======================================")
print("     SMART SCHOOL ATTENDANCE SYSTEM")
print("======================================\n")


try:

    # STARTUP ANNOUNCEMENT

    play_voice("startup.mp3", wait=True)


    # CONNECT BLUETOOTH

    print("Connecting to Arduino Bluetooth...")

    bt = serial.Serial(
        COM_PORT,
        BAUD,
        timeout=0.1
    )

    time.sleep(1)

    # Remove old buffered serial data
    bt.reset_input_buffer()

    print("Arduino connected successfully!")


    # ==============================================
    # INITIALIZE ATTENDANCE
    # ==============================================

    print("\nResetting attendance...")

    init_reply = google_request("init")

    print("Google Sheets:", init_reply)

    if not init_reply.startswith("SUCCESS:"):

        play_voice("error.mp3")

        raise RuntimeError(
            "Attendance initialization failed: " + init_reply
        )

    system_initialized = True

    print("\nAll students initialized as ABSENT!")
    print("Waiting for RFID scans...\n")

    play_voice("initialized.mp3", wait=True)


    # ==============================================
    # FAST RFID SCANNING
    # ==============================================

    while True:

        line = bt.readline().decode(
            "utf-8",
            errors="ignore"
        ).strip()

        if not line:
            continue

        print("Bluetooth:", line)

        cleaned = line.replace(
            "ATTENDANCE SENT:",
            ""
        ).strip()

        parts = cleaned.split(",")

        if len(parts) != 2:
            continue

        uid = parts[0].strip().upper()
        status = parts[1].strip().lower()

        if status != "present":
            continue


        # CHECK STUDENT

        student_info = STUDENTS.get(uid)

        if not student_info:

            print("Unknown RFID:", uid)

            play_voice("error.mp3")

            continue


        student_name = student_info["name"]


        # ==========================================
        # PREVENT DUPLICATE SCANS
        # ==========================================

        with uid_lock:

            if uid in processed_uids:

                print(student_name, "already scanned!")

                play_voice("already_present.mp3")

                continue

            processed_uids.add(uid)


        # ==========================================
        # INSTANT VOICE ANNOUNCEMENT
        # ==========================================

        print("\nRFID DETECTED:", student_name)

        play_voice("present.mp3")

        print("Voice played immediately!")

        print("Google Sheets and email processing in background...")


        # ==========================================
        # BACKGROUND GOOGLE SHEETS + EMAIL
        # ==========================================

        executor.submit(
            process_attendance,
            uid,
            student_info
        )

        print("--------------------------------------")


except KeyboardInterrupt:

    print("\nSystem stopped by user.")


except Exception as error:

    print("\nSYSTEM ERROR:", error)

    play_voice("error.mp3", wait=True)


finally:

    # ==============================================
    # WAIT FOR BACKGROUND TASKS
    # ==============================================

    print("\nFinishing pending attendance tasks...")

    executor.shutdown(wait=True)


    # ==============================================
    # CLEAR ATTENDANCE WHEN PYTHON CLOSES
    # ==============================================

    if system_initialized:

        print("Clearing attendance records...")

        try:

            clear_reply = google_request("clear")

            print("Google Sheets:", clear_reply)

        except Exception as error:

            print("Attendance clearing error:", error)


    # ==============================================
    # CLOSE BLUETOOTH
    # ==============================================

    if bt is not None and bt.is_open:

        bt.close()

        print("Bluetooth connection closed.")


    # ==============================================
    # CLOSE AUDIO
    # ==============================================

    if AUDIO_ENABLED:
        pygame.mixer.quit()


    print("\n======================================")
    print("       SYSTEM SHUTDOWN COMPLETE")
    print("======================================")
