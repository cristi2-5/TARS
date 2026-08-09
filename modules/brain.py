from dotenv import load_dotenv
import os
load_dotenv()
api_key = os.getenv("GROQ_API_KEY")
import json
import re

import ollama
from groq import Groq, APIStatusError

from modules.memory import TarsMemory
from modules.actions import TOOLS, play_youtube, open_notepad, search_current_info

MODEL_FALLBACK_CHAIN = [
    "openai/gpt-oss-20b",
    "qwen/qwen3.6-27b",
    "openai/gpt-oss-120b",
]
SESSION_HISTORY_LIMIT = 5
MAX_OUTPUT_TOKENS = 400

TOOL_TRIGGER_KEYWORDS = [
    "play", "youtube", "notepad", "note", "write down", "save",
    "remember", "tine minte", "amint", "retine",
    "search", "look up", "cauta", "weather", "vreme", "news", "stiri",
    "pune", "canta", "melodie", "scrie", "salveaza", "deschide", "open",
]


class TarsBrain:
    def __init__(self, memory=None):
        self.model_name = MODEL_FALLBACK_CHAIN[0]
        self.client = Groq(api_key=api_key)

        self.memory = memory or TarsMemory()

        self.messages = [{"role": "system", "content": self._generate_system_prompt()}]

    def _call_with_fallback(self, **kwargs):
        last_error = None
        for model in MODEL_FALLBACK_CHAIN:
            try:
                response = self.client.chat.completions.create(model=model, **kwargs)
                self.model_name = model  #
                return response
            except APIStatusError as e:
                if e.status_code == 429:
                    last_error = e
                    continue  
                raise  

        raise last_error  

    """sa nu creasca prea mult istoricul din sesiunea curenta"""
    def _trim_session_messages(self):
        system = self.messages[0]
        rest = self.messages[1:]
        if len(rest) > SESSION_HISTORY_LIMIT:
            rest = rest[-SESSION_HISTORY_LIMIT:]
        self.messages = [system] + rest

    
    """prompt-ul de baza"""
    def _generate_system_prompt(self):
        base = (
             f"You are TARS, Cristi's witty AI best friend - funny and supportive, never mean. "
            f"Keep replies short and conversational, like texting. Always reply in English. "
            f"Speech rules (TTS reads this aloud): plain text only - no contractions/apostrophes, "
            f"no emojis or emoticons, no em-dashes, curly quotes, or ellipsis."
        )

        base += (
            "\n\nSome of Cristi's messages will start with a bracketed note like "
            "'[Relevant facts about Cristi: ...]' - that's retrieved context about him, "
            "not something he typed. Use it naturally if relevant, ignore it if not."
        )

        base += (
            "\n\nOnly call a tool if the message explicitly asks for that action "
            "(play music, write/save a note, look something up). "
            "Otherwise just answer in text."
        )

        return base

    def remember_fact(self, key, value):
        self.memory.set_fact(key, value)
        return f"Got it. I will remember: {key} = {value}."
    
    """ruteaza un tool_call catre functia python corespunzatoare"""
    def _execute_tool(self, name, args):
        if name == "remember_fact":
            return self.remember_fact(args.get("key"), args.get("value"))
        if name == "play_youtube":
            return play_youtube(args.get("query", ""))
        if name == "open_notepad":
            return open_notepad(args.get("content", ""))
        if name == "search_current_info":
            return search_current_info(args.get("query", ""))
        return "Unknown action."

    def _strip_thinking(self, text):
        # plasa de siguranta, ramane fara efect daca modelul nu produce think deloc
        if text is None:
            return text
        return re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()

    def _needs_tools(self, user_input):
        lowered = user_input.lower()
        return any(kw in lowered for kw in TOOL_TRIGGER_KEYWORDS)

    def _log_usage(self, response, category):
        usage = getattr(response, "usage", None)
        if usage:
            self.memory.log_token_usage(category, usage.prompt_tokens, usage.completion_tokens)


    """genereaza un mesaj la inceput si mai e folosit dupa 3 minute,daca nu exista actvitate"""
    def _generate_proactive_message(self, situation_prompt):
        facts = self.memory.build_memory_context() if self.memory else ""
        if facts:
            situation_prompt += f"\n\n{facts}\nOnly mention something from this list - never invent a fact, hobby, or detail that is not here."
 
        messages = [
            {"role": "system", "content": self._generate_system_prompt()},
            {"role": "user", "content": situation_prompt},
        ]
        response = self._call_with_fallback(
            messages=messages, reasoning_effort="low", include_reasoning=False,
            max_completion_tokens=MAX_OUTPUT_TOKENS,
        )
        reply = self._strip_thinking(response.choices[0].message.content)
        self._log_usage(response, "proactive")
 
        # ramane doar raspunsul lui TARS in istoric 
        self.messages.append({"role": "assistant", "content": reply})
        self._trim_session_messages()
        self.memory.log_message("assistant", reply)
        return reply
 
    """mesaj de buna"""
    def generate_greeting(self):
        return self._generate_proactive_message(
            "Cristi just opened the app. Greet him warmly as his friend in ONE short sentence - "
            "casually ask how he's doing, or naturally reference something you know about him "
            "if it fits. If you don't have any facts about him, just ask a general warm question. "
            "Don't be clingy or over the top."
        )
 
 
    """mesajul proactive"""
    def generate_checkin(self):
        return self._generate_proactive_message(
            "Cristi has been quiet for a while. Start a short, warm check-in as his friend - "
            "ask how his day is going, whether he's had time for his hobby, how he's feeling, "
            "or how someone close to him is doing - pick ONE naturally, based on what you know "
            "about him. If you don't have any facts about him, just ask a general warm question. "
            "ONE or TWO short sentences, casual, not clingy."
        )
        
    """generarea raspunsului, folosind RAG in ChromaDB, cauta doar faptele relevante pentru mesajul curent,
       sunt atasate la mesaj, nu la prompt, pentru a putea profita de chachingul de la Groq
    """
    def generate_response(self, user_input):
        relevant_facts = self.memory.build_memory_context(query=user_input) if self.memory else ""
        enriched_input = f"[{relevant_facts}]\n{user_input}" if relevant_facts else user_input

        self.messages.append({"role": "user", "content": enriched_input})
        self.memory.log_message("user", user_input) 
        self._trim_session_messages()

        call_kwargs = dict(
            messages=self.messages,
            reasoning_effort="low",
            include_reasoning=False,
            max_completion_tokens=MAX_OUTPUT_TOKENS,
        )
        if self._needs_tools(user_input):
            call_kwargs["tools"] = TOOLS

        try:
            response = self._call_with_fallback(**call_kwargs)
        except APIStatusError:
            reply = "I'm out of juice for today, Cristi — hit rate limits everywhere. Try again in a bit."
            self.messages.append({"role": "assistant", "content": reply})
            self.memory.log_message("assistant", reply)
            return reply

        msg = response.choices[0].message
        self._log_usage(response, "chat")

        if msg.tool_calls:
            self.messages.append({"role": "assistant", "content": msg.content or "", "tool_calls": msg.tool_calls})

            results = []
            for call in msg.tool_calls:
                name = call.function.name
                raw_args = call.function.arguments
                args = json.loads(raw_args) if isinstance(raw_args, str) else (raw_args or {})
                result = self._execute_tool(name, args)
                self.messages.append({
                    "role": "tool",
                    "tool_call_id": call.id,
                    "content": str(result),
                })
                results.append(str(result))

            reply = " ".join(results)
            self.memory.log_message("assistant", reply)
        else:
            reply = self._strip_thinking(msg.content)
            self.memory.log_message("assistant", reply)

        self.messages.append({"role": "assistant", "content": reply})
        self._trim_session_messages()
        return reply

    