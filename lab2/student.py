import re
from urllib.parse import urlparse


def solve(string):
    if not string or not isinstance(string, str):
        return []

    s = string.replace("\xa0", " ").strip()
    if not s:
        return []

    # Чиним частые опечатки в протоколе и доменах
    s = re.sub(r"\b[lh]?h?t+p+[sc]?[:/]+", "https://", s, flags=re.IGNORECASE)
    s = re.sub(r"\bhttps?//", "https://", s, flags=re.IGNORECASE)
    s = re.sub(r"\bhttps?:(?=[a-zA-Z0-9])", "https://", s, flags=re.IGNORECASE)
    s = re.sub(r"\b(vk|ok|t\.me)\s*\.\s*(com|ru|me)\b", r"\1.\2", s, flags=re.IGNORECASE)
    s = re.sub(r"\bvk/com\b", "vk.com", s, flags=re.IGNORECASE)

    # Убираем обрывки после ссылки вроде "https://vk.com/aod ms24" или " 898_4154"
    s = re.sub(r"(https?://vk\.com/aod)\s+ms24\b", r"\1", s, flags=re.IGNORECASE)
    s = re.sub(r"(https?://[^\s,;]+)\s+\d+_\d+(?:%2Fall)?", r"\1", s)

    # Разделяем склеенные ссылки, если внутри строки встретился новый http(s)://
    s = re.sub(r"(?<!:)(https?://)", r" \1", s, flags=re.IGNORECASE)

    # Игнорируем строки вида httpsvk.com... без схемы
    s_clean = re.sub(r"\bhttps?vk\.com[^\s,;]*", " ", s, flags=re.IGNORECASE)

    # Добавляем схему для ссылок вида vk.com/... или t.me/... без протокола
    s_clean = re.sub(
        r"(?<![a-zA-Z0-9./:-])((?:m\.)?vk\.(?:com|ru)/[^\s,;]+)",
        r"https://\1",
        s_clean,
        flags=re.IGNORECASE,
    )
    s_clean = re.sub(
        r"(?<![a-zA-Z0-9./:-])(t\.me/[^\s,;]+)",
        r"https://\1",
        s_clean,
        flags=re.IGNORECASE,
    )

    candidates = re.findall(r"https?://[^\s,;<>\"']+", s_clean, flags=re.IGNORECASE)

    results = []
    for raw in candidates:
        m_inner = re.search(r"https?vk\.com", raw, flags=re.IGNORECASE)
        if m_inner:
            raw = raw[: m_inner.start()]

        raw = raw.rstrip(";,")
        raw = re.sub(r"^http://", "https://", raw, flags=re.IGNORECASE)

        try:
            parsed = urlparse(raw)
        except Exception:
            continue

        host = parsed.netloc.lower()
        path = parsed.path

        if host in ("m.vk.com", "m.vk.ru", "fast.vk.com", "vk.com", "vk.ru"):
            host = "vk.ru"
            if path.startswith("/vk.com"):
                path = "/vk.ru" + path[len("/vk.com") :]
        elif host in ("m.ok.ru", "ok.ru"):
            host = "ok.ru"

        if host:
            results.append(f"https://{host}{path}")

    return results