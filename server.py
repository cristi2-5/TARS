import os
import threading
import time
import traceback

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from modules.brain import TarsBrain
from modules.listener import TarsListener
from modules.voice import TarsVoice
from modules.actions import play_youtube, open_notepad
from modules.memory import TarsMemory
from modules.speech_utils import clean_for_speech

IDLE_CHECKIN_SECONDS = 180  

app = FastAPI()

tars_memory = TarsMemory()
brain = TarsBrain(memory=tars_memory)
listener = TarsListener()
voice = TarsVoice()

_last_activity = time.time()
_brain_lock = threading.Lock() 
_pending_lock = threading.Lock()
_pending_messages = []  
_stop_idle_thread = threading.Event()


def _mark_activity():
    global _last_activity
    _last_activity = time.time()


def _speak_in_background(text):
    threading.Thread(target=voice.speak, args=(clean_for_speech(text),), daemon=True).start()


def _idle_watcher():
    while not _stop_idle_thread.is_set():
        time.sleep(15)
        if time.time() - _last_activity >= IDLE_CHECKIN_SECONDS:
            with _brain_lock:
                try:
                    message = brain.generate_checkin()
                except Exception as e:
                    print(f"\n[CHECKIN ERROR]: {e}\n")
                    _mark_activity()
                    continue

            with _pending_lock:
                _pending_messages.append(message)
            _speak_in_background(message)
            _mark_activity()  


@app.on_event("startup")
def start_idle_watcher():
    threading.Thread(target=_idle_watcher, daemon=True).start()


class ChatMessage(BaseModel):
    text: str


class MusicRequest(BaseModel):
    query: str


class NoteRequest(BaseModel):
    content: str


@app.get("/")
def serve_index():
    return FileResponse(os.path.join("static", "index.html"))


@app.get("/api/status")
def get_status():
    return {"status": "online"}


@app.post("/api/greeting")
def greeting():
    with _brain_lock:
        try:
            message = brain.generate_greeting()
        except Exception as e:
            traceback.print_exc()
            return JSONResponse(status_code=500, content={"reply": f"[eroare server: {e}]"})

    _speak_in_background(message)
    _mark_activity()
    return {"reply": message}


@app.get("/api/poll")
def poll():
    with _pending_lock:
        messages = list(_pending_messages)
        _pending_messages.clear()
    return {"messages": messages}


@app.post("/api/chat")
def chat(msg: ChatMessage):
    _mark_activity()
    try:
        with _brain_lock:
            reply = brain.generate_response(msg.text)
        _speak_in_background(reply)
        return {"reply": reply}
    except Exception as e:
        traceback.print_exc()
        return JSONResponse(status_code=500, content={"reply": f"[eroare server: {e}]"})


@app.post("/api/listen")
def listen():
    _mark_activity()
    try:
        transcript = listener.listen_once()
        if not transcript:
            return {"transcript": "", "reply": ""}

        with _brain_lock:
            reply = brain.generate_response(transcript)
        _speak_in_background(reply)
        _mark_activity()
        return {"transcript": transcript, "reply": reply}
    except Exception as e:
        traceback.print_exc()
        return JSONResponse(status_code=500, content={"transcript": "", "reply": f"[eroare server: {e}]"})


@app.post("/api/action/music")
def action_music(req: MusicRequest):
    _mark_activity()
    result = play_youtube(req.query)
    return {"result": result}


@app.post("/api/action/notepad")
def action_notepad(req: NoteRequest):
    _mark_activity()
    result = open_notepad(req.content)
    return {"result": result}


# montat la final, ca sa nu "fure" ruta "/" de mai sus
app.mount("/static", StaticFiles(directory="static"), name="static")