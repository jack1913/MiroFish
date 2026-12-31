import json
import os
import threading
from flask import request, has_request_context

_thread_local = threading.local()

# Used when a request or thread names no supported language, and for missing keys.
DEFAULT_LOCALE = 'en'

_locales_dir = os.path.join(os.path.dirname(__file__), '..', '..', '..', 'locales')

# Load language registry
with open(os.path.join(_locales_dir, 'languages.json'), 'r', encoding='utf-8') as f:
    _languages = json.load(f)

# Load translation files
_translations = {}
for filename in os.listdir(_locales_dir):
    if filename.endswith('.json') and filename != 'languages.json':
        locale_name = filename[:-5]
        with open(os.path.join(_locales_dir, filename), 'r', encoding='utf-8') as f:
            _translations[locale_name] = json.load(f)


def set_locale(locale: str):
    """Set locale for current thread. Call at the start of background threads."""
    _thread_local.locale = locale


def get_locale() -> str:
    if has_request_context():
        raw = request.headers.get('Accept-Language')
        return raw if raw in _translations else DEFAULT_LOCALE
    return getattr(_thread_local, 'locale', DEFAULT_LOCALE)


def t(key: str, **kwargs) -> str:
    locale = get_locale()
    messages = _translations.get(locale, _translations[DEFAULT_LOCALE])

    value = messages
    for part in key.split('.'):
        if isinstance(value, dict):
            value = value.get(part)
        else:
            value = None
            break

    if value is None:
        value = _translations[DEFAULT_LOCALE]
        for part in key.split('.'):
            if isinstance(value, dict):
                value = value.get(part)
            else:
                value = None
                break

    if value is None:
        return key

    if kwargs:
        for k, v in kwargs.items():
            value = value.replace(f'{{{k}}}', str(v))

    return value


def get_language_instruction() -> str:
    locale = get_locale()
    return _languages.get(locale, _languages[DEFAULT_LOCALE])['llmInstruction']


def get_language_name() -> str:
    """The language's own name, for the place in a prompt that describes the output."""
    return _languages[get_locale()]['label']


def get_strict_language_instruction() -> str:
    """Language rule for prompts whose own text is Chinese.

    The short instruction alone is not enough there: with it, a report requested
    in Polish came out in Chinese. The same goes for simulated agents that have
    already answered in another language.
    """
    instruction = get_language_instruction()
    if get_locale() == 'zh':
        return instruction
    return (
        f"IMPORTANT: {instruction} The output language is "
        f"{get_language_name()}. Write all text in that language, including "
        "titles and headings, even though these instructions, earlier messages or "
        "tool results are in another language. Translate what you quote from them. "
        "Keep names of people, places and organizations, JSON keys, and required "
        "markers and values exactly as specified."
    )
