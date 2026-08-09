import os
import re
import subprocess
import pygame

os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = "hide"

class TarsVoice:
    def __init__(self):
        pygame.mixer.init()
        self.model_path = os.path.join(os.getcwd(), 'models', 'voice.onnx')
        
        if not os.path.exists(self.model_path):
            print(f"WARNING: Fișierul modelului nu a fost găsit la: {self.model_path}")

    def speak(self, text):
        clean_text = re.sub(r'\(.*?\)', '', text)        
        clean_text = re.sub(r'\[.*?\]', '', clean_text)   
        clean_text = re.sub(r'\*.*?\*', '', clean_text)   

        emoji_pattern = re.compile(
            "[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F1E0-\U0001F1FF]+",
            flags=re.UNICODE
        )
        clean_text = emoji_pattern.sub('', clean_text)

        punct_replacements = {
            '—': ', ', '–': ', ',
            '\u2018': "'", '\u2019': "'",
            '\u201c': '', '\u201d': '',
            '…': '...',
        }
        for old, new in punct_replacements.items():
            clean_text = clean_text.replace(old, new)

        clean_text = clean_text.replace("'", "")
        clean_text = re.sub(r'[:;=xX]-?[)DPp(\/\\|3oO]', '', clean_text)
        clean_text = re.sub(r'<3', '', clean_text)

        caractere_de_sters = ['#', '~', '`', '"', '*', '_']
        for char in caractere_de_sters:
            clean_text = clean_text.replace(char, '')
            
        clean_text = clean_text.strip()
        
        if not clean_text:
            print(f"\n[VOICE FALLBACK - text gol dupa curatare] {text}\n")
            return

        temp_wav = "temp_voice.wav"
        
        try:
            process = subprocess.Popen(
                ['piper', '--model', self.model_path, '--output_file', temp_wav],
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
            process.communicate(input=clean_text.encode('utf-8'))
            
            if os.path.exists(temp_wav):
                pygame.mixer.music.load(temp_wav)
                pygame.mixer.music.play()
                
                while pygame.mixer.music.get_busy():
                    pygame.time.Clock().tick(10)
                    
                pygame.mixer.music.unload()
            
        except Exception as e:
            print(f"\n[VOICE FALLBACK - TTS a esuat] {text}")
            print(f"[Eroare la procesarea audio offline: {e}]")
            
        finally:
            if os.path.exists(temp_wav):
                try:
                    os.remove(temp_wav)
                except:
                    pass