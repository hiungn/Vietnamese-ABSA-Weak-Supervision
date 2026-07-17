"""
Snorkel Labeling Functions for ABSA — Weak Supervision
=======================================================
Input : data/processed/tiki_clean.csv  (training pool, NOT gold)
Output: data/processed/tiki_labeled_snorkel.csv

Dùng Snorkel LabelModel thay vì custom majority vote để:
  - Tự động học trọng số của từng LF (không equal-weight)
  - Xử lý tương quan giữa các LF (correlation-aware)
  - Output probabilistic labels thay vì hard labels
  - Hỗ trợ ABSTAIN (-1) khi LF không chắc chắn

So sánh với baseline: data/processed/tiki_labeled_noisy.csv (custom majority vote)

Install: pip install snorkel
"""

import re
import numpy as np
import pandas as pd
from pathlib import Path

# Snorkel imports
try:
    from snorkel.labeling import labeling_function, LFApplier, PandasLFApplier
    from snorkel.labeling.model import LabelModel
    from snorkel.labeling import LFAnalysis
except ImportError:
    raise ImportError("Cài snorkel trước: pip install snorkel")

# ── Paths & Constants ─────────────────────────────────────────────────────
ROOT      = Path(__file__).parent.parent
DATA_DIR  = ROOT / 'data'
TRAIN_CSV = DATA_DIR / 'processed/tiki_clean.csv'
GOLD_CSV  = DATA_DIR / 'annotation' / 'gold_labels.csv'
OUT_DIR   = DATA_DIR

ASPECTS = ['PRICE', 'QUALITY', 'DELIVERY', 'PACKAGING', 'SERVICE', 'AUTHENTICITY']

# Snorkel label constants per aspect
# Label space: POS/NEG/NEU/NONE (4 classes)
ABSTAIN = -1
POS     =  0
NEG     =  1
NEU     =  2
NONE    =  3

# ── Reuse keyword/sentiment lists từ labeling_functions.py ────────────────
from absa.labeling_functions import (
    ASPECT_KW, SENT_POS, SENT_NEG, NEGATIONS, CONTRAST_MARKERS,
    _tokenize, _find_aspect_spans, _sentiment_in_window,
    _SERVICE_SHOP_KW, _SERVICE_EMOTIONS,
    _EXPECTATION_KW, _EXPECTATION_REF,
    _AUTH_NEG_PATTERNS, _AUTH_NEG_REF, _AUTH_NEG_SUFFIX, _DELIVERY_MISMATCH,
    _DAMAGE_WORDS, _PACKAGING_NOUNS, _BOOK_DAMAGE_KW, _PACKAGING_BREACH_KW, _PRODUCT_NOUNS,
    _DELIVERY_CONTEXT, _QUALITY_CONTEXT,
    _SERVICE_EXPLICIT_NEG,
)

# ── Helper: sentiment vote cho 1 aspect ───────────────────────────────────

def _aspect_sentiment(text: str, rating: int, aspect: str) -> int:
    """
    Trả về Snorkel label int cho 1 aspect:
      ABSTAIN nếu không detect được aspect
      POS/NEG/NEU/NONE dựa trên sentiment window
    NEU: aspect được nhắc nhưng không có từ cảm xúc rõ ràng (mô tả khách quan)
    """
    tokens = _tokenize(text)
    spans  = _find_aspect_spans(tokens, aspect)
    if not spans:
        return ABSTAIN  # LF abstain khi không thấy aspect

    sentiments = [_sentiment_in_window(tokens, s) for s in spans]
    # Majority vote
    if sentiments.count('NEG') > sentiments.count('POS'):
        return NEG
    elif sentiments.count('POS') > sentiments.count('NEG'):
        return POS
    else:
        # Aspect được nhắc nhưng sentiment không rõ → NEU (mô tả khách quan)
        return NEU


def _rating_vote(rating: int) -> int:
    """Rating heuristic → global sentiment bias."""
    if rating in [1, 2]:
        return NEG
    elif rating in [4, 5]:
        return POS
    else:
        return ABSTAIN  # rating 3 → không rõ → abstain


def _contrast_sentiment(text: str, aspect: str) -> int:
    """
    LF cho contrast pattern: "tốt nhưng giao chậm"
    Chỉ vote nếu detect được aspect SAU contrast marker.
    """
    tokens = _tokenize(text)
    if not any(m in text for m in CONTRAST_MARKERS):
        return ABSTAIN

    for marker in CONTRAST_MARKERS:
        if marker not in text:
            continue
        parts = text.split(marker, 1)
        if len(parts) != 2:
            continue
        right_tokens = parts[1].split()
        spans = _find_aspect_spans(right_tokens, aspect)
        if spans:
            sentiments = [_sentiment_in_window(right_tokens, s) for s in spans]
            if sentiments.count('NEG') > sentiments.count('POS'):
                return NEG
            elif sentiments.count('POS') > sentiments.count('NEG'):
                return POS
    return ABSTAIN


# Bao gồm 'mà' — contrast marker phổ biến trong tiếng Việt informal
_PRIORITY_CONTRAST_MARKERS = ['nhưng', 'tuy nhiên', 'mà', 'vậy mà', 'thế mà']


def _priority_contrast_sentiment(text: str, aspect: str) -> int:
    """
    Ưu tiên phần BÊN PHẢI contrast marker.
    Khác _contrast_sentiment: dùng thêm 'mà', và chỉ xét right side.
    """
    for marker in _PRIORITY_CONTRAST_MARKERS:
        if marker not in text:
            continue
        right = text.split(marker, 1)[1]
        right_tokens = right.split()
        spans = _find_aspect_spans(right_tokens, aspect)
        if not spans:
            continue
        sentiments = [_sentiment_in_window(right_tokens, s) for s in spans]
        if sentiments.count('NEG') > sentiments.count('POS'):
            return NEG
        elif sentiments.count('POS') > sentiments.count('NEG'):
            return POS
    return ABSTAIN


# ═══════════════════════════════════════════════════════════════════════════
# Snorkel Labeling Functions — Per Aspect
# Mỗi aspect cần bộ LF riêng vì label space là per-aspect
# ═══════════════════════════════════════════════════════════════════════════

def _make_lfs_for_aspect(aspect: str):
    """
    Tạo danh sách LF functions cho 1 aspect.
    Trả về list of functions nhận pandas row → int label.
    """
    # LF1: Keyword + sentiment window
    @labeling_function(name=f'lf_sentiment_{aspect}')
    def lf_sentiment(row):
        return _aspect_sentiment(
            str(row.get('review_content_clean', row.get('review_content', ''))),
            int(row.get('rating', 3)),
            aspect
        )

    # LF2: Rating heuristic — chỉ vote khi aspect có mặt VÀ lf_sentiment abstain
    @labeling_function(name=f'lf_rating_{aspect}')
    def lf_rating(row):
        text = str(row.get('review_content_clean', row.get('review_content', '')))
        tokens = _tokenize(text)
        if not _find_aspect_spans(tokens, aspect):
            return ABSTAIN
        # Chỉ dùng rating khi keyword+sentiment không cho kết quả rõ ràng
        if _aspect_sentiment(text, int(row.get('rating', 3)), aspect) != ABSTAIN:
            return ABSTAIN
        return _rating_vote(int(row.get('rating', 3)))

    # LF3: Contrast pattern (original — xét cả 2 phía)
    @labeling_function(name=f'lf_contrast_{aspect}')
    def lf_contrast(row):
        return _contrast_sentiment(
            str(row.get('review_content_clean', row.get('review_content', ''))),
            aspect
        )

    # LF6: Priority contrast — ưu tiên phần sau 'nhưng'/'mà'
    @labeling_function(name=f'lf_priority_contrast_{aspect}')
    def lf_priority_contrast(row):
        return _priority_contrast_sentiment(
            str(row.get('review_content_clean', row.get('review_content', ''))),
            aspect
        )

    # LF4: Strong negative signals (domain-specific, high precision)
    STRONG_NEG = {
        'PRICE':        ['không đáng tiền', 'đắt quá', 'mắc quá', 'chặt chém', 'tăng giá',
                         'giá cao', 'quá đắt', 'không đáng'],
        'QUALITY':      ['hỏng', 'lỗi', 'vỡ', 'hư', 'lag', 'tệ', 'dỏm', 'kém chất lượng',
                         'nổ cái bụp', 'nguội ngắt', 'không hoạt động', 'nhăn nheo',
                         'không tiện', 'chán', 'lan man', 'mờ nhạt', 'nhạt nhẽo',
                         'không hay', 'dở', 'tệ hại', 'kém cỏi', 'không chắc',
                         'mau hỏng', 'mau hư', 'dễ hỏng', 'không bền'],
        'DELIVERY':     ['trễ', 'muộn', 'không giao', 'mất hàng', 'thất lạc', 'tào lao',
                         'giao nhầm', 'giao sai', 'giao chậm', 'ship chậm',
                         'lâu giao', 'bị trễ', 'trễ quá', 'chờ lâu'],
        'PACKAGING':    ['vỡ hộp', 'không đóng gói', 'cũ mèm', 'nát tươm', 'sơ sài', 'ẩu',
                         'ọp ẹp', 'không bọc chống sốc', 'không có chống sốc',
                         'không có xốp', 'không bọc xốp', 'băng keo mỏng',
                         'hộp móp', 'hộp méo', 'bao bì tệ', 'đóng gói ẩu',
                         'không niêm phong', 'không có bảo vệ',
                         'gói hàng sơ sài', 'đóng gói không chắc', 'kiện hàng bị móp',
                         'thùng bị méo', 'thùng bị móp', 'bao bì bị hư'],
        # Bỏ 'móp'/'méo' đơn — quá generic ("bình bị móp" = QUALITY, không phải PACKAGING)
        # Dùng compound forms: 'hộp móp', 'thùng bị móp' để chỉ PACKAGING
        'SERVICE':      ['thái độ tệ', 'không hỗ trợ', 'không phản hồi', 'lừa đảo',
                         'tắc trách', 'chưa liên hệ', 'chưa liên hệ bảo hành',
                         'không đủ điều kiện bảo hành', 'không xử lý',
                         'chưa xử lý', 'không giải quyết được', 'phớt lờ',
                         'không quan tâm', 'thờ ơ', 'trả lời cộc lốc'],
        'AUTHENTICITY': ['hàng giả', 'hàng nhái', 'sai mô tả', 'không giống hình',
                         'khác xa mô tả', 'không như quảng cáo',
                         'không giống với hàng chính hãng', 'không như mô tả',
                         'giao nhầm mẫu', 'giao sai mẫu', 'giao nhầm size',
                         'không có ống hút', 'thiếu phụ kiện',
                         'check mã qr không ra', 'check không ra', 'quét không ra',
                         'không thấy tem', 'tem bị bóc', 'không có tem',
                         'khác xa tưởng tượng', 'không như tưởng tượng',
                         'không đúng mô tả', 'hình thật khác hình', 'khác hình nhiều'],
        # 'fake'→'hàng giả' sau clean_text() nên không cần list riêng
    }

    @labeling_function(name=f'lf_strong_neg_{aspect}')
    def lf_strong_neg(row):
        text = str(row.get('review_content_clean', row.get('review_content', '')))
        kws  = STRONG_NEG.get(aspect, [])
        if any(kw in text for kw in kws):
            return NEG
        return ABSTAIN

    # LF5: Strong positive signals
    STRONG_POS = {
        'PRICE':        ['rất rẻ', 'giá tốt', 'đáng tiền', 'giá hợp lý', 'tiết kiệm',
                         'giá ổn', 'giá rẻ', 'giá cả phải chăng', 'hời', 'giảm giá tốt'],
        'QUALITY':      ['rất tốt', 'chất lượng tốt', 'bền', 'xịn', 'hoàn hảo', 'xuất sắc',
                         'xịn nè', 'chắc tay', 'đầm tay',
                         'đẹp', 'mỏng', 'nhẹ', 'thơm', 'êm', 'mịn', 'chắc chắn',
                         'sắc nét', 'nội dung tốt', 'sách hay', 'nội dung hay',
                         'kiến thức bổ ích', 'bổ ích', 'thú vị', 'hữu ích',
                         'chất lượng ổn', 'ổn định', 'hoạt động tốt', 'chạy tốt',
                         'pin tốt', 'pin trâu', 'màn đẹp', 'ảnh đẹp', 'chụp đẹp'],
        'DELIVERY':     ['giao nhanh', 'giao đúng hẹn', 'siêu nhanh', 'hỏa tốc',
                         'nhanh như chớp', 'giao đúng giờ', 'nhận nhanh',
                         'ship nhanh', 'giao ngay', 'giao sớm hơn dự kiến',
                         'shipper thân thiện', 'shipper dễ thương', 'shipper tốt',
                         'nhân viên giao hàng thân thiện', 'nhân viên giao hàng dễ thương',
                         'anh ship thân thiện', 'anh giao hàng dễ thương'],
        'PACKAGING':    ['đóng gói cẩn thận', 'bọc kỹ', 'an toàn', 'chắc chắn', 'nguyên vẹn',
                         'bọc cẩn thận', 'chống sốc tốt',
                         'đóng gói tốt', 'bọc xốp kỹ', 'hộp đẹp', 'có bọc xốp'],
        'SERVICE':      ['nhiệt tình', 'hỗ trợ tốt', 'phản hồi nhanh', 'tư vấn tốt',
                         'cảm ơn shop', 'shop chuyên nghiệp', 'ân cần',
                         'tặng shop', 'shop ok', '5 sao shop', 'shop tốt',
                         'shop uy tín', 'bán hàng tốt', 'phục vụ tốt',
                         'shop nhiệt tình', 'tư vấn nhiệt tình'],
        # 'chính hãng' đơn: có thể là NEU/NONE — chỉ POS khi đi kèm xác nhận check/tem
        'AUTHENTICITY': ['niêm phong nguyên', 'chuẩn như hình', 'đúng hàng',
                         'hàng thật 100%', 'check mã ok', 'có tem chính hãng',
                         'chính hãng 100%', 'hàng chính hãng rõ ràng',
                         'đúng như mô tả', 'đúng hàng chính hãng',
                         'check tem ok', 'quét mã ok', 'mã xác thực hợp lệ'],
        # 'seal nguyên'→'niêm phong nguyên' sau clean_text()
    }

    @labeling_function(name=f'lf_strong_pos_{aspect}')
    def lf_strong_pos(row):
        text = str(row.get('review_content_clean', row.get('review_content', '')))
        kws  = STRONG_POS.get(aspect, [])
        if any(kw in text for kw in kws):
            return POS
        return ABSTAIN

    # LF7: Mismatch description — AUTHENTICITY only
    # Pattern 1: negation + reference  ("không giống hình", "khác xa mô tả")
    # Pattern 2: suffix patterns với explicit negation  ("ko có X như quảng cáo")
    # Pattern 3: delivery mismatch  ("giao nhầm size/màu/mẫu")
    # Exclusion: "không thấy quà tặng" → FP (quà tặng là khuyến mãi, không phải auth)
    _AUTH_FP_EXCLUDE = ['quà tặng', 'phần quà', 'tặng kèm', 'quà khuyến mãi', 'không thấy quà']

    @labeling_function(name=f'lf_mismatch_desc_{aspect}')
    def lf_mismatch_desc(row):
        if aspect != 'AUTHENTICITY':
            return ABSTAIN
        text = str(row.get('review_content_clean', row.get('review_content', '')))
        # Loại bỏ FP: "không thấy quà tặng" không phải auth issue
        if any(fp in text for fp in _AUTH_FP_EXCLUDE):
            return ABSTAIN
        for pat in _AUTH_NEG_PATTERNS:
            if pat in text:
                for ref in _AUTH_NEG_REF:
                    if ref in text:
                        return NEG
        if any(s in text for s in _AUTH_NEG_SUFFIX):
            if any(neg in text for neg in ['không có', 'ko có', 'không thấy', 'ko thấy', 'thiếu']):
                return NEG
        if any(m in text for m in _DELIVERY_MISMATCH):
            return NEG
        return ABSTAIN

    # LF8: Expectation violation — AUTHENTICITY only
    # "tưởng/ngỡ ... hình/mô tả/quảng cáo" → NEG
    @labeling_function(name=f'lf_expectation_{aspect}')
    def lf_expectation(row):
        if aspect != 'AUTHENTICITY':
            return ABSTAIN
        text = str(row.get('review_content_clean', row.get('review_content', '')))
        if any(kw in text for kw in _EXPECTATION_KW) and any(ref in text for ref in _EXPECTATION_REF):
            return NEG
        return ABSTAIN

    # LF9: Service shop anchor — SERVICE only
    # "shop/seller" + emotion → POS/NEG
    # Cũng bắt "tặng shop 5 sao", "cảm ơn shop" không cần keyword "shop" đứng riêng
    _SVC_POS = ['cảm ơn', 'nhiệt tình', 'thân thiện', 'hỗ trợ nhiệt', 'chuyên nghiệp', 'ân cần',
                'tặng shop', 'cảm ơn shop', 'shop ok', '5 sao shop', 'shop tốt',
                'shop uy tín', 'tư vấn nhiệt', 'phục vụ tốt', 'bán hàng uy tín']
    _SVC_NEG = ['tệ', 'bực', 'tắc trách', 'vô trách nhiệm', 'thờ ơ', 'không quan tâm',
                'phớt lờ', 'cộc lốc', 'không hỗ trợ', 'không phản hồi']

    # Patterns chỉ cần text (không cần shop anchor keyword)
    _SVC_DIRECT_POS = ['tặng shop 5 sao', 'tặng shop 5sao', 'cảm ơn shop', 'shop chuyên nghiệp',
                       'shop nhiệt tình', 'shop hỗ trợ tốt']
    _SVC_DIRECT_NEG = ['chưa liên hệ bảo hành', 'không đủ điều kiện bảo hành',
                       'không xử lý', 'chưa xử lý', 'không giải quyết']

    @labeling_function(name=f'lf_shop_anchor_{aspect}')
    def lf_shop_anchor(row):
        if aspect != 'SERVICE':
            return ABSTAIN
        text = str(row.get('review_content_clean', row.get('review_content', '')))
        # Direct patterns — không cần shop keyword
        if any(p in text for p in _SVC_DIRECT_POS):
            return POS
        if any(p in text for p in _SVC_DIRECT_NEG):
            return NEG
        # Shop anchor + emotion
        if not any(sw in text for sw in _SERVICE_SHOP_KW):
            return ABSTAIN
        if any(a in text for a in _SVC_POS):
            return POS
        if any(a in text for a in _SVC_NEG):
            return NEG
        return ABSTAIN

    # LF10: Damage context disambiguation
    # "móp/méo" + packaging breach → PACKAGING NEG
    # "móp/méo" + packaging noun / book part → PACKAGING NEG
    # "móp/méo" + product noun → QUALITY NEG
    # Negation pre-check: "ko/không bị X" → skip (sản phẩm không bị hỏng = tốt)
    @labeling_function(name=f'lf_damage_context_{aspect}')
    def lf_damage_context(row):
        text = str(row.get('review_content_clean', row.get('review_content', '')))
        tokens = _tokenize(text)
        if aspect == 'PACKAGING' and any(kw in text for kw in _PACKAGING_BREACH_KW):
            return NEG
        _NEG_DAMAGE = ['không', 'chưa', 'ko', 'k', 'chưa bị', 'không bị', 'ko bị']
        for dmg in _DAMAGE_WORDS:
            if dmg not in tokens:
                continue
            idx = tokens.index(dmg)
            pre = tokens[max(0, idx - 2): idx]
            if any(neg in pre for neg in _NEG_DAMAGE):
                continue
            win = ' '.join(tokens[max(0, idx - 4): idx + 5])
            if aspect == 'PACKAGING' and (
                any(pn in win for pn in _PACKAGING_NOUNS) or
                any(bk in win for bk in _BOOK_DAMAGE_KW)
            ):
                return NEG
            if aspect == 'QUALITY' and any(pn in win for pn in _PRODUCT_NOUNS):
                return NEG
        return ABSTAIN

    # LF11: "nhanh" context — DELIVERY vs QUALITY
    @labeling_function(name=f'lf_nhanh_{aspect}')
    def lf_nhanh(row):
        text = str(row.get('review_content_clean', row.get('review_content', '')))
        tokens = text.split()
        if 'nhanh' not in tokens:
            return ABSTAIN
        idx = tokens.index('nhanh')
        win = ' '.join(tokens[max(0, idx - 3): idx + 4])
        if aspect == 'DELIVERY' and any(w in win for w in _DELIVERY_CONTEXT):
            return POS
        if aspect == 'QUALITY' and any(w in win for w in _QUALITY_CONTEXT):
            return POS
        return ABSTAIN

    # LF12: Explicit service negation — SERVICE only
    # "chưa phản hồi", "không đủ điều kiện bảo hành" → NEG với độ chính xác cao
    # Guard: "nhân viên giao hàng" không phải SERVICE, là DELIVERY
    _SVC_DELIVERY_COLLISION = ['nhân viên giao hàng', 'người giao hàng', 'anh ship', 'chị ship']

    @labeling_function(name=f'lf_service_explicit_neg_{aspect}')
    def lf_service_explicit_neg_lf(row):
        if aspect != 'SERVICE':
            return ABSTAIN
        text = str(row.get('review_content_clean', row.get('review_content', '')))
        if any(p in text for p in _SERVICE_EXPLICIT_NEG):
            return NEG
        return ABSTAIN

    # LF12b: SERVICE NONE guard — "nhân viên giao hàng" không phải SERVICE
    @labeling_function(name=f'lf_service_delivery_guard_{aspect}')
    def lf_service_delivery_guard(row):
        if aspect != 'SERVICE':
            return ABSTAIN
        text = str(row.get('review_content_clean', row.get('review_content', '')))
        tokens = _tokenize(text)
        # Nếu CHỈ có keyword SERVICE thông qua "nhân viên giao hàng" (DELIVERY context) → NONE
        if not _find_aspect_spans(tokens, aspect):
            return ABSTAIN
        # Nếu có delivery-specific collision và không có service keyword khác → NONE
        has_delivery_collision = any(c in text for c in _SVC_DELIVERY_COLLISION)
        has_service_keyword = any(kw in text for kw in [
            'bảo hành', 'hỗ trợ', 'đổi trả', 'tư vấn', 'phản hồi', 'giải quyết',
            'shop', 'seller', 'chăm sóc khách hàng'
        ])
        if has_delivery_collision and not has_service_keyword:
            return NONE
        return ABSTAIN

    # LF13: NONE anchor — vote NONE khi không detect được aspect keyword nào
    # Cần thiết để LabelModel (cardinality=4) học được P(NONE) đúng cách
    @labeling_function(name=f'lf_none_{aspect}')
    def lf_none(row):
        text = str(row.get('review_content_clean', row.get('review_content', '')))
        tokens = _tokenize(text)
        if not _find_aspect_spans(tokens, aspect):
            return NONE
        return ABSTAIN

    # LF14: NEU anchor — vote NEU khi aspect được nhắc, có keyword nhưng không có
    # từ cảm xúc rõ ràng trong window. Ví dụ: "giá 200k", "giao hàng bình thường",
    # "có tem trên hộp", "nhận hàng ngày hôm qua"
    _NEU_SIGNALS = {
        'PRICE':        ['giá', 'đồng', 'vnđ', 'vnd', 'k ', 'nghìn', 'triệu'],
        'QUALITY':      ['bình thường', 'tạm được', 'dùng được', 'ổn ổn', 'ok ok'],
        'DELIVERY':     ['đã nhận', 'nhận hàng rồi', 'nhận được', 'giao bình thường', 'đã giao',
                         'nhận hàng ngày', 'vừa nhận', 'mới nhận'],
        'PACKAGING':    ['có hộp', 'trong hộp', 'bọc nilon', 'có bao bì'],
        'SERVICE':      ['đã liên hệ', 'liên hệ shop', 'shop phản hồi'],
        'AUTHENTICITY': ['có tem', 'có mã vạch', 'hàng việt nam', 'made in'],
    }

    @labeling_function(name=f'lf_neutral_{aspect}')
    def lf_neutral(row):
        text   = str(row.get('review_content_clean', row.get('review_content', '')))
        tokens = _tokenize(text)
        # Chỉ vote NEU khi aspect có mặt
        if not _find_aspect_spans(tokens, aspect):
            return ABSTAIN
        # Có sentiment rõ ràng → không phải NEU
        if _aspect_sentiment(text, int(row.get('rating', 3)), aspect) in (POS, NEG):
            return ABSTAIN
        # Có tín hiệu NEU đặc thù → vote NEU
        if any(sig in text for sig in _NEU_SIGNALS.get(aspect, [])):
            return NEU
        return ABSTAIN

    # LF15: DELIVERY NONE guard — "nhận hàng" đơn thuần không có sentiment = NONE
    # Tránh FP: "nhận hàng rồi, sản phẩm đẹp" → DELIVERY không được nhắc đến
    _DELIVERY_SENTIMENT_KW = [
        'nhanh', 'chậm', 'trễ', 'muộn', 'nhanh chóng', 'siêu nhanh', 'hỏa tốc',
        'đúng hẹn', 'đúng giờ', 'sớm', 'kịp', 'không kịp', 'thất lạc', 'mất hàng',
        'giao nhầm', 'giao sai', 'chờ lâu', 'lâu', 'tào lao', 'tốt', 'ổn', 'ok',
    ]
    _DELIVERY_ONLY_PATTERNS = ['nhận hàng']  # keywords dễ trigger DELIVERY nhưng chỉ confirm receipt

    @labeling_function(name=f'lf_delivery_none_guard_{aspect}')
    def lf_delivery_none_guard(row):
        if aspect != 'DELIVERY':
            return ABSTAIN
        text   = str(row.get('review_content_clean', row.get('review_content', '')))
        tokens = _tokenize(text)
        # Chỉ áp dụng khi aspect keyword duy nhất là "nhận hàng" (không có giao/ship/vận chuyển)
        spans = _find_aspect_spans(tokens, aspect)
        if not spans:
            return ABSTAIN
        # Kiểm tra xem có keyword delivery rõ ràng hơn không
        strong_delivery_kw = ['giao hàng', 'vận chuyển', 'shipper', 'hỏa tốc', 'ship hàng',
                               'giao nhầm', 'thất lạc', 'mất hàng', 'người giao']
        if any(kw in text for kw in strong_delivery_kw):
            return ABSTAIN  # Có keyword mạnh → để các LF khác xử lý
        # Chỉ có "nhận hàng" mà không có sentiment delivery → NONE
        if any(p in text for p in _DELIVERY_ONLY_PATTERNS):
            if not any(kw in text for kw in _DELIVERY_SENTIMENT_KW):
                return NONE
        return ABSTAIN

    # LF17: Global Sentiment backup — QUALITY only
    # Khi không bắt được QUALITY keyword nhưng rating cực đoan + strong sentiment words → vote
    # "Tai nghe quá tốt" (không có 'chất lượng' keyword) → rating=5 + SENT_POS → POS
    _GLOBAL_STRONG_POS = ['quá tốt', 'rất tốt', 'tuyệt vời', 'hoàn hảo', 'xuất sắc',
                           'không thể chê', 'hết nước chấm', 'sản phẩm tốt', 'sản phẩm đẹp',
                           'hàng tốt', 'hàng đẹp', 'dùng rất tốt', 'dùng tốt']
    _GLOBAL_STRONG_NEG = ['quá tệ', 'rất tệ', 'thất vọng hoàn toàn', 'thất vọng ghê',
                           'tệ hại', 'không dùng được', 'hỏng ngay', 'kém quá',
                           'hàng kém', 'sản phẩm tệ', 'quá kém', 'hoàn toàn thất vọng']

    @labeling_function(name=f'lf_global_sentiment_{aspect}')
    def lf_global_sentiment(row):
        if aspect != 'QUALITY':
            return ABSTAIN
        text   = str(row.get('review_content_clean', row.get('review_content', '')))
        tokens = _tokenize(text)
        rating = int(row.get('rating', 3))
        # Chỉ kích hoạt khi QUALITY keyword không rõ ràng
        if _find_aspect_spans(tokens, aspect):
            return ABSTAIN  # Đã có keyword → để LF khác xử lý
        # Rating cực đoan + global strong signal → vote QUALITY
        if rating == 5 and any(kw in text for kw in _GLOBAL_STRONG_POS):
            return POS
        if rating in [1, 2] and any(kw in text for kw in _GLOBAL_STRONG_NEG):
            return NEG
        # Rating cực đoan nhưng không có strong keyword → vote nhẹ (low confidence)
        if rating == 5 and any(kw in text for kw in ['tốt', 'đẹp', 'xịn', 'ok', 'ổn']):
            return POS
        if rating == 1 and any(kw in text for kw in ['tệ', 'kém', 'hỏng', 'hư', 'dỏm']):
            return NEG
        return ABSTAIN

    # LF16: AUTHENTICITY standalone "chính hãng" → POS khi không có negation
    # "Cây lau hơi yếu, hàng chính hãng" → AUTHENTICITY=POS
    # "Không phải chính hãng" → NEG (handled by lf_strong_neg)
    @labeling_function(name=f'lf_auth_standalone_{aspect}')
    def lf_auth_standalone(row):
        if aspect != 'AUTHENTICITY':
            return ABSTAIN
        text = str(row.get('review_content_clean', row.get('review_content', '')))
        if 'chính hãng' not in text:
            return ABSTAIN
        # Có negation liền kề với "chính hãng" → NEG (đã xử lý bởi lf_strong_neg, để tránh conflict)
        _neg_before = ['không', 'ko', 'chưa', 'chả', 'chẳng', 'không phải', 'ko phải']
        for neg in _neg_before:
            if f'{neg} chính hãng' in text or f'{neg} phải chính hãng' in text:
                return NEG
        if 'không giống' in text and 'chính hãng' in text:
            return NEG
        # Standalone mention → POS (annotator đánh POS khi người dùng xác nhận chính hãng)
        return POS

    lfs = [lf_sentiment, lf_rating, lf_contrast, lf_priority_contrast,
           lf_strong_neg, lf_strong_pos, lf_mismatch_desc,
           lf_expectation, lf_shop_anchor, lf_damage_context, lf_nhanh,
           lf_service_explicit_neg_lf, lf_service_delivery_guard,
           lf_none, lf_neutral, lf_delivery_none_guard,
           lf_auth_standalone, lf_global_sentiment]
    return lfs


# Apply Snorkel per aspect

def apply_snorkel(
    input_csv: Path = TRAIN_CSV,
    output_csv: Path = OUT_DIR / 'processed/tiki_labeled_snorkel.csv',
    n_epochs: int = 500,
    seed: int = 42,
) -> pd.DataFrame:
    """
    Apply Snorkel LabelModel per aspect.
    Returns DataFrame với columns: review_id, rating, review_content,
                                   review_content_clean, + 6 aspect labels
                                   + 12 cột Soft Labels (PROB_POS, PROB_NEG)
    """
    if isinstance(input_csv, pd.DataFrame):
        df = input_csv.copy()
        print(f'Using DataFrame: {len(df):,} reviews')
    else:
        print(f'Loading: {input_csv}')
        df = pd.read_csv(input_csv, encoding='utf-8-sig', low_memory=False)
        print(f'  {len(df):,} reviews')

    df_out = df.copy()

    for aspect in ASPECTS:
        print(f'\n── {aspect} ──────────────────────────────')

        # Build LFs for this aspect
        lfs = _make_lfs_for_aspect(aspect)

        # Apply LFs → L matrix (n_samples × n_lfs), values in {-1, 0, 1, 2}
        applier = PandasLFApplier(lfs=lfs)
        L = applier.apply(df)

        # LF Analysis
        analysis = LFAnalysis(L=L, lfs=lfs)
        print(analysis.lf_summary().to_string())

        # cardinality=4: POS=0, NEG=1, NEU=2, NONE=3
        # class_balance: prior P(label) — giảm thiên kiến NONE
        # Ước tính từ e-commerce reviews: ~40% NONE, ~35% POS, ~20% NEG, ~5% NEU
        # Đặt class_balance để LabelModel không quá ưu tiên NONE khi LF phân vân
        label_model = LabelModel(cardinality=4, verbose=False)
        label_model.fit(
            L_train=L,
            n_epochs=n_epochs,
            seed=seed,
            class_balance=[0.35, 0.20, 0.05, 0.40],  # [POS, NEG, NEU, NONE]
        )

        # Hard labels (argmax) — dùng làm reference column
        preds = label_model.predict(L=L, tie_break_policy='abstain')

        # Soft labels (xác suất) — shape (n_samples, 4): [P(POS), P(NEG), P(NEU), P(NONE)]
        # Đây là input cho PhoBERT soft cross-entropy loss
        probs = label_model.predict_proba(L=L)  # (n, 4)

        # Map hard labels → string
        INT_TO_LABEL = {POS: 'POS', NEG: 'NEG', NEU: 'NEU', NONE: 'NONE', ABSTAIN: 'NONE'}
        df_out[aspect] = [INT_TO_LABEL[p] for p in preds]

        # Soft label columns: 4 cột per aspect
        df_out[f'{aspect}_PROB_POS']  = probs[:, POS]   # P(aspect=POS)
        df_out[f'{aspect}_PROB_NEG']  = probs[:, NEG]   # P(aspect=NEG)
        df_out[f'{aspect}_PROB_NEU']  = probs[:, NEU]   # P(aspect=NEU)
        df_out[f'{aspect}_PROB_NONE'] = probs[:, NONE]  # P(aspect=NONE)

        # Stats
        counts = df_out[aspect].value_counts()
        total  = len(df_out)
        print(f'  Labels: ' + ' | '.join(
            f"{lbl}={counts.get(lbl, 0):,}({counts.get(lbl, 0)/total*100:.1f}%)"
            for lbl in ['POS', 'NEG', 'NEU', 'NONE']
        ))
        avg_conf = probs.max(axis=1).mean()
        print(f'  Avg confidence (max prob): {avg_conf:.3f}')

    # Save
    if not isinstance(input_csv, pd.DataFrame):
        output_csv = Path(output_csv)
        output_csv.parent.mkdir(parents=True, exist_ok=True)
        df_out.to_csv(output_csv, index=False, encoding='utf-8-sig')
        print(f'\nSaved: {output_csv}')
    return df_out


# ═══════════════════════════════════════════════════════════════════════════
# Evaluate Snorkel vs Gold
# ═══════════════════════════════════════════════════════════════════════════

def evaluate_snorkel_vs_gold(
    snorkel_csv: Path = OUT_DIR / 'processed/tiki_labeled_snorkel.csv',
    gold_csv:    Path = GOLD_CSV,
) -> pd.DataFrame:
    """
    So sánh Snorkel predictions vs gold labels.
    Cần chạy apply_snorkel() trên gold reviews trước.
    """
    from sklearn.metrics import precision_recall_fscore_support, classification_report
    from absa.labeling_functions import load_gold

    df_gold = load_gold(gold_csv)

    # Load to_annotate để có review_content
    to_annotate = DATA_DIR / 'annotation' / 'to_annotate.xlsx'
    df_annot    = pd.read_excel(to_annotate)
    df_eval     = df_gold.merge(df_annot[['review_id', 'review_content', 'rating']],
                                on='review_id', how='left')

    # Apply Snorkel trên gold reviews (temporary)
    gold_snorkel_csv = DATA_DIR / 'annotation' / 'gold_snorkel_preds.csv'
    df_snorkel_preds = apply_snorkel(
        input_csv=to_annotate if to_annotate.suffix == '.csv' else None,
        output_csv=gold_snorkel_csv,
    )

    from sklearn.metrics import roc_auc_score, label_binarize

    LABELS = ['POS', 'NEG', 'NEU', 'NONE']

    # Index preds by review_id
    snorkel_idx = df_snorkel_preds.set_index('review_id')

    rows = []
    for aspect in ASPECTS:
        y_true = df_eval[aspect].tolist()
        y_pred = snorkel_idx.loc[df_eval['review_id'].astype(str), aspect].tolist()

        p, r, f, _ = precision_recall_fscore_support(
            y_true, y_pred, labels=LABELS, average='macro', zero_division=0
        )

        # AUC — dùng soft probs nếu có, fallback one-hot nếu không có
        auc = float('nan')
        prob_cols = [f'{aspect}_PROB_POS', f'{aspect}_PROB_NEG',
                     f'{aspect}_PROB_NEU', f'{aspect}_PROB_NONE']
        if all(c in snorkel_idx.columns for c in prob_cols):
            y_prob = snorkel_idx.loc[
                df_eval['review_id'].astype(str), prob_cols
            ].values  # (n, 4) — [P(POS), P(NEG), P(NEU), P(NONE)]
            y_true_bin = label_binarize(y_true, classes=LABELS)
            try:
                auc = roc_auc_score(y_true_bin, y_prob, multi_class='ovr', average='macro')
            except ValueError:
                pass  # nếu chỉ có 1 class trong y_true

        rows.append({'aspect': aspect, 'precision': p, 'recall': r, 'f1': f, 'auc': auc})
        print(f'\n── {aspect} ──')
        print(classification_report(y_true, y_pred, labels=LABELS, zero_division=0))
        # Hiển thị sample xác suất để dễ so sánh
        if all(c in snorkel_idx.columns for c in prob_cols):
            sample = snorkel_idx.loc[df_eval['review_id'].astype(str), prob_cols].head(3)
            sample.columns = ['P(POS)', 'P(NEG)', 'P(NEU)', 'P(NONE)']
            print(f'  Sample probs (first 3):\n{sample.round(3).to_string()}')
        print(f'  AUC (macro-ovr): {auc:.4f}' if not np.isnan(auc) else '  AUC: n/a')

    df_metrics = pd.DataFrame(rows)
    print('\n── Snorkel Summary ──')
    print(df_metrics[['aspect', 'precision', 'recall', 'f1', 'auc']].to_string(index=False))
    print(f'Macro-F1 : {df_metrics["f1"].mean():.4f}')
    print(f'Macro-AUC: {df_metrics["auc"].mean():.4f}')
    return df_metrics


if __name__ == '__main__':
    import sys
    mode = sys.argv[1] if len(sys.argv) > 1 else 'label'

    if mode == 'label':
        apply_snorkel()
    elif mode == 'eval':
        evaluate_snorkel_vs_gold()
    else:
        print('Usage: python snorkel_labeling_functions.py [label|eval]')
