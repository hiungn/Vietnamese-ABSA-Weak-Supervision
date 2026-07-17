"""
PII (Personally Identifiable Information) masking utilities.
Ensures compliance with data privacy requirements.
"""

import re
import hashlib
from typing import Optional


# Patterns for PII detection
PHONE_PATTERN = re.compile(r'(\+84|0)\d{9,10}')
EMAIL_PATTERN = re.compile(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}')
ID_CARD_PATTERN = re.compile(r'\b\d{9,12}\b')  # Vietnamese ID numbers (CMND/CCCD)
BANK_ACCOUNT_PATTERN = re.compile(r'\b\d{10,16}\b')  # Bank account numbers

# Name patterns (common Vietnamese name markers)
NAME_PREFIXES = ['anh', 'chị', 'em', 'bạn', 'mr', 'mrs', 'ms', 'ông', 'bà']
NAME_PATTERN = re.compile(
    r'\b(' + '|'.join(NAME_PREFIXES) + r')\s+([A-ZÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴĐ][a-zàáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ]+(?:\s+[A-ZÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴĐ][a-zàáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ]+)*)',
    re.IGNORECASE | re.UNICODE
)


class PIIMasker:
    """
    Mask personally identifiable information in text.

    Features:
    - Phone number masking
    - Email masking
    - Customer ID hashing
    - Name pattern detection
    """

    def __init__(self, salt: str = "dsp391m_crawler"):
        """
        Initialize PII masker.

        Args:
            salt: Salt for hashing (consistent within project)
        """
        self.salt = salt

    def mask_phone(self, text: str, replacement: str = "[PHONE]") -> str:
        """
        Mask phone numbers in text.

        Args:
            text: Input text
            replacement: Replacement string

        Returns:
            Text with phone numbers masked
        """
        return PHONE_PATTERN.sub(replacement, text)

    def mask_email(self, text: str, replacement: str = "[EMAIL]") -> str:
        """
        Mask email addresses in text.

        Args:
            text: Input text
            replacement: Replacement string

        Returns:
            Text with emails masked
        """
        return EMAIL_PATTERN.sub(replacement, text)

    def mask_id_numbers(self, text: str, replacement: str = "[ID]") -> str:
        """
        Mask potential ID card numbers in text.

        Note: This may also mask other numeric sequences.
        Use with caution on review content.

        Args:
            text: Input text
            replacement: Replacement string

        Returns:
            Text with ID numbers masked
        """
        return ID_CARD_PATTERN.sub(replacement, text)

    def mask_names(self, text: str, replacement: str = "[NAME]") -> str:
        """
        Mask potential names in text (following Vietnamese name prefixes).

        Args:
            text: Input text
            replacement: Replacement string

        Returns:
            Text with names masked
        """
        return NAME_PATTERN.sub(replacement, text)

    def mask_all(self, text: str) -> str:
        """
        Apply all masking operations.

        Args:
            text: Input text

        Returns:
            Text with all PII masked
        """
        text = self.mask_phone(text)
        text = self.mask_email(text)
        # Don't mask ID numbers in review content (too aggressive)
        # text = self.mask_id_numbers(text)
        return text

    def hash_id(self, identifier: str) -> str:
        """
        Hash an identifier (customer_id, etc.) for anonymization.

        Args:
            identifier: Original identifier

        Returns:
            Hashed identifier (first 16 chars of SHA256)
        """
        if not identifier:
            return ""

        # Convert to string if needed
        identifier = str(identifier)

        # Create salted hash
        salted = f"{self.salt}:{identifier}"
        hashed = hashlib.sha256(salted.encode()).hexdigest()

        return hashed[:16]

    def anonymize_customer_id(self, customer_id: Optional[str]) -> Optional[str]:
        """
        Anonymize customer ID.

        Args:
            customer_id: Original customer ID

        Returns:
            Anonymized ID or None
        """
        if not customer_id:
            return None

        return self.hash_id(customer_id)


def mask_review_pii(text: str) -> str:
    """
    Mask PII in review text (convenience function).

    Args:
        text: Review text

    Returns:
        Text with PII masked
    """
    masker = PIIMasker()
    return masker.mask_all(text)


def hash_customer_id(customer_id: str, salt: str = "dsp391m") -> str:
    """
    Hash customer ID (convenience function).

    Args:
        customer_id: Original customer ID
        salt: Hash salt

    Returns:
        Hashed ID
    """
    masker = PIIMasker(salt=salt)
    return masker.hash_id(customer_id)


def contains_pii(text: str) -> bool:
    """
    Check if text likely contains PII.

    Args:
        text: Input text

    Returns:
        True if PII patterns detected
    """
    if PHONE_PATTERN.search(text):
        return True
    if EMAIL_PATTERN.search(text):
        return True

    return False
