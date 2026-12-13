import re
from pypdf import PdfReader
from deep_translator import GoogleTranslator, MyMemoryTranslator

NEG_WORDS = [
    # Русский
    "не выявлен", "не выявлена", "не выявлено", "не обнаружен", "не обнаружена",
    "отсутствует", "отсутствуют", "исключен", "исключена", "исключено",
    "нет ", "без ", "отрицает", "не отмечается", "не наблюдалось",
    # Английский
    "no ", "not ", "without ", "absent", "ruled out", "negative for", "denies",
    # Китайский
    "无", "未见", "排除", "否认",
    # Испанский / Португальский / Французский / Немецкий
    "sin ", "ausencia de", "negativo para", "sem ", "ausência de",
    "sans ", "absence de", "ohne ", "kein ", "keine "
]

def read_pdf(file):
    reader = PdfReader(file)
    txt = ""
    for p in reader.pages:
        txt += (p.extract_text() or "") + "\n"
    return txt.strip()

def hide_pii(text):
    cnt = 0
    # Сначала убираем служебные слова перед ФИО, чтобы захватить все 3 слова имени
    rules = [
        (r"(?:Пациент|Patient|Больной|Ребенок)[:\s]+([А-ЯЁA-Z][а-яёa-z]+(?:\s+[А-ЯЁA-Z][а-яёa-z]+){1,2})", "[HIDDEN_NAME]"),
        (r"\b[А-ЯЁA-Z][а-яёa-z]+\s+[А-ЯЁA-Z][а-яёa-z]+\s+[А-ЯЁA-Z][а-яёa-z]+\b", "[HIDDEN_NAME]"),
        (r"\b\d{1,2}[./-]\d{1,2}[./-]\d{2,4}\b", "[HIDDEN_DATE]"),
        (r"\b\d{4}[./-]\d{1,2}[./-]\d{1,2}\b", "[HIDDEN_DATE]"),
        (r"\+?\d[\d\s\-\(\)]{8,}\d", "[HIDDEN_PHONE]"),
        (r"(?:адрес|address)[:\s]+[^\n;]+?(?=[.\n;]\s*[А-ЯЁA-Z]|$)", "[HIDDEN_ADDR]"),
        (r"(?:г\.|гор\.|ул\.|улица|пр\.|проспект|д\.|дом|кв\.)\s*[А-ЯЁа-яёA-Za-z0-9\-\s,\.]+?(?=\s+[А-ЯЁA-Z][а-яёa-z]{3,}|\n|$)", "[HIDDEN_ADDR]")
    ]
    res = text
    for pat, tok in rules:
        res, k = re.subn(pat, tok, res, flags=re.IGNORECASE if "адрес" in pat else 0)
        cnt += k
    return res, cnt

def parse_clauses(clean_txt):
    t = re.sub(r"\[HIDDEN_[A-Z]+\]", "", clean_txt)
    sents = re.split(r"[.;!\n。；！？]+", t)
    items = []

    intro_noise = [
        r"^.*?\bpresents with\b", r"^.*?\bжалобы на\b", r"^.*?\bотмечаются\b",
        r"^.*?\bвыявлены\b", r"^.*?\bпри осмотре\b", r"^.*?主要症状为",
        r"^.*?\bpresenta\b", r"^.*?\bsymptômes\b"
    ]

    for s in sents:
        s = s.strip()
        if len(s) < 2:
            continue
        for pat in intro_noise:
            s = re.sub(pat, "", s, flags=re.IGNORECASE).strip()

        parts = re.split(r"[,，、]|\bи\b|\band\b|\bа также\b|\by\b|\bet\b|\bund\b|以及", s)
        for p in parts:
            phrase = p.strip(" :-—–\t")
            if len(phrase) < 2:
                continue
            low = " " + phrase.lower() + " "
            neg = any(w in low for w in NEG_WORDS)

            symp = phrase
            for w in NEG_WORDS:
                symp = re.sub(re.escape(w.strip()), "", symp, flags=re.IGNORECASE).strip()
            symp = re.sub(r"\b(is|are|was|were)\b\s*$", "", symp, flags=re.IGNORECASE).strip()

            if len(symp) >= 2:
                items.append({
                    "orig": phrase,
                    "clean": symp,
                    "excluded": neg
                })
    return items

def to_eng(text):
    # Если текст уже на английском (только латиница и цифры), не тратим время на перевод
    if re.fullmatch(r"[A-Za-z0-9\s\-\(\)/',]+", text):
        return text

    has_zh = bool(re.search(r"[\u4e00-\u9fff]", text))
    has_ru = bool(re.search(r"[А-Яа-яЁё]", text))
    src_g = "zh-CN" if has_zh else ("ru" if has_ru else "auto")

    try:
        res = GoogleTranslator(source=src_g, target="en").translate(text)
        if res and res.lower() != text.lower():
            return res
    except Exception:
        pass

    if has_zh or has_ru:
        src_m = "zh-CN" if has_zh else "ru-RU"
        try:
            res = MyMemoryTranslator(source=src_m, target="en-GB").translate(text)
            if res:
                return res
        except Exception:
            pass

    return text
