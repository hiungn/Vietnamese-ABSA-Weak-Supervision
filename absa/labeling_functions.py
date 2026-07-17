"""
Labeling Functions (LF) for ABSA — Weak Supervision
=====================================================
Input : data/processed/tiki_clean.csv  (training pool, NOT gold)
Output: data/processed/tiki_labeled_noisy.csv

6 aspects: PRICE, QUALITY, DELIVERY, PACKAGING, SERVICE, AUTHENTICITY
4 labels : POS, NEG, NEU, NONE

LF pipeline:
  LF1 — Aspect keyword detection (which aspects are mentioned?)
  LF2 — Sentiment window + negation (POS/NEG/NEU per aspect)
  LF3 — Rating heuristic bias (fallback khi LF2 không rõ)
  LF4 — Contrast pattern ("tốt nhưng giao chậm")
  Merge — majority vote / priority rule → final label
"""

import re
import pandas as pd
from pathlib import Path

# Paths
ROOT     = Path(__file__).parent.parent
DATA_DIR = ROOT / 'data'
TRAIN_CSV = DATA_DIR / 'processed/tiki_clean.csv'
GOLD_CSV  = DATA_DIR / 'annotation' / 'gold_labels.csv'
OUT_CSV   = DATA_DIR / 'processed/tiki_labeled_noisy.csv'

ASPECTS = ['PRICE', 'QUALITY', 'DELIVERY', 'PACKAGING', 'SERVICE', 'AUTHENTICITY']
LABELS  = ['POS', 'NEG', 'NEU', 'NONE']

# LF1: Aspect Keywords
# Căn chỉnh theo tiêu chí dán nhãn thủ công:
#   PRICE        : giá, phí ship (nếu phàn nàn tiền), mã giảm giá
#   QUALITY      : hiệu năng, độ bền, ngoại hình, mùi, size — KHÔNG gồm "đúng mô tả"
#   DELIVERY     : tốc độ giao, shipper, thời gian chờ — KHÔNG gồm đóng gói
#   PACKAGING    : hộp, bọc, niêm phong, ngoại quan kiện hàng — KHÔNG gồm sản phẩm bên trong
#   SERVICE      : tư vấn shop, phản hồi chat, bảo hành, đổi trả — KHÔNG dùng "shop"/"seller" đơn độc
#   AUTHENTICITY : tem mác, mã vạch, thật/giả, đúng/sai mô tả — KHÔNG gồm khen đẹp/tốt
ASPECT_KW = {
    'PRICE': [
        'giá', 'rẻ', 'đắt', 'mắc', 'đáng tiền', 'không đáng tiền',
        'sale', 'khuyến mãi', 'giảm giá', 'phí giao hàng',
        'miễn phí giao hàng', 'phí ship', 'tiền ship', 'tăng giá',
    ],
    'QUALITY': [
        # Từ đặc thù THUỘC TÍNH SẢN PHẨM — không phải sentiment chung
        'chất lượng', 'bền', 'lỗi', 'hỏng', 'dỏm', 'xịn', 'lag', 'hư',
        'pin', 'màn hình', 'vải', 'nguyên liệu', 'mùi', 'size',
        'mẫu mã', 'ngoại quan',
        # Trạng thái vật lý — chỉ dùng compound phrase để tránh FP
        'vết xước', 'xẹp', 'nhăn nheo', 'đầm tay',
        # Lỗi hoạt động
        'nổ', 'cháy', 'chập',
        # Domain: Điện tử / đồ dùng
        'hiệu năng', 'kết nối', 'bluetooth', 'wifi', 'âm thanh',
        'không giữ nhiệt', 'giữ nhiệt tốt', 'giữ nhiệt kém',
        'nấu chín', 'hút bụi',
        # Domain: Sách — print/paper quality
        'bìa sách', 'trang sách', 'kiến thức', 'in ấn', 'nội dung sách',
        'nội dung', 'nội dung hay', 'nội dung tốt', 'nội dung kém',
        'in mờ', 'chữ mờ', 'giấy mỏng', 'giấy vàng', 'trang bẩn', 'trang nhăn',
        # Compound quality phrases — đủ đặc thù để dùng làm anchor
        'chất lượng tốt', 'chất lượng kém', 'rất tốt', 'rất đẹp',
        'quá tốt', 'quá đẹp', 'khá tốt', 'khá đẹp',
        'rất hay', 'quá hay', 'khá hay', 'rất thú vị',
        # Vật liệu/cấu trúc
        'chất liệu', 'vật liệu', 'linh kiện', 'cấu trúc',
        # Hoạt động
        'hoạt động', 'sử dụng', 'chức năng',
        # Vật lý sản phẩm
        'bung nắp', 'rỉ nước', 'chập chờn', 'không tiện',
        # KHÔNG gồm 'tốt'/'đẹp' đơn — quá generic, xử lý qua SENT_POS trong Snorkel STRONG_POS
        # KHÔNG gồm: đúng mô tả, sai mô tả (→ AUTHENTICITY)
    ],
    'DELIVERY': [
        # Compound phrases trước — phrase match ưu tiên
        'giao hàng', 'vận chuyển', 'người giao hàng', 'thời gian giao',
        'shipper', 'hỏa tốc', 'nhận hàng', 'đến tay', 'ship hàng',
        'giao nhầm', 'giao sai địa chỉ', 'thất lạc', 'mất hàng',
        'nhân viên giao hàng', 'anh giao hàng', 'chị giao hàng',
        'giao nhanh', 'ship nhanh', 'giao chậm', 'ship chậm',
        'giao sớm', 'giao đúng hẹn', 'giao trễ',
        # Từ ngắn chỉ dùng khi đứng riêng hoặc đi cùng giao/nhận
        'trễ', 'muộn', 'đúng hẹn',
        # KHÔNG gồm: hộp, bọc, đóng gói (→ PACKAGING)
    ],
    'PACKAGING': [
        # Compound đặc thù cao — dùng làm anchor chính
        'đóng gói', 'bao bì', 'kiện hàng', 'chống sốc', 'bubble wrap',
        'niêm phong', 'màng co', 'bọc sách', 'bookcare',
        'gói hàng', 'bọc hàng', 'lớp bọc', 'gói sách',
        # Đơn — chỉ dùng khi đủ đặc thù (thùng vận chuyển, xốp chèn)
        'xốp', 'thùng carton',
        # Bỏ 'hộp' đơn — quá generic ("hộp cơm", "hộp đựng" = product, không phải bao bì)
        # Bỏ 'thùng' đơn — "thùng nồi", "thùng bình" = product packaging, dùng context-aware LF
        # Note: 'seal'→'niêm phong' sau clean_text()
    ],
    'SERVICE': [
        # Compound đặc thù cao (không có negation đầu — tránh collision)
        'chăm sóc khách hàng', 'liên hệ shop', 'liên hệ bảo hành',
        # Compound phân biệt với DELIVERY: "nhân viên bán hàng" khác "nhân viên giao hàng"
        'nhân viên bán hàng', 'nhân viên shop', 'nhân viên tư vấn',
        # Đơn đặc thù — bỏ 'nhân viên' đơn vì "nhân viên giao hàng" → DELIVERY
        'hỗ trợ', 'bảo hành', 'đổi trả', 'tư vấn',
        'phục vụ', 'phản hồi', 'giải quyết',
        'chat', 'inbox', 'rep',
        # Bỏ: 'không phản hồi', 'chưa phản hồi' — negation đầu gây invert sai
        # → xử lý trong lf_service_explicit_neg
        # Bỏ 'cảm ơn shop', 'tặng shop', 'người bán', 'trả lời' — quá generic
        # Bỏ 'nhân viên' đơn — "nhân viên giao hàng" bị bắt là SERVICE thay vì DELIVERY
    ],
    'AUTHENTICITY': [
        # Compound đặc thù cao — ít FP nhất
        'chính hãng', 'hàng giả', 'hàng nhái', 'hàng thật',
        'sai mô tả', 'không đúng mô tả', 'không như mô tả',
        'tem chống giả', 'check mã', 'mã vạch',
        'không giống hình', 'không giống ảnh', 'không giống với hàng',
        'chuẩn như hình', 'đúng như hình', 'y như hình', 'y hình',
        'khác xa mô tả', 'không như quảng cáo', 'khác xa tưởng tượng',
        'giao nhầm mẫu', 'giao sai mẫu', 'giao nhầm size', 'giao sai size',
        'không có như quảng cáo', 'thiếu phụ kiện',
        'không giống hàng chính hãng', 'không phải hàng chính hãng',
        # Đơn đặc thù
        'tem',
        # Bỏ: 'đúng mô tả', 'giống hình' standalone không rõ ràng — gold=NONE ở nhiều case
        # Note: 'auth'→'chính hãng', 'fake'→'hàng giả' sau clean_text()
    ],
}

# Mapping "physical damage" words — chỉ map vào PACKAGING khi đi cùng packaging nouns
# còn khi đi cùng product nouns thì → QUALITY
_DAMAGE_WORDS    = ['móp', 'méo', 'nứt', 'vỡ', 'rách', 'bể', 'cạy', 'bẹp',
                    'cong', 'nhàu', 'xước', 'trầy']
# Packaging nouns — bao bì, đồ đựng
_PACKAGING_NOUNS = ['thùng', 'bao bì', 'kiện hàng', 'đóng gói', 'thùng carton',
                    'bìa ngoài', 'vỏ hộp', 'hộp carton', 'hộp gỗ']
# 'hộp' đơn bỏ khỏi đây vì "hộp cơm", "hộp đựng" thường là product, không phải bao bì
# Book/product bao bì bị hư — khi damage word đi cùng
_BOOK_DAMAGE_KW  = ['bìa sách', 'gáy sách']
# Bỏ 'góc sách', 'trang sách', 'bìa' đơn — annotator thường đánh QUALITY không phải PACKAGING
# 'góc sách' bị móp thường do QUALITY kém, không phải do bao bì (annotator guideline)
# Packaging bị khui/mở trái phép — không cần damage word đi kèm
_PACKAGING_BREACH_KW = ['khui hộp', 'cạy hộp', 'bị khui', 'bóc rồi', 'đã mở',
                         'ọp ẹp', 'không bọc chống sốc', 'không có chống sốc',
                         'không bọc xốp', 'không có xốp', 'không niêm phong',
                         'băng keo mỏng', 'đóng gói ẩu', 'đóng gói sơ sài']
# Product nouns — sản phẩm bên trong
_PRODUCT_NOUNS   = ['nồi', 'màn hình', 'thân máy', 'sản phẩm', 'máy', 'điện thoại', 'nắp',
                    'bình', 'ấm', 'đèn', 'loa', 'tai nghe', 'bàn phím', 'chuột',
                    'ống hút', 'dây', 'nắp đậy']

# "nhanh" context: delivery vs quality
_DELIVERY_CONTEXT = ['giao', 'nhận', 'ship', 'vận chuyển', 'hỏa tốc']
_QUALITY_CONTEXT  = ['nấu', 'sôi', 'nóng', 'lạnh', 'chạy', 'hoạt động']

# SERVICE: shop/seller + strong emotion anchors
_SERVICE_SHOP_KW   = ['shop', 'seller', 'chủ shop', 'người bán']
_SERVICE_EMOTIONS  = ['cảm ơn', 'nhiệt tình', 'tệ', 'bực', 'tắc trách', 'vô trách nhiệm',
                      'thân thiện', 'hỗ trợ nhiệt', 'chuyên nghiệp', 'ân cần',
                      'thờ ơ', 'lơ đễnh', 'không quan tâm', 'im thin thít']

# AUTHENTICITY: expectation violation patterns (tưởng/ngỡ + [negative reality])
_EXPECTATION_KW    = ['tưởng', 'ngỡ', 'nghĩ là', 'tưởng là', 'ngỡ là', 'ai dè', 'ai ngờ', 'ai nhè', 'thế mà']
_EXPECTATION_REF   = ['hình', 'ảnh', 'mô tả', 'quảng cáo', 'clip', 'description', 'giới thiệu']
# Negative authenticity patterns: "không giống X" where X is reference
_AUTH_NEG_PATTERNS = ['không giống', 'chả giống', 'khác xa', 'không như', 'không có như',
                      'ko có như', 'ko như', 'ko giống', 'không đúng như',
                      'không thấy', 'ko thấy', 'không có']
# Note: 'không có' broad nhưng với AUTH_NEG_REF constraint sẽ chỉ match đúng case
# "ko có X như quảng cáo" — X là phụ kiện, ref là quảng cáo. Xử lý riêng qua _AUTH_NEG_SUFFIX
_AUTH_NEG_SUFFIX = ['như quảng cáo', 'như mô tả', 'như hình', 'như web', 'như giới thiệu']
_AUTH_NEG_REF      = ['hình', 'ảnh', 'mô tả', 'quảng cáo', 'clip', 'description', 'web',
                      'chính hãng', 'hàng thật', 'hàng xịn',
                      'ống hút', 'phụ kiện']
# Loại bỏ 'quà tặng', 'hàng tặng' khỏi AUTH_NEG_REF — "không thấy quà tặng" là SERVICE/PRICE issue,
# không phải authenticity. Việc thiếu quà tặng không ảnh hưởng tính xác thực của sản phẩm.
# Delivery mismatch → AUTHENTICITY (giao nhầm size/màu/mẫu)
_DELIVERY_MISMATCH = ['giao nhầm', 'giao sai', 'giao thiếu', 'đặt size', 'đặt màu',
                      'đặt mẫu', 'không đúng size', 'không đúng màu']

# LF2: Sentiment Words 
SENT_POS = [
    'tốt', 'đẹp', 'tuyệt', 'hài lòng', 'nhanh', 'ổn', 'thích',
    'xịn', 'chuẩn', 'hoàn hảo', 'xuất sắc', 'chất', 'đáng',
    'rẻ', 'tiết kiệm', 'ok',
    'rất tốt', 'quá tốt', 'rất hài lòng', 'bất ngờ tích cực',
    'hết nước chấm', 'hết ý kiến', 'không thể chê',
    'xịn nè', 'yên tâm', 'đáng mua', 'nguyên vẹn', 'chắc tay',
    'hoành tráng', 'an toàn', 'thân thiện', 'mát lòng',
    'nhanh như chớp', 'siêu nhanh', 'rất nhanh',
    'chắc chắn', 'kĩ lưỡng', 'cẩn thận', 'bọc kĩ', 'kĩ', 'đảm bảo',
    'hoạt động', 'lên nguồn', 'sử dụng được',
    # Book/content domain
    'hay', 'bổ ích', 'thú vị', 'hữu ích', 'sách hay', 'nội dung hay',
    'kiến thức bổ ích', 'đáng đọc', 'nên đọc', 'dễ đọc',
    # Hardware/tech quality
    'sắc nét', 'pin trâu', 'chụp đẹp', 'màn đẹp', 'êm', 'mịn',
    'nhẹ', 'mỏng', 'chạy mượt', 'mượt mà', 'ổn định',
    # Bỏ 'giống mô tả', 'đúng mô tả' — chúng là AUTH anchor, không phải QUALITY sentiment
    # → dùng trong ASPECT_KW['AUTHENTICITY'] thay
]
SENT_NEG = [
    'tệ', 'kém', 'lỗi', 'hỏng', 'chậm', 'thất vọng', 'tồi',
    'hư', 'lag', 'dỏm', 'xấu', 'đắt', 'mắc', 'không đáng',
    'sai mô tả', 'hàng giả', 'hàng nhái', 'móp', 'méo', 'vỡ',
    'trễ', 'muộn', 'lâu', 'khó chịu', 'bực', 'phàn nàn', 'chán',
    'hàng giả mô tả sai', 'ức chế', 'tơi tả', 'cũ mèm', 'lem nhem',
    'hết thuốc chữa', 'nguội ngắt', 'tào lao', 'nhăn nheo',
    'nát tươm', 'sơ sài', 'ẩu', 'ko hề', 'không hề',
    'nổ', 'cháy', 'chập điện', 'bị lỗi', 'không lên nguồn',
    'lừa đảo', 'tắc trách', 'vô trách nhiệm', 'không giải quyết',
    'cẩu thả', 'ẩu tả',
    'dở', 'không hay', 'nhạt nhẽo', 'mờ nhạt', 'lan man', 'tệ hại',
    'mau hỏng', 'mau hư', 'dễ hỏng', 'không bền',
    'ọp ẹp', 'không chắc', 'kém cỏi',
    # Book quality NEG
    'in mờ', 'giấy mỏng', 'kiến thức cũ', 'nội dung cũ',
    'khó hiểu', 'bung nắp', 'rỉ nước', 'chập chờn',
    'hơi bé', 'khá bé', 'quá bé', 'quá nhỏ', 'không tiện dùng',
]
NEGATIONS = ['không', 'chưa', 'chẳng', 'chả', 'chớ', 'đừng', 'hông', 'hem', 'đâu có', 'ko hề']
# 'ko' bỏ khỏi NEGATIONS — quá ngắn, "ko biết", "ko thấy" không phải negation sentiment
WINDOW    = 6  # số từ mỗi bên keyword

# LF4: Contrast Markers
CONTRAST_MARKERS = ['nhưng', 'tuy nhiên', 'mặc dù', 'dù', 'song', 'tuy vậy']


# Core helpers


def _tokenize(text: str) -> list[str]:
    """Whitespace tokenize + strip punctuation cuối token (text đã lowercase từ clean_text)."""
    if not isinstance(text, str):
        return []
    return [t.strip('.,!?;:()[]"\'') for t in text.lower().split() if t.strip('.,!?;:()[]"\'')]


def _find_aspect_spans(tokens: list[str], aspect: str) -> list[int]:
    """Trả về indices của tokens match keyword aspect (phrase match)."""
    kws = ASPECT_KW[aspect]
    hits = []
    text = ' '.join(tokens)
    for kw in kws:
        kw_tokens = kw.split()
        n = len(kw_tokens)
        for i in range(len(tokens) - n + 1):
            if tokens[i:i+n] == kw_tokens:
                hits.append(i)
    return hits


def _has_local_negation(tokens: list[str], sent_idx: int, window: int = 3) -> bool:
    """
    Kiểm tra xem từ cảm xúc tại sent_idx có bị negation trong phạm vi ±3 token không.
    Tránh trường hợp "kém Không như hình" — "không" ở đây không negating "kém".
    """
    start = max(0, sent_idx - window)
    end   = min(len(tokens), sent_idx + window + 1)
    local = tokens[start:end]
    return any(neg in local for neg in NEGATIONS)


def _sentiment_in_window(tokens: list[str], center: int) -> str:
    """
    Xác định sentiment trong window ±WINDOW quanh vị trí center.
    Negation chỉ được tính khi nó nằm trong phạm vi ±3 token so với từ cảm xúc.
    Tránh bug: "kém Không như hình ảnh" → không được đảo chiều "kém" thành POS.
    Returns: 'POS', 'NEG', 'NONE'
    """
    start = max(0, center - WINDOW)
    end   = min(len(tokens), center + WINDOW + 1)
    window_tokens = tokens[start:end]
    window_text   = ' '.join(window_tokens)

    _DOUBLE_NEG_PATTERNS = ['không bị', 'chưa bị', 'ko bị', 'k bị', 'không hề bị', 'chả bị']

    score_pos = 0
    score_neg = 0

    # Duyệt từng token trong window để kiểm tra sentiment + local negation
    for i, tok in enumerate(window_tokens):
        # Check SENT_POS (multi-word phrases cũng check)
        for w in SENT_POS:
            w_toks = w.split()
            if len(w_toks) == 1:
                if tok == w:
                    # "không bị X": nếu X là SENT_NEG thì đây là double-neg (handled below)
                    if _has_local_negation(window_tokens, i):
                        score_neg += 1  # "không tốt" → NEG
                    else:
                        score_pos += 1
                    break
            else:
                if ' '.join(window_tokens[i:i+len(w_toks)]) == w:
                    if _has_local_negation(window_tokens, i):
                        score_neg += 1
                    else:
                        score_pos += 1
                    break

        for w in SENT_NEG:
            w_toks = w.split()
            if len(w_toks) == 1:
                if tok == w:
                    # Double negative: "không bị hư" → sản phẩm OK
                    is_double = any(f'{dnp} {w}' in window_text for dnp in _DOUBLE_NEG_PATTERNS)
                    if is_double:
                        score_pos += 1
                    elif _has_local_negation(window_tokens, i):
                        score_pos += 1  # "không hỏng" → POS
                    else:
                        score_neg += 1
                    break
            else:
                phrase = ' '.join(window_tokens[i:i+len(w_toks)])
                if phrase == w:
                    if _has_local_negation(window_tokens, i):
                        score_pos += 1
                    else:
                        score_neg += 1
                    break

    if score_pos == 0 and score_neg == 0:
        return 'NONE'

    if score_pos >= score_neg:
        return 'POS'
    else:
        return 'NEG'


# ═══════════════════════════════════════════════════════════════════════════
# Labeling Functions
# ═══════════════════════════════════════════════════════════════════════════

def lf1_aspect_detection(tokens: list[str]) -> dict[str, bool]:
    """LF1: Detect which aspects are mentioned."""
    return {a: len(_find_aspect_spans(tokens, a)) > 0 for a in ASPECTS}


def lf2_sentiment_window(tokens: list[str], aspect_hits: dict[str, bool]) -> dict[str, str]:
    """LF2: Sentiment per aspect using context window."""
    labels = {}
    for aspect in ASPECTS:
        if not aspect_hits[aspect]:
            labels[aspect] = 'NONE'
            continue
        spans = _find_aspect_spans(tokens, aspect)
        sentiments = [_sentiment_in_window(tokens, s) for s in spans]
        # Majority vote trên các span
        if sentiments.count('NEG') > sentiments.count('POS'):
            labels[aspect] = 'NEG'
        elif sentiments.count('POS') > sentiments.count('NEG'):
            labels[aspect] = 'POS'
        else:
            labels[aspect] = 'NONE'
    return labels


def lf3_rating_heuristic(rating: int, lf2_labels: dict[str, str]) -> dict[str, str]:
    """
    LF3: Dùng rating để fill NEU → POS/NEG khi LF2 không rõ.
    1-2★ → bias NEG, 4-5★ → bias POS, 3★ → giữ NEU
    """
    labels = dict(lf2_labels)
    for aspect in ASPECTS:
        if labels[aspect] == 'NONE' and aspect in [a for a, v in lf2_labels.items() if v != 'NONE']:
            # Aspect được detect nhưng sentiment không rõ → dùng rating bias
            if rating in [1, 2]:
                labels[aspect] = 'NEG'
            elif rating in [4, 5]:
                labels[aspect] = 'POS'
            # rating 3 → giữ NONE
    return labels


def lf_damage_context(tokens: list[str], labels: dict[str, str]) -> dict[str, str]:
    """
    Context-aware disambiguation: 'móp/méo/vỡ...' → PACKAGING hoặc QUALITY
    tuỳ theo danh từ đi kèm trong window ±4.
    """
    updated = dict(labels)
    text = ' '.join(tokens)

    # Packaging bị khui/mở trái phép — không cần damage word đi kèm
    if any(kw in text for kw in _PACKAGING_BREACH_KW):
        if updated.get('PACKAGING') == 'NONE':
            updated['PACKAGING'] = 'NEG'

    for dmg in _DAMAGE_WORDS:
        if dmg not in tokens:
            continue
        idx = tokens.index(dmg)
        window = tokens[max(0, idx - 4): idx + 5]
        win_text = ' '.join(window)
        # Nếu có negation ngay trước damage word (window 2 token) → skip
        pre_window = tokens[max(0, idx - 2): idx]
        _NEG_DAMAGE = NEGATIONS + ['ko', 'chưa bị', 'không bị']
        if any(neg in pre_window for neg in _NEG_DAMAGE):
            continue
        if any(pn in win_text for pn in _PACKAGING_NOUNS):
            if updated.get('PACKAGING') == 'NONE':
                updated['PACKAGING'] = 'NEG'
        elif any(pn in win_text for pn in _BOOK_DAMAGE_KW):
            # "móp góc sách", "bìa sách bị cong" → PACKAGING NEG
            if updated.get('PACKAGING') == 'NONE':
                updated['PACKAGING'] = 'NEG'
        elif any(pn in win_text for pn in _PRODUCT_NOUNS):
            if updated.get('QUALITY') == 'NONE':
                updated['QUALITY'] = 'NEG'
    return updated


def lf_nhanh_context(tokens: list[str], labels: dict[str, str]) -> dict[str, str]:
    """
    'nhanh' context: giao/nhận → DELIVERY, nấu/sôi → QUALITY.
    Tránh nhầm "giao nhanh" vào QUALITY hoặc "nấu nhanh" vào DELIVERY.
    """
    if 'nhanh' not in tokens:
        return labels
    idx = tokens.index('nhanh')
    window = tokens[max(0, idx - 3): idx + 4]
    win_text = ' '.join(window)
    updated = dict(labels)
    if any(w in win_text for w in _DELIVERY_CONTEXT):
        if updated.get('DELIVERY') == 'NONE':
            updated['DELIVERY'] = 'POS'
    elif any(w in win_text for w in _QUALITY_CONTEXT):
        if updated.get('QUALITY') == 'NONE':
            updated['QUALITY'] = 'POS'
    return updated


def lf_service_shop_anchor(tokens: list[str], labels: dict[str, str]) -> dict[str, str]:
    """
    'shop'/'seller' + SERVICE-SPECIFIC emotion anchor → SERVICE POS/NEG.
    Require cả shop KW lẫn strong service emotion — tránh FP từ "cảm ơn shop" đơn thuần.
    """
    text = ' '.join(tokens)
    if not any(sw in text for sw in _SERVICE_SHOP_KW):
        return labels
    updated = dict(labels)
    # POS anchors chỉ dành cho service (không phải cảm ơn chung chung)
    pos_anchors = ['nhiệt tình', 'thân thiện', 'hỗ trợ nhiệt', 'chuyên nghiệp',
                   'ân cần', 'tư vấn tốt', 'phản hồi nhanh']
    neg_anchors = ['tệ', 'bực', 'tắc trách', 'vô trách nhiệm',
                   'thờ ơ', 'lơ đễnh', 'không quan tâm', 'im thin thít',
                   'không hỗ trợ', 'không giải quyết']
    # "cảm ơn shop" chỉ vote POS khi đi cùng strong service qualifier
    if 'cảm ơn shop' in text and any(a in text for a in pos_anchors):
        if updated.get('SERVICE') == 'NONE':
            updated['SERVICE'] = 'POS'
    elif any(a in text for a in pos_anchors):
        if updated.get('SERVICE') == 'NONE':
            updated['SERVICE'] = 'POS'
    elif any(a in text for a in neg_anchors):
        if updated.get('SERVICE') == 'NONE':
            updated['SERVICE'] = 'NEG'
    return updated


def lf_auth_neg_ref(tokens: list[str], labels: dict[str, str]) -> dict[str, str]:
    """
    "không giống hình/mô tả/quảng cáo", "khác xa mô tả" → AUTHENTICITY NEG.
    Giao nhầm size/màu/mẫu → AUTHENTICITY NEG.
    """
    text = ' '.join(tokens)
    updated = dict(labels)
    # Pattern 1: negation + reference
    for pat in _AUTH_NEG_PATTERNS:
        if pat in text:
            for ref in _AUTH_NEG_REF:
                if ref in text:
                    if updated.get('AUTHENTICITY') == 'NONE':
                        updated['AUTHENTICITY'] = 'NEG'
                    return updated
    # Pattern 2: "ko/không có X như quảng cáo/mô tả/hình"
    # Require thêm từ phủ định đi kèm để tránh FP từ "như quảng cáo" đơn thuần
    if any(s in text for s in _AUTH_NEG_SUFFIX):
        if any(neg in text for neg in ['không có', 'ko có', 'không thấy', 'ko thấy', 'thiếu']):
            if updated.get('AUTHENTICITY') == 'NONE':
                updated['AUTHENTICITY'] = 'NEG'
    # Pattern 3: giao nhầm/sai size/màu/mẫu
    if any(m in text for m in _DELIVERY_MISMATCH):
        if updated.get('AUTHENTICITY') == 'NONE':
            updated['AUTHENTICITY'] = 'NEG'
    return updated


def lf_expectation_violation(tokens: list[str], labels: dict[str, str]) -> dict[str, str]:
    """
    'tưởng/ngỡ/ai dè' + [hình/mô tả/quảng cáo] → AUTHENTICITY NEG.
    Bắt cấu trúc kỳ vọng bị phá vỡ.
    """
    text = ' '.join(tokens)
    if not any(kw in text for kw in _EXPECTATION_KW):
        return labels
    if not any(ref in text for ref in _EXPECTATION_REF):
        return labels
    updated = dict(labels)
    if updated.get('AUTHENTICITY') == 'NONE':
        updated['AUTHENTICITY'] = 'NEG'
    return updated


def lf4_contrast(tokens: list[str], labels: dict[str, str]) -> dict[str, str]:
    """
    LF4: Detect contrast patterns — "A tốt nhưng B chậm".
    Khi có contrast marker, split câu và re-evaluate sentiment per part.
    """
    text = ' '.join(tokens)
    if not any(marker in text for marker in CONTRAST_MARKERS):
        return labels  # Không có contrast → giữ nguyên

    updated = dict(labels)
    for marker in CONTRAST_MARKERS:
        if marker not in text:
            continue
        parts = text.split(marker, 1)
        if len(parts) != 2:
            continue
        left_tokens  = parts[0].split()
        right_tokens = parts[1].split()

        for aspect in ASPECTS:
            # Check aspect xuất hiện ở phần nào
            left_hit  = len(_find_aspect_spans(left_tokens, aspect)) > 0
            right_hit = len(_find_aspect_spans(right_tokens, aspect)) > 0

            if left_hit and not right_hit:
                spans = _find_aspect_spans(left_tokens, aspect)
                sentiments = [_sentiment_in_window(left_tokens, s) for s in spans]
                if sentiments:
                    updated[aspect] = max(set(sentiments), key=sentiments.count)
            elif right_hit:
                spans = _find_aspect_spans(right_tokens, aspect)
                sentiments = [_sentiment_in_window(right_tokens, s) for s in spans]
                if sentiments:
                    updated[aspect] = max(set(sentiments), key=sentiments.count)

    return updated


_SERVICE_EXPLICIT_NEG = [
    'không phản hồi', 'chưa phản hồi', 'chưa liên hệ', 'không liên hệ',
    'không hỗ trợ', 'không giải quyết', 'không đủ điều kiện bảo hành',
    'không bảo hành', 'từ chối bảo hành', 'chưa xử lý',
    'chưa liên hệ bảo hành', 'không xử lý', 'phớt lờ',
    'không quan tâm đến khách', 'thờ ơ với khách',
    'trả lời cộc lốc', 'thái độ không tốt',
]


def lf_service_explicit_neg(tokens: list[str], labels: dict[str, str]) -> dict[str, str]:
    """
    Bắt trực tiếp các cụm từ phủ định SERVICE rõ ràng.
    Override cả POS lẫn NONE — explicit neg pattern có độ chính xác cao.
    """
    text = ' '.join(tokens)
    updated = dict(labels)
    if any(p in text for p in _SERVICE_EXPLICIT_NEG):
        # Override ngay cả khi đã POS — pattern này rất rõ ràng
        if updated.get('SERVICE') in ('NONE', 'POS'):
            updated['SERVICE'] = 'NEG'
    return updated


def label_one(text: str, rating: int) -> dict[str, str]:
    """Apply full LF pipeline to one review. Returns dict {aspect: label}."""
    tokens = _tokenize(text)

    aspect_hits = lf1_aspect_detection(tokens)
    labels      = lf2_sentiment_window(tokens, aspect_hits)
    labels      = lf3_rating_heuristic(rating, labels)
    labels      = lf4_contrast(tokens, labels)
    labels      = lf_damage_context(tokens, labels)
    labels      = lf_nhanh_context(tokens, labels)
    labels      = lf_service_shop_anchor(tokens, labels)
    labels      = lf_service_explicit_neg(tokens, labels)
    labels      = lf_auth_neg_ref(tokens, labels)
    labels      = lf_expectation_violation(tokens, labels)

    return labels


# Main: Apply LF to training pool → save noisy labels

def apply_lf(input_csv: Path = TRAIN_CSV, output_csv: Path = OUT_CSV) -> pd.DataFrame:
    """
    Load tiki_clean.csv, apply LF pipeline, save tiki_labeled_noisy.csv.
    Returns labeled DataFrame.
    """
    print(f'Loading: {input_csv}')
    df = pd.read_csv(input_csv, encoding='utf-8-sig', low_memory=False)
    print(f'  {len(df):,} reviews')

    text_col = 'review_content_clean' if 'review_content_clean' in df.columns else 'review_content'
    print(f'  Using text column: {text_col}')

    # Apply LF
    print('Applying labeling functions...')
    results = []
    for i, row in df.iterrows():
        labels = label_one(str(row[text_col]), int(row['rating']))
        results.append(labels)
        if (i + 1) % 1000 == 0:
            print(f'  {i+1:,}/{len(df):,}')

    df_labels = pd.DataFrame(results)
    df_out    = pd.concat([df.reset_index(drop=True), df_labels], axis=1)

    # Save
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    df_out.to_csv(output_csv, index=False, encoding='utf-8-sig')
    print(f'\nSaved: {output_csv}')

    # Stats
    print('\nLabel distribution per aspect:')
    for aspect in ASPECTS:
        counts = df_out[aspect].value_counts()
        total  = len(df_out)
        parts  = [f"{lbl}={counts.get(lbl, 0):,}({counts.get(lbl, 0)/total*100:.1f}%)"
                  for lbl in LABELS]
        print(f'  {aspect:<15} {" | ".join(parts)}')

    return df_out


# ═══════════════════════════════════════════════════════════════════════════
# Gold evaluation helpers
# ═══════════════════════════════════════════════════════════════════════════

def load_gold(gold_csv: Path = GOLD_CSV) -> pd.DataFrame:
    """
    Load gold labels từ file đã annotate tay.
    Expected columns: review_id, PRICE, QUALITY, DELIVERY, PACKAGING, SERVICE, AUTHENTICITY
    """
    print(f'Loading gold labels: {gold_csv}')
    df = pd.read_csv(gold_csv, encoding='utf-8-sig')

    # Normalize: uppercase, strip, expand abbreviations, fill empty → NONE
    # Gold format: P=Positive, N=Negative, NEU=Neutral, blank=NONE
    ABBREV = {
        'P':   'POS',
        'N':   'NEG',
        'NEU': 'NEU',
        'NAN': 'NONE',
        '':    'NONE',
        'NONE': 'NONE',
    }
    for aspect in ASPECTS:
        if aspect in df.columns:
            df[aspect] = df[aspect].astype(str).str.strip().str.upper()
            df[aspect] = df[aspect].replace(ABBREV)
            # Validate
            invalid = ~df[aspect].isin(LABELS)
            if invalid.any():
                print(f'  [WARN] {aspect}: {invalid.sum()} invalid values → set NONE')
                df.loc[invalid, aspect] = 'NONE'

    print(f'  {len(df):,} gold reviews loaded')
    return df


def evaluate_lf_vs_gold(gold_csv: Path = GOLD_CSV) -> pd.DataFrame:
    """
    So sánh LF predictions vs gold labels.
    Chạy LF trên gold reviews để có baseline precision.
    Returns DataFrame với per-aspect P/R/F1.
    """
    from sklearn.metrics import precision_recall_fscore_support, classification_report

    df_gold = load_gold(gold_csv)

    # Load tiki_clean để lấy review_content_clean của gold reviews
    df_train = pd.read_csv(TRAIN_CSV, encoding='utf-8-sig', low_memory=False)

    # Merge gold với clean text (gold reviews đã bị exclude khỏi tiki_clean)
    # → cần load from to_annotate (có review_content gốc)
    to_annotate_path = DATA_DIR / 'annotation' / 'to_annotate.xlsx'
    if to_annotate_path.exists():
        df_annot = pd.read_excel(to_annotate_path)
        df_eval  = df_gold.merge(
            df_annot[['review_id', 'review_content']],
            on='review_id', how='left'
        )
    else:
        df_eval = df_gold.copy()
        df_eval['review_content'] = df_eval.get('review_content', '')

    text_col = 'review_content'

    # Apply LF trên gold reviews
    lf_preds = []
    for _, row in df_eval.iterrows():
        pred = label_one(str(row.get(text_col, '')), int(row.get('rating', 3)))
        lf_preds.append(pred)
    df_pred = pd.DataFrame(lf_preds)

    # Compute metrics per aspect
    rows = []
    for aspect in ASPECTS:
        y_true = df_eval[aspect].tolist()
        y_pred = df_pred[aspect].tolist()
        p, r, f, _ = precision_recall_fscore_support(
            y_true, y_pred, labels=LABELS, average='macro', zero_division=0
        )
        rows.append({'aspect': aspect, 'precision': p, 'recall': r, 'f1': f})
        print(f'\n── {aspect} ──')
        print(classification_report(y_true, y_pred, labels=LABELS, zero_division=0))

    df_metrics = pd.DataFrame(rows)
    print('\n── Macro-F1 Summary ──')
    print(df_metrics[['aspect', 'precision', 'recall', 'f1']].to_string(index=False))
    print(f'\nOverall Macro-F1: {df_metrics["f1"].mean():.4f}')

    return df_metrics


if __name__ == '__main__':
    import sys
    mode = sys.argv[1] if len(sys.argv) > 1 else 'label'

    if mode == 'label':
        apply_lf()
    elif mode == 'eval':
        evaluate_lf_vs_gold()
    else:
        print(f'Usage: python labeling_functions.py [label|eval]')
