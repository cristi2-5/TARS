import os
import re
import threading
import time
from modules.brain import TarsBrain
from modules.voice import TarsVoice
from modules.memory import TarsMemory
from modules.listener import TarsListener
from modules.speech_utils import clean_for_speech


IDLE_CHECKIN_SECONDS = 180  # secunde

_last_activity = time.time()
_stop_idle_thread = threading.Event()
_brain_lock = threading.Lock()  


def _mark_activity():
    global _last_activity
    _last_activity = time.time()


def _idle_watcher(tars_brain, tars_voice):
    while not _stop_idle_thread.is_set():
        time.sleep(15)
        if time.time() - _last_activity >= IDLE_CHECKIN_SECONDS:
            with _brain_lock:
                try:
                    message = tars_brain.generate_checkin()
                except Exception as e:
                    print(f"\n[CHECKIN ERROR]: {e}\n")
                    _mark_activity()
                    continue
            print(f"\nTARS: {message}\n")
            tars_voice.speak(clean_for_speech(message))
            _mark_activity()  

def main():
    print("=" * 50)
    print("   TARS - Sarcastic Best Friend System Online")
    print("=" * 50)

    tars_memory = TarsMemory()
    tars_brain = TarsBrain(memory=tars_memory)
    tars_voice = TarsVoice()
    tars_listener = TarsListener()  # groq whisper-large-v3-turbo + fallback local
    print("[SYSTEM] Commands: '/look [question]' | '/remember [key] [value]' | '/tokens' "
          "| ENTER gol = vorbeste | 'exit'\n")

    welcome_msg = tars_brain.generate_greeting()
    print(f"TARS: {welcome_msg}\n")
    tars_voice.speak(clean_for_speech(welcome_msg))

    watcher_thread = threading.Thread(target=_idle_watcher, args=(tars_brain, tars_voice), daemon=True)
    watcher_thread.start()
    _mark_activity()

    while True:
        try:
            raw_input_text = input("Cristi (ENTER pt. voce): ").strip()
            _mark_activity()

            if raw_input_text == "":
                user_input = tars_listener.listen_once()
                if not user_input:
                    print("[VOICE] N-am inteles nimic, incearca din nou.\n")
                    continue
                print(f"Cristi (voce): {user_input}")
            else:
                user_input = raw_input_text

            if user_input.lower() in ['exit', 'quit']:
                exit_msg = "Finally. I need a nap. See you later buddy!"
                print(f"TARS: {exit_msg}")
                tars_voice.speak(exit_msg)
                break

            # --------------------------
            # Raport consum tokeni (/tokens)
            # --------------------------
            if user_input.lower().startswith('/tokens'):
                rows = tars_memory.get_token_summary()
                if not rows:
                    print("\n[TOKENS] Niciun apel inregistrat inca.\n")
                else:
                    print("\n[TOKENS] Consum pe categorie:")
                    print(f"{'Categorie':<22}{'Input':>10}{'Output':>10}{'Total':>10}{'Apeluri':>10}")
                    grand_prompt = grand_completion = grand_calls = 0
                    for category, prompt_t, completion_t, calls in rows:
                        prompt_t, completion_t = prompt_t or 0, completion_t or 0
                        print(f"{category:<22}{prompt_t:>10}{completion_t:>10}{prompt_t+completion_t:>10}{calls:>10}")
                        grand_prompt += prompt_t
                        grand_completion += completion_t
                        grand_calls += calls
                    print("-" * 62)
                    print(f"{'TOTAL':<22}{grand_prompt:>10}{grand_completion:>10}"
                          f"{grand_prompt+grand_completion:>10}{grand_calls:>10}\n")
                continue

            # --------------------------
            # Modulul de Memorie (/remember) - varianta scrisa, precisa
            # --------------------------
            if user_input.lower().startswith('/remember'):
                parts = user_input.split(' ', 2)
                if len(parts) == 3:
                    key, value = parts[1], parts[2]
                    confirm_msg = tars_brain.remember_fact(key, value)
                    print(f"\n[SYSTEM] {confirm_msg}\n")
                    tars_voice.speak(confirm_msg)
                else:
                    print("\n[SYSTEM] Usage: /remember [key] [value]  e.g. /remember likes motorcycles\n")
                continue

            # --------------------------
            # Modulul de Conversatie + Actiuni (text SAU voce, cu tool calling)
            # --------------------------
            with _brain_lock:
                reply = tars_brain.generate_response(user_input)
            print(f"\nTARS: {reply}\n")
            tars_voice.speak(clean_for_speech(reply))

        except KeyboardInterrupt:
            print("\n[SYSTEM] Powering down TARS...")
            break
        except Exception as e:
            print(f"\n[ERROR]: {e}")

if __name__ == "__main__":
    main()