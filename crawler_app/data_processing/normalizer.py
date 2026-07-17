"""
Text normalization utilities for Vietnamese e-commerce reviews.
Extends patterns from phobert-api/utils.py.
"""

import re
import unicodedata
from typing import List, Optional


# Regex patterns for text cleaning
URL_PATTERN = re.compile(r"(https?://\S+|www\.\S+)", flags=re.IGNORECASE)
HTML_TAG_PATTERN = re.compile(r"<[^>]+>")
USER_PATTERN = re.compile(r"@\w+")
HASHTAG_PATTERN = re.compile(r"#(\w+)")
MULTISPACE_PATTERN = re.compile(r"\s+")

# Emoji pattern (comprehensive Unicode ranges)
EMOJI_PATTERN = re.compile(
    "["
    "\U0001F600-\U0001F64F"  # Emoticons
    "\U0001F300-\U0001F5FF"  # Symbols & pictographs
    "\U0001F680-\U0001F6FF"  # Transport & map symbols
    "\U0001F700-\U0001F77F"  # Alchemical symbols
    "\U0001F780-\U0001F7FF"  # Geometric shapes extended
    "\U0001F800-\U0001F8FF"  # Supplemental arrows-C
    "\U0001F900-\U0001F9FF"  # Supplemental symbols and pictographs
    "\U0001FA00-\U0001FA6F"  # Chess symbols
    "\U0001FA70-\U0001FAFF"  # Symbols and pictographs extended-A
    "\U00002702-\U000027B0"  # Dingbats
    "\U000024C2-\U0001F251"  # Enclosed characters
    "\U0001F1E0-\U0001F1FF"  # Flags
    "]+",
    flags=re.UNICODE
)

# Common spam patterns in Vietnamese e-commerce reviews
SPAM_PATTERNS = [
    re.compile(r"^(ok|good|nice|tốt|hay|đẹp|ổn|được)[.!]*$", re.IGNORECASE),
    re.compile(r"^\.{3,}$"),
    re.compile(r"^\d+$"),
    re.compile(r"^[^\w]+$"),  # Only symbols
    re.compile(r"^(\w)\1{5,}$"),  # Repeated single character
    re.compile(r"^(shop|giao|ok|tốt|đẹp|hay)(\s+(shop|giao|ok|tốt|đẹp|hay))*[.!]*$", re.IGNORECASE),
]


class ReviewNormalizer:
    """
    Normalize Vietnamese e-commerce reviews for sentiment analysis.

    Features:
    - Unicode normalization (NFC)
    - URL and HTML removal
    - Emoji separation/extraction
    - Spam detection
    - Text length validation
    """

    def __init__(
        self,
        separate_emojis: bool = True,
        remove_mentions: bool = True,
        min_length: int = 5,
        max_repeat_ratio: float = 0.5
    ):
        """
        Initialize normalizer.

        Args:
            separate_emojis: Add spaces around emojis
            remove_mentions: Remove @mentions
            min_length: Minimum text length for spam detection
            max_repeat_ratio: Maximum ratio of repeated words for spam detection
        """
        self.separate_emojis = separate_emojis
        self.remove_mentions = remove_mentions
        self.min_length = min_length
        self.max_repeat_ratio = max_repeat_ratio

    def normalize(self, text: str) -> str:
        """
        Full normalization pipeline.

        Args:
            text: Raw review text

        Returns:
            Normalized text
        """
        if not isinstance(text, str):
            return ""

        # Unicode normalization (NFC for Vietnamese)
        text = unicodedata.normalize("NFC", text)

        # Remove URLs
        text = URL_PATTERN.sub(" ", text)

        # Remove HTML tags
        text = HTML_TAG_PATTERN.sub(" ", text)

        # Remove @mentions
        if self.remove_mentions:
            text = USER_PATTERN.sub(" ", text)

        # Keep hashtag content but remove #
        text = HASHTAG_PATTERN.sub(r"\1", text)

        # Collapse multiple asterisks
        text = re.sub(r"\*{3,}", "***", text)

        # Separate emojis with spaces (preserve for sentiment)
        if self.separate_emojis:
            text = EMOJI_PATTERN.sub(r" \g<0> ", text)

        # Normalize whitespace
        text = MULTISPACE_PATTERN.sub(" ", text).strip()

        return text

    def extract_emojis(self, text: str) -> List[str]:
        """
        Extract all emojis from text.

        Args:
            text: Input text

        Returns:
            List of emojis found
        """
        return EMOJI_PATTERN.findall(text)

    def is_spam(self, text: str) -> bool:
        """
        Detect if text is likely spam/low-quality.

        Args:
            text: Normalized text

        Returns:
            True if detected as spam
        """
        text = text.strip()

        # Too short
        if len(text) < self.min_length:
            return True

        # Match known spam patterns
        for pattern in SPAM_PATTERNS:
            if pattern.match(text):
                return True

        # Check for excessive word repetition
        words = text.lower().split()
        if len(words) > 3:
            unique_ratio = len(set(words)) / len(words)
            if unique_ratio < self.max_repeat_ratio:
                return True

        return False

    def get_text_stats(self, text: str) -> dict:
        """
        Get statistics about the text.

        Args:
            text: Input text

        Returns:
            Dict with text statistics
        """
        normalized = self.normalize(text)
        emojis = self.extract_emojis(text)
        words = normalized.split()

        return {
            "original_length": len(text),
            "normalized_length": len(normalized),
            "word_count": len(words),
            "emoji_count": len(emojis),
            "unique_word_ratio": len(set(words)) / len(words) if words else 0,
            "is_spam": self.is_spam(normalized),
        }


def clean_text(text: str) -> str:
    """
    Simple text cleaning function (backward compatible with utils.py).

    Args:
        text: Raw text

    Returns:
        Cleaned text
    """
    normalizer = ReviewNormalizer(separate_emojis=False)
    return normalizer.normalize(text)


def batch_normalize(texts: List[str], filter_spam: bool = True) -> List[str]:
    """
    Normalize a batch of texts.

    Args:
        texts: List of raw texts
        filter_spam: Remove spam texts from result

    Returns:
        List of normalized texts
    """
    normalizer = ReviewNormalizer()
    results = []

    for text in texts:
        normalized = normalizer.normalize(text)

        if filter_spam and normalizer.is_spam(normalized):
            continue

        results.append(normalized)

    return results


def detect_language(text: str) -> str:
    """
    Simple language detection (Vietnamese vs other).

    Args:
        text: Input text

    Returns:
        "vi" for Vietnamese, "other" otherwise
    """
    # Vietnamese-specific characters
    vn_chars = set("àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ")

    text_lower = text.lower()
    vn_char_count = sum(1 for c in text_lower if c in vn_chars)

    # If more than 5% Vietnamese characters, likely Vietnamese
    if len(text) > 0 and vn_char_count / len(text) > 0.05:
        return "vi"

    return "other"
