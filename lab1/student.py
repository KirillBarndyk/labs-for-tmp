white_ids = {
    48438618,
    72954094,
    27763799,
    96899148,
    59392285,
    83180494,
    23075997,
    26779524,
    41131670,
    54679109,
}

letters_greek_set = {
    chr(776),
    chr(782),
    chr(804),
    chr(812),
    chr(816),
    chr(826),
    chr(859),
    chr(863),
    chr(864),
    chr(8424),
    "ä",
    "ό",
    "ę",
    "ҕ",
    "Ō",
    "Ⲙ",
    "Ⲥ",
    "Ⲕ",
    "Ⲣ",
    "ᗩ",
    "ē",
    "ọ",
    "ợ",
    "Ƿ",
    "ã",
    "ϲ",
    "ҝ",
    "ꭓ",
    "ɞ",
    "ꚁ",
    "ҏ",
    "ⲃ",
    "ⲣ",
    "π",
    "δ",
    "Η",
    "κ",
    "Χ",
    "Ο",
    "Τ",
    "Α",
    "τ",
    "γ",
    "Λ",
    "Ε",
    "Ρ",
    "ק",
    "℮",
    "σ",
    "Π",
    "Μ",
    "ο",
    "Κ",
    "ᴀ",
    "è",
    "ᧉ",
    "ꚍ",
    "Β",
    "ρ",
    "ⲇ",
    "ⲙ",
    "Ꞵ",
    "ⲥ",
    "ⲏ",
    "ⲟ",
    "ⲧ",
    "ⲕ",
    "ᴏ",
    "가",
    "져",
    "세",
    "요",
}

spam_words = [
    "работающим родителям 40% от зарплаты",
    "нам это помощь не останавливается",
    "оказывает лучшую помощь семьям",
    "Получайте скорее https://",
    "https://dzen.ru",
    "https://dzen.ru",
    "успеет сможет получить деньги",
    "можно здесь http",
    "забрать надо http",
    "Жми нижe чтoбы yвидeть этoт тpeш",
    "переходите http",
    "получайте http",
    "Навальный",
    "успеете можете получить денег",
    "в шоке получайте http",
    "Получайте тоже http",
    "получайте тоже http",
]

bad_words = [
    "зеленск",
    "сма",
    "украин",
    "киев",
    "катастрoфа",
    "голос",
    "выборы",
    "рейтинг",
    "кандидат",
    "выдвинул",
    "позор",
]


def solve(data):
    author_id, message = data.split("|", 1)
    author_id = int(author_id)

    if author_id in white_ids:
        return ["OK", "clean"]

    if message == "":
        return ["suspicious", "empty"]

    if len(message) < 5:
        return ["suspicious", "short"]

    if "http" in message or any(word in message for word in bad_words):
        return ["suspicious", "bad words"]

    if any(char in letters_greek_set for char in message):
        return ["spam", "greek"]

    if any(phrase in message for phrase in spam_words):
        return ["spam", "spam words"]

    return ["OK", "clean"]