
import os
import io
import streamlit as st
import speech_recognition as sr
from groq import Groq
from google import genai
from gtts import gTTS
from dotenv import load_dotenv

load_dotenv()

GROQ_KEY = os.getenv("GROQ_API_KEY")
GEMINI_KEY = os.getenv("GEMINI_API_KEY")

st.set_page_config(
    page_title="Urdu English AI Teacher",
    page_icon="🎓",
    layout="centered"
)

st.markdown("""
<style>
.stApp {
    background: linear-gradient(135deg, #101827, #172554);
    color: white;
}
h1 {
    color: #60A5FA;
    text-align: center;
}
.stButton button {
    background: #2563EB;
    color: white;
    border-radius: 10px;
    border: none;
    font-weight: bold;
}
</style>
""", unsafe_allow_html=True)

st.title("🎓 Urdu English AI Teacher")
st.caption("Speak in Urdu or English and learn English with AI.")

if "messages" not in st.session_state:
    st.session_state.messages = []

with st.sidebar:
    st.header("Teacher Settings")
    speech_language = st.selectbox(
        "Your speaking language",
        ["Urdu", "English"]
    )
    st.info("Record your voice and press Send.")
    if st.button("Clear Conversation"):
        st.session_state.messages = []
        st.rerun()

def ask_teacher(question):
    system_prompt = """
You are a friendly English teacher for Pakistani beginners.
Understand Urdu and English.
Explain grammar in simple Urdu.
Teach English words with Urdu meanings.
Correct the student's mistakes politely.
Give short examples and ask simple practice questions.
Keep answers easy and encouraging.
"""

    messages = [
        {"role": "system", "content": system_prompt}
    ] + st.session_state.messages + [
        {"role": "user", "content": question}
    ]

    if GROQ_KEY:
        try:
            client = Groq(api_key=GROQ_KEY)
            response = client.chat.completions.create(
                model="openai/gpt-oss-20b",
                messages=messages
            )
            return response.choices[0].message.content
        except Exception:
            pass

    if GEMINI_KEY:
        try:
            client = genai.Client(api_key=GEMINI_KEY)
            conversation = "\n".join(
                f"{m['role']}: {m['content']}"
                for m in messages
            )
            response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=conversation
            )
            return response.text
        except Exception as e:
            return f"AI error: {e}"

    return "Please add your API keys in the .env file."

def make_voice(text):
    audio = io.BytesIO()
    language = "ur" if speech_language == "Urdu" else "en"
    gTTS(text=text, lang=language).write_to_fp(audio)
    audio.seek(0)
    return audio.getvalue()

# Show conversation
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.write(message["content"])
        if message.get("audio"):
            st.audio(message["audio"], format="audio/mp3")

st.subheader("🎤 Speak to Your Teacher")

recording = st.audio_input("Record your voice")

if st.button("Send Voice Message", type="primary"):
    if recording is None:
        st.warning("Please record your voice first.")
    else:
        try:
            recognizer = sr.Recognizer()
            audio_file = sr.AudioFile(
                io.BytesIO(recording.getvalue())
            )

            with audio_file as source:
                audio_data = recognizer.record(source)

            language_code = (
                "ur-PK" if speech_language == "Urdu"
                else "en-US"
            )

            with st.spinner("Understanding your voice..."):
                question = recognizer.recognize_google(
                    audio_data,
                    language=language_code
                )

            st.success("You said: " + question)

            with st.spinner("Your teacher is thinking..."):
                answer = ask_teacher(question)

            with st.spinner("Preparing voice answer..."):
                voice = make_voice(answer)

            st.session_state.messages.append({
                "role": "user",
                "content": question
            })

            st.session_state.messages.append({
                "role": "assistant",
                "content": answer,
                "audio": voice
            })

            st.rerun()

        except sr.UnknownValueError:
            st.error("I could not understand your voice. Please speak clearly and try again.")
        except Exception as e:
            st.error(f"Error: {e}")
