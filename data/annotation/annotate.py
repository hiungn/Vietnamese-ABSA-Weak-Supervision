#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Vietnamese ABSA Annotation Script
Processes labeled_data.csv rows 101-6769, fixes Abstain values,
and writes annotated output to labeled_data_annotated.csv
"""

import csv
import re

INPUT_FILE = r"e:\FPTU\FPTU_SE8\DSP391m\data\annotation\labeled_data.csv"
OUTPUT_FILE = r"e:\FPTU\FPTU_SE8\DSP391m\data\annotation\labeled_data_annotated.csv"

# ─────────────────────────────────────────────────────────────────────────────
# Keyword helpers
# ─────────────────────────────────────────────────────────────────────────────

def contains(text, keywords):
    t = text.lower()
    return any(kw in t for kw in keywords)

def contains_re(text, patterns):
    t = text.lower()
    return any(re.search(p, t) for p in patterns)

# ─────────────────────────────────────────────────────────────────────────────
# Aspect classifiers  (return 'Positive' | 'Negative' | 'Neutral' | '')
# ─────────────────────────────────────────────────────────────────────────────

PRICE_POS = [
    'giá rẻ', 'giá tốt', 'giá hợp lý', 'giá phải chăng', 'giá ổn',
    'giá hấp dẫn', 'giá thấp', 'tiết kiệm', 'rẻ hơn', 'hạt dẻ',
    'xứng đáng giá', 'đáng tiền', 'đúng giá', 'tương xứng giá',
    'khuyến mãi', 'voucher', 'sale', 'giảm giá', 'ưu đãi', 'tiền nào của nấy',
    'rẻ nhất', 'giá hàng đầu', 'giá cạnh tranh', 'giá ok', 'giá bình thường',
    'hợp giá', 'vừa tiền', 'giá vừa', 'giá phù hợp', 'giá thị trường',
    'không đắt', 'giá mềm', 'giá tuyệt', 'phí rẻ',
]
PRICE_NEG = [
    'giá đắt', 'đắt quá', 'đắt tiền', 'phí tiền', 'mắc quá', 'mắc tiền',
    'không xứng', 'không đáng tiền', 'quá đắt', 'giá cao', 'tiếc tiền',
    'mất tiền', 'tốn tiền', 'ham rẻ', 'đắt hơn', 'không rẻ',
    'không hợp lý', 'không phù hợp giá',
]
PRICE_NEUTRAL = [
    'tiền nào vải đó', 'giá vậy thôi', 'giá tầm đó', 'giá tạm',
]

QUALITY_POS = [
    'chất lượng tốt', 'chất lượng ổn', 'chất lượng ok', 'chất lượng cao',
    'chất lượng đẹp', 'chất lượng tuyệt', 'chất lượng chuẩn', 'chất lượng thật',
    'chất lượng ngon', 'chất lượng hài lòng',
    'sản phẩm tốt', 'sp tốt', 'sp ổn', 'sp ok', 'sp ngon',
    'dùng tốt', 'dùng ổn', 'dùng ok', 'dùng được', 'hoạt động tốt',
    'hoạt động ổn', 'hoạt động ok', 'hoạt động bình thường',
    'bền', 'chắc chắn', 'chắc tay', 'cứng cáp', 'chắc chắn',
    'đẹp', 'đẹp lắm', 'đẹp quá', 'đẹp như', 'rất đẹp', 'khá đẹp',
    'xinh', 'xinh xắn', 'xinh đẹp',
    'vải tốt', 'vải ổn', 'vải ok', 'vải đẹp', 'vải mềm', 'vải mịn',
    'vải thoáng', 'chất vải tốt', 'chất liệu tốt', 'chất liệu ổn',
    'chất liệu ok', 'chất liệu đẹp', 'nguyên liệu tốt',
    'nội dung hay', 'nội dung tốt', 'sách hay', 'cuốn hay', 'đọc hay',
    'rất thích', 'hài lòng', 'ưng', 'ưng lắm', 'ưng ý', 'ưng quá',
    'thơm', 'thơm lắm', 'mùi thơm', 'thơm ngon', 'thơm mát',
    'tốt lắm', 'rất tốt', 'tuyệt vời', 'tuyệt', 'xuất sắc', 'hoàn hảo',
    'ngon lành', 'cực tốt', 'hết sức tốt', 'quá tốt',
    'pin tốt', 'pin lâu', 'pin ổn', 'pin đủ', 'âm thanh tốt', 'âm thanh hay',
    'âm thanh đẹp', 'hình ảnh đẹp', 'màn hình đẹp', 'màn hình sắc nét',
    'sạc nhanh', 'kết nối tốt', 'bắt sóng tốt', 'bắt sóng ổn',
    'hiệu năng tốt', 'hiệu suất tốt', 'xử lý nhanh', 'tốc độ tốt',
    'màu đẹp', 'màu sắc đẹp', 'kiểu dáng đẹp', 'thiết kế đẹp',
    'mẫu đẹp', 'mẫu mã đẹp', 'form đẹp', 'form ổn',
]
QUALITY_NEG = [
    'chất lượng kém', 'chất lượng tệ', 'chất lượng xấu', 'chất lượng yếu',
    'chất lượng không tốt', 'chất lượng ko tốt', 'chất lượng không ổn',
    'chất lượng ko ổn', 'chất lượng thấp', 'chất lượng không như',
    'chất lượng ko như', 'chất lượng khác', 'chất lượng quảng cáo',
    'sản phẩm kém', 'sp kém', 'sản phẩm tệ', 'sp tệ', 'sản phẩm xấu',
    'sản phẩm lỗi', 'sp lỗi', 'sản phẩm hỏng', 'sp hỏng', 'sản phẩm cũ',
    'hàng lỗi', 'hàng hỏng', 'hàng cũ', 'hàng kém', 'hàng tệ',
    'lỗi', 'hỏng', 'hư', 'hư hỏng', 'vỡ', 'nứt', 'bong', 'tróc',
    'trầy', 'xước', 'móp', 'méo', 'biến dạng', 'gỉ', 'han gỉ', 'rỉ sét',
    'bẩn', 'bẩn thỉu', 'nhăn nhúm', 'nhăn nheo', 'nhăn',
    'dùng rất tệ', 'dùng rất kém', 'dùng không được', 'không dùng được',
    'ko dùng được', 'không hoạt động', 'ko hoạt động', 'không hoạt động',
    'không kết nối', 'ko kết nối', 'mất kết nối', 'ngắt kết nối',
    'chập chờn', 'chập chớn', 'không ổn định', 'ko ổn định',
    'tốc độ chậm', 'bắt sóng yếu', 'bắt sóng kém', 'sóng yếu',
    'pin yếu', 'pin kém', 'pin không', 'hết pin nhanh',
    'âm thanh tệ', 'âm thanh kém', 'hình ảnh xấu',
    'vải mỏng', 'vải xấu', 'vải thô', 'vải cứng', 'vải kém', 'vải không',
    'chất vải kém', 'chất liệu kém', 'chất liệu tệ', 'chất liệu xấu',
    'chất liệu không', 'chất liệu ko',
    'nội dung tệ', 'nội dung kém', 'nội dung xấu', 'nội dung lan man',
    'nội dung không', 'sách tệ', 'sách kém', 'sách xấu', 'sách không hay',
    'sách lan man', 'viết kém', 'viết tệ', 'viết không',
    'không đẹp', 'ko đẹp', 'xấu', 'xấu lắm', 'xấu quá', 'rất xấu',
    'nhỏ quá', 'quá nhỏ', 'bé quá', 'quá bé', 'size nhỏ', 'size bé',
    'size không đúng', 'size ko đúng', 'không vừa', 'ko vừa', 'chật', 'rộng quá',
    'quá chật', 'quá rộng', 'quá lớn', 'quá to',
    'không như mong đợi', 'ko như mong đợi', 'thất vọng',
    'không hài lòng', 'ko hài lòng', 'không ưng', 'ko ưng',
    'phí tiền', 'lãng phí',
    'kém chất lượng', 'không chất lượng', 'ko chất lượng',
    'rất kém', 'rất tệ', 'cực kỳ kém', 'cực kỳ tệ', 'quá tệ', 'quá kém',
]
QUALITY_NEUTRAL = [
    'bình thường', 'tạm được', 'tạm ổn', 'ổn thôi', 'cũng ổn',
    'chưa biết', 'chưa dùng', 'chưa sử dụng', 'chưa thể đánh giá',
    'không quá tốt không quá xấu', 'không tệ không tốt',
    'cũng được', 'cũng ok', 'không ấn tượng', 'tương đối',
]

DELIVERY_POS = [
    'giao hàng nhanh', 'giao nhanh', 'ship nhanh', 'vận chuyển nhanh',
    'giao đúng hẹn', 'giao đúng ngày', 'giao đúng giờ', 'giao sớm hơn',
    'giao trước', 'nhận hàng nhanh', 'nhận hàng sớm', 'giao hàng ok',
    'giao hàng tốt', 'giao hàng ổn', 'ship ok', 'ship tốt', 'ship ổn',
    'shipper nhanh', 'shipper tốt', 'shipper nhiệt tình',
    'giao hàng rất nhanh', 'giao rất nhanh', 'ship rất nhanh',
    'giao ngay', 'giao trong ngày', 'giao hôm nay',
    'đặt tối giao sáng', 'đặt sáng giao chiều',
    'tikinow', 'tiki now',
]
DELIVERY_NEG = [
    'giao hàng chậm', 'giao chậm', 'ship chậm', 'vận chuyển chậm',
    'giao hàng trễ', 'giao trễ', 'ship trễ', 'trễ hẹn', 'trễ ngày',
    'giao hàng không đúng hẹn', 'giao không đúng ngày',
    'giao hàng quá lâu', 'giao hàng lâu', 'ship lâu',
    'đợi lâu', 'chờ lâu', 'chờ đợi lâu', 'lâu quá', 'chậm quá',
    'giao nhầm', 'nhầm hàng', 'giao sai', 'giao thiếu', 'giao không đủ',
    'giao hàng tệ', 'giao hàng kém', 'giao hàng không ổn',
    'shipper không nhiệt tình', 'shipper tệ', 'shipper kém', 'shipper xấu',
    'không giao', 'chưa giao', 'chưa nhận', 'vẫn chưa giao',
    'mãi không giao', 'giao mãi không đến', 'hủy đơn',
    'không nhận được hàng', 'ko nhận được hàng',
    'báo giao nhưng không giao', 'báo giao nhưng chưa giao',
]
DELIVERY_NEUTRAL = [
    'giao hàng bình thường', 'ship bình thường', 'giao tạm ổn',
]

PACKAGING_POS = [
    'đóng gói cẩn thận', 'đóng gói kỹ', 'đóng gói tốt', 'đóng gói ổn',
    'đóng gói ok', 'đóng gói đẹp', 'đóng gói chắc chắn', 'đóng gói an toàn',
    'bao bì cẩn thận', 'bao bì đẹp', 'bao bì ổn', 'bao bì tốt', 'bao bì ok',
    'bao bì chắc chắn', 'bao gói cẩn thận', 'bao gói kỹ', 'bao gói tốt',
    'hộp đẹp', 'hộp ổn', 'hộp tốt', 'hộp ok', 'hộp cẩn thận',
    'hộp đựng đẹp', 'hộp đựng ổn', 'hộp đựng tốt',
    'túi đẹp', 'túi ổn', 'túi tốt', 'túi ok',
    'bọc cẩn thận', 'bọc kỹ', 'bọc tốt', 'bọc ổn', 'bọc đẹp',
    'đóng hàng cẩn thận', 'đóng hàng kỹ', 'đóng hàng tốt',
    'packaging tốt', 'packaging ổn', 'packaging ok', 'packaging đẹp',
    'packaging cẩn thận', 'packaging an toàn',
    'nguyên vẹn khi nhận', 'nhận hàng nguyên vẹn', 'hàng nguyên vẹn',
    'còn nguyên khi nhận',
]
PACKAGING_NEG = [
    'đóng gói không cẩn thận', 'đóng gói không kỹ', 'đóng gói kém',
    'đóng gói tệ', 'đóng gói xấu', 'đóng gói không tốt', 'đóng gói không ổn',
    'bao bì kém', 'bao bì tệ', 'bao bì xấu', 'bao bì không tốt',
    'bao bì không cẩn thận', 'bao gói kém', 'bao gói tệ',
    'bao gói không cẩn thận', 'bao gói không kỹ',
    'hộp bị móp', 'hộp bị vỡ', 'hộp bị hỏng', 'hộp bị bẹp',
    'thùng bị móp', 'thùng bị vỡ', 'thùng bị hỏng', 'thùng bị bẹp',
    'thùng bị lủng', 'thùng bị rách', 'thùng hở',
    'packaging kém', 'packaging tệ', 'packaging không tốt', 'packaging không ổn',
    'đóng hàng kém', 'đóng hàng tệ', 'đóng hàng không tốt',
    'không đóng gói', 'ko đóng gói', 'chỉ bọc nilon', 'chỉ cái bọc',
    'gói hàng k cẩn thận', 'gói hàng không cẩn thận',
]
PACKAGING_NEUTRAL = [
    'đóng gói bình thường', 'đóng gói tạm', 'bao bì bình thường',
    'đóng gói tạm ổn',
]

SERVICE_POS = [
    'shop tốt', 'shop ổn', 'shop ok', 'shop tuyệt', 'shop nhiệt tình',
    'shop chuyên nghiệp', 'shop thân thiện', 'shop hỗ trợ tốt',
    'shop phản hồi nhanh', 'shop giải quyết tốt', 'shop xử lý tốt',
    'dịch vụ tốt', 'dịch vụ ổn', 'dịch vụ ok', 'dịch vụ tuyệt',
    'dịch vụ nhiệt tình', 'dịch vụ chuyên nghiệp', 'dịch vụ thân thiện',
    'dịch vụ hài lòng', 'dịch vụ hoàn hảo', 'dịch vụ tốt lắm',
    'tư vấn tốt', 'tư vấn nhiệt tình', 'tư vấn chuyên nghiệp',
    'hỗ trợ tốt', 'hỗ trợ nhiệt tình', 'hỗ trợ nhanh', 'hỗ trợ ổn',
    'bảo hành tốt', 'bảo hành ổn', 'bảo hành ok', 'bảo hành nhanh',
    'đổi trả tốt', 'đổi trả ổn', 'đổi trả ok', 'đổi trả nhanh',
    'tiki tốt', 'tiki ổn', 'tiki ok', 'tiki nhiệt tình', 'tiki hài lòng',
    'nhân viên tốt', 'nhân viên ổn', 'nhân viên nhiệt tình',
    'nhân viên chuyên nghiệp', 'nhân viên thân thiện',
    'cskh tốt', 'cskh nhiệt tình', 'cskh nhanh',
    'ship thân thiện', 'shipper thân thiện', 'shipper nhiệt tình',
    'rất hài lòng về shop', 'rất hài lòng về dịch vụ',
]
SERVICE_NEG = [
    'shop tệ', 'shop kém', 'shop xấu', 'shop không tốt', 'shop không ổn',
    'shop chậm', 'shop không phản hồi', 'shop không hỗ trợ',
    'shop không giải quyết', 'shop không xử lý',
    'dịch vụ tệ', 'dịch vụ kém', 'dịch vụ xấu', 'dịch vụ không tốt',
    'dịch vụ chậm', 'dịch vụ không nhiệt tình', 'dịch vụ không ổn',
    'hỗ trợ tệ', 'hỗ trợ kém', 'hỗ trợ chậm', 'hỗ trợ không tốt',
    'hỗ trợ không ổn', 'không hỗ trợ', 'ko hỗ trợ',
    'bảo hành tệ', 'bảo hành kém', 'bảo hành chậm', 'bảo hành không',
    'không bảo hành', 'ko bảo hành', 'không thể bảo hành',
    'đổi trả tệ', 'đổi trả kém', 'đổi trả chậm', 'đổi trả không',
    'không đổi trả', 'ko đổi trả', 'không cho đổi', 'ko cho đổi',
    'tư vấn không đúng', 'tư vấn sai', 'tư vấn kém', 'tư vấn tệ',
    'tư vấn không tốt', 'tư vấn không nhiệt tình',
    'nhân viên tệ', 'nhân viên kém', 'nhân viên không nhiệt tình',
    'nhân viên không tốt', 'nhân viên thái độ', 'nhân viên xấu',
    'nhân viên chậm', 'nhân viên không phản hồi',
    'tiki tệ', 'tiki kém', 'tiki xấu', 'tiki không tốt', 'tiki không ổn',
    'tiki không hỗ trợ', 'tiki chậm', 'tiki không phản hồi',
    'tiki vô trách nhiệm', 'tiki làm việc vô trách nhiệm',
    'cskh tệ', 'cskh kém', 'cskh chậm', 'cskh không tốt',
    'không có quà', 'ko có quà', 'không nhận được quà', 'thiếu quà',
    'không có quà tặng', 'ko có quà tặng', 'không thấy quà',
    'quà không có', 'quà không nhận', 'quà tặng không có',
    'quà tặng không nhận', 'không tặng', 'hàng tặng không có',
    'hàng tặng thiếu', 'hàng khuyến mãi không có', 'hàng km không có',
    'giao nhầm hàng', 'giao sai hàng', 'nhận sai hàng', 'nhận nhầm hàng',
    'không đúng đơn', 'ko đúng đơn', 'đặt hàng nhưng giao sai',
    'không giải quyết', 'ko giải quyết', 'không xử lý', 'ko xử lý',
    'chờ hoài', 'đợi hoài', 'chờ mãi', 'đợi mãi', 'không phản hồi',
    'ko phản hồi', 'không liên lạc', 'ko liên lạc',
    'shipper tệ', 'shipper kém', 'shipper không', 'shipper xấu',
    'shipper không thân thiện', 'shipper không nhiệt tình',
]
SERVICE_NEUTRAL = [
    'đang chờ', 'đang đợi', 'đang xử lý', 'chưa giải quyết',
    'sẽ đánh giá thêm', 'cần đánh giá thêm', 'chưa phản hồi',
    'hi vọng tiki', 'mong tiki', 'yêu cầu tiki', 'đề nghị tiki',
    'chờ giải quyết', 'đợi giải quyết',
]

AUTHENTICITY_POS = [
    'hàng chính hãng', 'chính hãng', 'hàng thật', 'hàng xịn', 'hàng chuẩn',
    'nguyên seal', 'còn seal', 'seal còn', 'tem còn', 'còn tem',
    'nguyên tem', 'tem nguyên', 'đúng hàng', 'đúng sản phẩm', 'đúng sp',
    'đúng như mô tả', 'đúng với mô tả', 'đúng như hình', 'đúng với hình',
    'giống như mô tả', 'giống mô tả', 'giống hình', 'như hình', 'như mô tả',
    'đúng như quảng cáo', 'như quảng cáo', 'đúng như giới thiệu',
    'authentic', 'original', 'genuine',
    'hàng nhật', 'hàng đức', 'hàng mỹ', 'hàng hàn',
]
AUTHENTICITY_NEG = [
    'hàng giả', 'hàng nhái', 'hàng fake', 'hàng nhập', 'hàng lậu',
    'không chính hãng', 'ko chính hãng', 'không phải chính hãng',
    'không như hình', 'ko như hình', 'không giống hình', 'ko giống hình',
    'không như mô tả', 'ko như mô tả', 'không giống mô tả',
    'ko giống mô tả', 'không đúng mô tả', 'ko đúng mô tả',
    'không đúng như hình', 'ko đúng như hình', 'không đúng như mô tả',
    'ko đúng như mô tả', 'không như quảng cáo', 'khác với mô tả',
    'khác hình', 'khác mô tả', 'khác quảng cáo', 'không giống quảng cáo',
    'không phải hàng thật', 'không phải hàng xịn',
    'bị lừa', 'bị dối', 'không trung thực', 'không đúng sự thật',
    'hàng không đúng', 'sản phẩm không đúng', 'sp không đúng',
    'không còn seal', 'seal bị bóc', 'tem bị bóc', 'không còn tem',
    'sản phẩm trung quốc', 'hàng trung quốc', 'hàng tàu', 'hàng china',
    'không phải hàng nhật', 'không phải hàng đức', 'không phải hàng mỹ',
]
AUTHENTICITY_NEUTRAL = []


def classify_aspect(text, pos_kws, neg_kws, neutral_kws):
    """Return 'Positive', 'Negative', 'Neutral', or '' for an aspect."""
    t = text.lower()

    # Check neutral first (least assertive)
    if neutral_kws and any(kw in t for kw in neutral_kws):
        return 'Neutral'

    has_pos = any(kw in t for kw in pos_kws)
    has_neg = any(kw in t for kw in neg_kws)

    if has_pos and has_neg:
        # Mixed → usually Negative wins for that aspect or
        # return the stronger one based on context
        # Simple heuristic: more neg signals → Negative
        neg_count = sum(1 for kw in neg_kws if kw in t)
        pos_count = sum(1 for kw in pos_kws if kw in t)
        if neg_count >= pos_count:
            return 'Negative'
        else:
            return 'Positive'
    elif has_neg:
        return 'Negative'
    elif has_pos:
        return 'Positive'
    return ''


def resolve_abstain_quality(text, current_label, rating):
    """
    Special handler for QUALITY Abstain values.
    Rule: if text contains 'chưa dùng'/'chưa biết' → blank (not Neutral).
    """
    t = text.lower()
    # "chưa dùng/biết" → blank
    if any(kw in t for kw in ['chưa dùng', 'chưa biết', 'chưa sử dụng',
                               'chưa thể đánh giá', 'mới nhận', 'chưa test',
                               'chưa xài', 'chưa sd', 'chưa dùng được']):
        return ''

    auto = classify_aspect(text, QUALITY_POS, QUALITY_NEG, QUALITY_NEUTRAL)
    if auto:
        return auto

    # Fallback: use rating
    if rating in (4, 5):
        return 'Positive'
    elif rating in (1, 2):
        return 'Negative'
    else:
        return 'Neutral'


# ─────────────────────────────────────────────────────────────────────────────
# Main annotation function for a single row
# ─────────────────────────────────────────────────────────────────────────────

def annotate_row(row):
    """
    row: dict with keys review_id, rating, review_content,
                       PRICE, QUALITY, DELIVERY, PACKAGING, SERVICE, AUTHENTICITY, notes
    Returns: updated dict
    """
    text = str(row.get('review_content', ''))
    try:
        rating = int(row.get('rating', 3))
    except (ValueError, TypeError):
        rating = 3

    aspects = ['PRICE', 'QUALITY', 'DELIVERY', 'PACKAGING', 'SERVICE', 'AUTHENTICITY']
    classifiers = {
        'PRICE': (PRICE_POS, PRICE_NEG, PRICE_NEUTRAL),
        'QUALITY': (QUALITY_POS, QUALITY_NEG, QUALITY_NEUTRAL),
        'DELIVERY': (DELIVERY_POS, DELIVERY_NEG, DELIVERY_NEUTRAL),
        'PACKAGING': (PACKAGING_POS, PACKAGING_NEG, PACKAGING_NEUTRAL),
        'SERVICE': (SERVICE_POS, SERVICE_NEG, SERVICE_NEUTRAL),
        'AUTHENTICITY': (AUTHENTICITY_POS, AUTHENTICITY_NEG, AUTHENTICITY_NEUTRAL),
    }

    result = dict(row)

    for asp in aspects:
        current = str(result.get(asp, '')).strip()

        # If already has a valid label (not Abstain), keep it
        if current in ('Positive', 'Negative', 'Neutral'):
            continue

        # Handle Abstain or blank
        if asp == 'QUALITY' and current == 'Abstain':
            result[asp] = resolve_abstain_quality(text, current, rating)
        elif asp == 'QUALITY' and current == '':
            auto = classify_aspect(text, QUALITY_POS, QUALITY_NEG, QUALITY_NEUTRAL)
            result[asp] = auto
        elif current == 'Abstain' or current == '':
            pos_kws, neg_kws, neutral_kws = classifiers[asp]
            auto = classify_aspect(text, pos_kws, neg_kws, neutral_kws)
            if current == 'Abstain' and not auto:
                # Must assign something for Abstain
                # Use rating as fallback for main aspects
                if asp in ('QUALITY', 'PRICE') and rating in (4, 5):
                    auto = 'Positive'
                elif asp in ('QUALITY', 'PRICE') and rating in (1, 2):
                    auto = 'Negative'
                elif asp in ('QUALITY', 'PRICE'):
                    auto = 'Neutral'
            result[asp] = auto

    return result


# ─────────────────────────────────────────────────────────────────────────────
# Read, process, write
# ─────────────────────────────────────────────────────────────────────────────

def main():
    rows = []
    with open(INPUT_FILE, 'r', encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        for row in reader:
            rows.append(row)

    print(f"Total rows read: {len(rows)}")

    # Rows 1-100 (index 0-99): keep as-is
    # Rows 101-6769 (index 100-6768): annotate
    annotated = []
    abstain_fixed = 0
    blank_filled = 0

    for i, row in enumerate(rows):
        if i < 100:
            # Keep as-is
            annotated.append(row)
        else:
            aspects = ['PRICE', 'QUALITY', 'DELIVERY', 'PACKAGING', 'SERVICE', 'AUTHENTICITY']
            # Count Abstains and blanks before
            before_abstains = sum(1 for a in aspects if str(row.get(a, '')).strip() == 'Abstain')
            before_blanks = sum(1 for a in aspects if str(row.get(a, '')).strip() == '')

            new_row = annotate_row(row)
            annotated.append(new_row)

            # Count Abstains fixed
            abstain_fixed += before_abstains
            # Count meaningful blanks filled (where auto-classifier found something)
            after_blanks = sum(1 for a in aspects if str(new_row.get(a, '')).strip() == '')
            blank_filled += max(0, before_blanks - after_blanks)

    print(f"Abstain values fixed: {abstain_fixed}")
    print(f"Blank cells filled: {blank_filled}")

    with open(OUTPUT_FILE, 'w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(annotated)

    print(f"Output written to: {OUTPUT_FILE}")
    print(f"Total rows written: {len(annotated)}")


if __name__ == '__main__':
    main()
