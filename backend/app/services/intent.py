"""Conservative rules for self-contained messages. Unknown topics go to search."""

import re
import unicodedata

from ..schemas import Intent

GREETINGS = {
    "hi", "hello", "hey", "hiya", "hi there", "hello there", "hey there",
    "good morning", "good afternoon", "good evening", "how are you",
    "what s up", "whats up", "what up", "good day", "greetings", "how are you doing",
}

GRATITUDE = {
    "thanks", "thank you", "thank you so much", "thank you very much",
    "thanks a lot", "many thanks", "thank you for your help", "thx", "thanks so much",
}

ACKNOWLEDGMENTS = {
    "ok", "o k", "okay", "got it", "understood", "i understand",
    "alright", "all right", "sounds good", "noted",
}

FAREWELLS = {
    "bye", "goodbye", "good bye", "see you", "see you later",
    "take care", "good night", "have a nice day", "see you soon", "goodnight",
}

# Match complete phrases, longest first, so "Hi hello" and "OK, thanks" work.
_SOCIAL: dict[str, Intent] = {
    **dict.fromkeys(GREETINGS, "greeting"),
    **dict.fromkeys(GRATITUDE, "gratitude"),
    **dict.fromkeys(ACKNOWLEDGMENTS, "acknowledgment"),
    **dict.fromkeys(FAREWELLS, "farewell"),
}
_PHRASE = re.compile(
    r"(?:" + "|".join(map(re.escape, sorted(_SOCIAL, key=len, reverse=True))) + r")(?= |$)"
)

# Full matches keep additional context (e.g. weather affecting inflation,
# payments at a pizza shop or NBC sponsorship of football) eligible for search.
_ATHLETE = r"(?:(?:lionel )?messi|(?:cristiano )?ronaldo|neymar)"
_DISH = r"(?:(?:a|an|some|homemade) )?(?:pizza|pasta|cake|bread|fried rice|soup|cookies)"
OUT_OF_SCOPE = (
    rf"(?:who is|who s|whos|tell me about|give me a biography of) {_ATHLETE}",
    rf"(?:how (?:to|do i|can i)|teach me to) (?:cook|make|bake|prepare) {_DISH}",
    rf"(?:(?:give me |show me )?(?:a )?recipe for {_DISH}|{_DISH} recipe)",
    r"(?:(?:what is|what s|whats|how is|how s) )?(?:the )?weather"
    r"(?: forecast)?(?: like)?(?: in (?:phnom penh|siem reap|cambodia))?"
    r"(?: today| tomorrow| right now| this week)?",
    r"who (?:won|wins) (?:the )?(?:world cup|football match|champions league)(?: \d{4})?",
    r"(?:tell|give|show) me (?:a |another )?(?:funny )?joke",
    r"(?:what is|what s|whats|name) the capital(?: city)? of "
    r"(?:france|japan|china|thailand|vietnam|cambodia|germany|italy|australia)",
)


# Other scripts and unmistakable Latin-script introductions are unsupported.
# Short English keywords, acronyms and document numbers should still be searchable.
_OTHER_LANGUAGE = re.compile(
    r"^(?:hola|gracias|bonjour|merci|salut|bonsoir|buenos dias|buenas tardes|"
    r"ciao|grazie|hallo|danke|olá|obrigado|xin chào|cảm ơn|"
    r"qué es|que es|cómo funciona|cuál es|qu est ce que|quel est|quelle est|"
    r"comment fonctionne|was ist|wie funktioniert|o que é|apa itu)(?: |$)"
)


def normalize_text(query: str) -> str:
    text = unicodedata.normalize("NFKC", query).casefold()
    text = "".join(
        char if unicodedata.category(char)[0] in "LMN" else " " for char in text
    )
    return " ".join(text.split())


def classify_query(query: str) -> tuple[Intent, str]:
    """Classify once and retain the English topic for evidence checks."""
    text = normalize_text(query)
    if any(ch.isalpha() and "LATIN" not in unicodedata.name(ch, "") for ch in text):
        return "unsupported_language", ""

    intent: Intent = "search"
    while match := _PHRASE.match(text):
        intent = _SOCIAL[match.group()]
        text = text[match.end():].lstrip()
    if not text:
        return intent, ""

    text = text.removeprefix("please ").removesuffix(" please")
    if _OTHER_LANGUAGE.match(text):
        return "unsupported_language", ""
    if any(re.fullmatch(pattern, text) for pattern in OUT_OF_SCOPE):
        return "out_of_scope", ""
    return "search", text


def detect_intent(query: str) -> Intent:
    return classify_query(query)[0]


INTENT_RESPONSES = {
    "unsupported_language": "I currently support English only. Please ask your question in English.",
    "greeting": "Hello! What would you like to know about the National Bank of Cambodia?",
    "gratitude": "You're welcome! Feel free to ask another question.",
    "acknowledgment": "All right! Let me know if you need more information.",
    "farewell": "Goodbye! Have a great day.",
    "out_of_scope": (
        "I can help with National Bank of Cambodia information. "
        "Try asking about banking regulations, payments or monetary policy."
    ),
    "no_results": (
        "I couldn't find relevant information in the available NBC documents. "
        "Try a different keyword or a Prakas number."
    ),
}
