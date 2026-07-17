import re
import unicodedata

URL_PATTERN = re.compile(r"(https?://\S+|www\.\S+)", flags=re.IGNORECASE)
HTML_TAG_PATTERN = re.compile(r"<[^>]+>")
USER_PATTERN = re.compile(r"@\w+")
HASHTAG_PATTERN = re.compile(r"#(\w+)")
MULTISPACE_PATTERN = re.compile(r"\s+")

def clean_text(text: str) -> str:
    """Làm sạch tối thiểu cho PhoBERT:
    - Giữ nguyên ngữ nghĩa gốc, chỉ loại bỏ nhiễu cấu trúc (URL, HTML, mention).
    - Giữ nguyên số, dấu câu, chữ hoa, ký tự cảm xúc.
    """
    if not isinstance(text, str):
        return ""
    text = unicodedata.normalize("NFC", text)
    text = URL_PATTERN.sub(" ", text)
    text = HTML_TAG_PATTERN.sub(" ", text)
    text = USER_PATTERN.sub(" ", text)
    text = HASHTAG_PATTERN.sub(r"\1", text)
    text = re.sub(r"\*{3,}", "***", text)
    text = MULTISPACE_PATTERN.sub(" ", text).strip()

    return text
