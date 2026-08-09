import re

_EMOJI_PATTERN = re.compile(
    "["
    "\U0001F300-\U0001FAFF"
    "\U00002600-\U000027BF"
    "\U0001F1E0-\U0001F1FF"
    "]+", flags=re.UNICODE
)

_EMOTICON_PATTERN = re.compile(r'[:;=xX]-?[)DPp(\/\\|3oO]')

_PUNCTUATION_REPLACEMENTS = {
    '—': ', ',   # em-dash
    '–': ', ',   # en-dash
    '\u2018': "'", '\u2019': "'", 
    '\u201c': '', '\u201d': '',     
    '…': '...',
}


def clean_for_speech(text):
    text = re.sub(r'\*\*', '', text)
    text = re.sub(r'\*', '', text)
    text = re.sub(r'#', '', text)
    text = re.sub(r'_', '', text)
    text = re.sub(r'`', '', text)

    for old, new in _PUNCTUATION_REPLACEMENTS.items():
        text = text.replace(old, new)

    text = text.replace("'", "")
    text = text.replace('"', "")
    text = _EMOTICON_PATTERN.sub('', text)
    text = re.sub(r'<3', '', text)
    text = _EMOJI_PATTERN.sub('', text)

    return text.strip()