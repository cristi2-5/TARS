import os
import re
import subprocess
import tempfile
import webbrowser
import requests
from groq import Groq
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv("GROQ_API_KEY")


_compound_client = Groq(api_key=api_key)

"""cauta pe yt si deschide primul rezultat direct in browser"""
def play_youtube(query: str) -> str:
    try:
        resp = requests.get(
            "https://www.youtube.com/results",
            params={"search_query": query},
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=5
        )
        video_ids = re.findall(r"watch\?v=([\w-]{11})", resp.text)
        if video_ids:
            url = f"https://www.youtube.com/watch?v={video_ids[0]}"
        else:
            url = f"https://www.youtube.com/results?search_query={requests.utils.quote(query)}"
    except Exception:
        url = f"https://www.youtube.com/results?search_query={requests.utils.quote(query)}"

    webbrowser.open(url)
    return f"Opened YouTube and started playing: {query}"

"""scrie textul intr un fisier temporar si il deschide in notepad"""
def open_notepad(content: str) -> str:
    tmp_dir = tempfile.gettempdir()
    filepath = os.path.join(tmp_dir, "tars_note.txt")
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)
    subprocess.Popen(["notepad.exe", filepath])
    return "Opened Notepad with the requested note."


def search_current_info(query: str) -> str:
    try:
        response = _compound_client.chat.completions.create(
            model="groq/compound-mini",
            messages=[{"role": "user", "content": query}],
        )
        return response.choices[0].message.content
    except Exception as e:
        return f"Couldn't look that up right now: {e}"


"""schema folosita pentru tooluri"""
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "remember_fact",
            "description": (
                "Permanently remember a real fact Cristi states about himself. "
                "NOT for jokes, questions, or things mentioned only in passing."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "key": {"type": "string", "description": "short label, e.g. 'hobby'"},
                    "value": {"type": "string", "description": "the fact, in his words"}
                },
                "required": ["key", "value"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "play_youtube",
            "description": (
                "Open YouTube and play a song/video from Cristi's CURRENT message only. "
                "Don't reuse an earlier artist/song unless he refers back to it."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "song/artist/query from current message"}
                },
                "required": ["query"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "open_notepad",
            "description": (
                "Open Notepad with text pre-written. ONLY when explicitly asked to write down, "
                "note, or save something - not for jokes or normal answers."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "content": {"type": "string", "description": "text to write"}
                },
                "required": ["content"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "search_current_info",
            "description": (
                "Look up current/real-time info (news, weather, sports, prices) beyond your "
                "training knowledge. NOT for jokes, opinions, or facts about Cristi."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "question to look up"}
                },
                "required": ["query"]
            }
        }
    }
]