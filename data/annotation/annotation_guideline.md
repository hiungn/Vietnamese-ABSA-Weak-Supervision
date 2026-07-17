# HƯỚNG DẪN DÁN NHÃN ABSA — ASPECT-BASED SENTIMENT ANALYSIS
# Dùng cho: Hỗ trợ annotator dán nhãn thủ công trên tập dữ liệu review Tiki tiếng Việt

---

## 1. TỔNG QUAN NHIỆM VỤ

Bạn là trợ lý hỗ trợ dán nhãn cho bài toán Phân tích cảm xúc theo khía cạnh (ABSA) trên dữ liệu review thương mại điện tử Tiki (tiếng Việt).

Mỗi review cần được gán nhãn cho **6 khía cạnh** (aspect):
- **PRICE** — Giá cả
- **QUALITY** — Chất lượng sản phẩm
- **DELIVERY** — Giao hàng
- **PACKAGING** — Đóng gói
- **SERVICE** — Dịch vụ chăm sóc khách hàng
- **AUTHENTICITY** — Chính hãng / Đúng mô tả

Mỗi khía cạnh nhận **1 trong 4 nhãn**:
- **POS** — Tích cực (khen)
- **NEG** — Tiêu cực (chê)
- **NEU** — Trung lập (có nhắc đến nhưng không khen không chê, mô tả khách quan)
- **NONE** — Không nhắc đến khía cạnh này trong review

---

## 2. QUY TẮC CHUNG

1. **NONE** = review hoàn toàn KHÔNG nhắc gì về khía cạnh đó. Đây là nhãn mặc định.
2. **NEU** = có nhắc đến khía cạnh nhưng chỉ mô tả khách quan, không thể hiện cảm xúc khen hay chê.
3. Chỉ gán nhãn dựa trên **nội dung câu chữ** của review. KHÔNG đoán ý từ số sao (rating).
4. Nếu cùng 1 khía cạnh vừa có khen vừa có chê → lấy cảm xúc **cuối cùng** trong câu hoặc cảm xúc **mạnh hơn**.
5. Một review có thể nhắc đến **nhiều khía cạnh cùng lúc** — gán nhãn độc lập cho từng khía cạnh.
6. Giá trị hợp lệ chỉ gồm: `POS`, `NEG`, `NEU`, `NONE` (viết hoa, không viết tắt khác).

---

## 3. TIÊU CHÍ CHI TIẾT TỪNG KHÍA CẠNH

### 3.1. PRICE (Giá cả)

**Nội dung bao gồm:** Giá đắt/rẻ, mã giảm giá, tính kinh tế, đáng tiền hay không, phí vận chuyển (nếu phàn nàn/khen về tiền).

**Nội dung LOẠI TRỪ (KHÔNG thuộc PRICE):**
- Chất lượng vật liệu → thuộc QUALITY
- Cách shop phục vụ → thuộc SERVICE

| Nhãn | Khi nào gán | Ví dụ |
|------|-------------|-------|
| POS | Khen rẻ, đáng tiền, giảm giá tốt, tiết kiệm | "giá rẻ hơn ngoài shop", "đáng đồng tiền", "sale tốt", "freeship nữa" |
| NEG | Chê đắt, không đáng tiền, phí ship cao | "giá cao hơn ngoài", "đắt mà chất lượng tệ", "phí ship mắc quá" |
| NEU | Nhắc giá nhưng không khen/chê | "mua giá 200k", "giá như trên web", "giá niêm yết" |
| NONE | Không nhắc gì về giá/tiền | |

**Lưu ý quan trọng:**
- "Đáng tiền" = POS. "Không đáng tiền" = NEG.
- **Phí ship / phí vận chuyển thuộc PRICE** (vì liên quan đến tiền), KHÔNG thuộc DELIVERY.
- "Rẻ mà tốt" → PRICE: POS + QUALITY: POS (2 khía cạnh riêng biệt).

---

### 3.2. QUALITY (Chất lượng sản phẩm)

**Nội dung bao gồm:** Hiệu năng, độ bền, ngoại hình sản phẩm, mùi vị, kích thước, tính năng, vật liệu, hoạt động của sản phẩm.

**Nội dung LOẠI TRỪ (KHÔNG thuộc QUALITY):**
- Cách shop phục vụ → thuộc SERVICE
- Cách đóng gói hộp/thùng → thuộc PACKAGING
- Đúng/sai mô tả, thật/giả → thuộc AUTHENTICITY

| Nhãn | Khi nào gán | Ví dụ |
|------|-------------|-------|
| POS | Khen sản phẩm tốt, bền, đẹp, hoạt động tốt | "pin trâu", "vải mềm mịn", "âm thanh hay", "nấu nhanh", "màu sắc đẹp" |
| NEG | Chê lỗi, hỏng, xấu, kém chất lượng | "bị lag", "hư sau 1 tuần", "mùi nhựa khó chịu", "size sai so với bảng size" |
| NEU | Mô tả sản phẩm không khen/chê | "bình giữ nhiệt 500ml", "màu đen", "nặng 1.2kg" |
| NONE | Không nhắc gì về chất lượng/tính năng | |

**Lưu ý quan trọng:**
- Tính năng, hiệu năng, độ bền, ngoại hình, mùi, kích thước → đều thuộc QUALITY.
- **"Sản phẩm bị móp/vỡ/nứt"** → QUALITY NEG (nói về sản phẩm bên trong).
- **"Thùng bị móp"** → PACKAGING NEG (nói về bao bì bên ngoài). Xem mục 3.4.
- "Đẹp/tốt/ổn" khi nói về **sản phẩm** → QUALITY. Khi nói về **shop** → SERVICE.
- "Nấu nhanh", "hút bụi tốt", "giữ nhiệt tốt" → QUALITY POS (tính năng sản phẩm).

---

### 3.3. DELIVERY (Giao hàng)

**Nội dung bao gồm:** Tốc độ giao hàng, thái độ shipper, thời gian chờ đợi, tình trạng giao (thất lạc, mất hàng).

**Nội dung LOẠI TRỪ (KHÔNG thuộc DELIVERY):**
- Cách đóng gói hộp → thuộc PACKAGING
- Phí ship đắt/rẻ → thuộc PRICE
- Giao nhầm size/màu/mẫu → thuộc AUTHENTICITY

| Nhãn | Khi nào gán | Ví dụ |
|------|-------------|-------|
| POS | Giao nhanh, đúng hẹn, shipper tốt | "giao nhanh lắm", "nhận hàng sau 1 ngày", "shipper dễ thương", "giao hỏa tốc đúng hẹn" |
| NEG | Giao chậm, trễ, shipper thái độ xấu | "giao trễ 3 ngày", "shipper quăng hàng", "thất lạc", "chờ 2 tuần mới nhận" |
| NEU | Nhắc giao hàng nhưng không khen/chê | "nhận hàng ngày 15/3", "giao bình thường", "đã nhận hàng" |
| NONE | Không nhắc gì về giao hàng | |

**Lưu ý quan trọng:**
- **"Phí ship đắt"** thuộc PRICE, KHÔNG thuộc DELIVERY (vì nói về tiền).
- **"Giao nhầm size/màu"** thuộc AUTHENTICITY, KHÔNG thuộc DELIVERY (vì nói về sai mô tả).
- "Giao nhanh" = DELIVERY POS. "Nấu nhanh" = QUALITY POS. Từ "nhanh" phụ thuộc ngữ cảnh.
- "Shipper dễ thương/nhiệt tình" = DELIVERY POS (thái độ người giao hàng, không phải shop).

---

### 3.4. PACKAGING (Đóng gói)

**Nội dung bao gồm:** Độ chắc chắn của hộp/thùng giao hàng, bọc chống sốc, niêm phong, ngoại quan kiện hàng, cách đóng gói.

**Nội dung LOẠI TRỪ (KHÔNG thuộc PACKAGING):**
- Sản phẩm bên trong bị lỗi → thuộc QUALITY
- Chất lượng hàng hóa → thuộc QUALITY

| Nhãn | Khi nào gán | Ví dụ |
|------|-------------|-------|
| POS | Đóng gói kỹ, chắc chắn, đẹp | "bọc kĩ 3 lớp", "thùng carton chắc chắn", "bookcare cẩn thận", "có chống sốc" |
| NEG | Đóng gói ẩu, hộp bị hư | "thùng bị móp", "không có chống sốc", "bìa sách bị gập", "hộp bị bóc rồi" |
| NEU | Nhắc đóng gói nhưng không khen/chê | "hàng được bọc nilon", "đóng trong hộp carton" |
| NONE | Không nhắc gì về đóng gói/bao bì | |

**Lưu ý quan trọng:**
- Hộp/thùng/bao bì/chống sốc/niêm phong/xốp/bubble wrap → PACKAGING.
- **"Thùng bị móp"** = PACKAGING NEG (thùng = bao bì). **"Nồi bị móp"** = QUALITY NEG (nồi = sản phẩm).
- Từ "hộp" cần xem ngữ cảnh: "hộp cơm" = sản phẩm (QUALITY), "hộp giao hàng" / "hộp carton" = PACKAGING.
- "Bìa sách bị cong/gập" do vận chuyển → PACKAGING NEG.
- "Hộp bị khui/bóc rồi/đã mở" → PACKAGING NEG (niêm phong bị phá).

---

### 3.5. SERVICE (Dịch vụ)

**Nội dung bao gồm:** Tư vấn của shop, tốc độ phản hồi chat/tin nhắn, chính sách bảo hành, đổi trả, thái độ shop/nhân viên.

**Nội dung LOẠI TRỪ (KHÔNG thuộc SERVICE):**
- Chất lượng hàng hóa → thuộc QUALITY
- Tốc độ giao hàng → thuộc DELIVERY
- Thái độ shipper → thuộc DELIVERY

| Nhãn | Khi nào gán | Ví dụ |
|------|-------------|-------|
| POS | Khen shop/nhân viên, hỗ trợ tốt, bảo hành nhanh | "shop nhiệt tình", "bảo hành nhanh", "tư vấn kỹ", "đổi trả dễ dàng" |
| NEG | Chê shop, không phản hồi, từ chối bảo hành | "shop không trả lời", "từ chối đổi trả", "thái độ tệ", "không giải quyết" |
| NEU | Nhắc shop/dịch vụ nhưng không khen/chê | "đã liên hệ shop", "shop ở HCM" |
| NONE | Không nhắc gì về shop/dịch vụ | |

**Lưu ý quan trọng:**
- Tư vấn, phản hồi chat, bảo hành, đổi trả, thái độ shop → SERVICE.
- **"Cảm ơn shop"** đơn thuần = POS (nhẹ). **"Cảm ơn shop rất nhiệt tình"** = POS (rõ ràng).
- Nếu chỉ nhắc tên shop mà không đánh giá gì → NONE.
- **"Bảo hành nhanh"** = SERVICE POS, KHÔNG phải DELIVERY POS.
- **"Shipper nhiệt tình"** = DELIVERY POS (shipper = người giao, không phải shop).

---

### 3.6. AUTHENTICITY (Chính hãng / Đúng mô tả)

**Nội dung bao gồm:** Tem mác, mã vạch, đối chiếu thật — giả, hàng có đúng như mô tả/hình ảnh/quảng cáo hay không, giao nhầm mẫu/size/màu.

**Nội dung LOẠI TRỪ (KHÔNG thuộc AUTHENTICITY):**
- Khen sản phẩm đẹp/tốt chung chung → thuộc QUALITY
- Tốc độ giao hàng → thuộc DELIVERY

| Nhãn | Khi nào gán | Ví dụ |
|------|-------------|-------|
| POS | Xác nhận hàng thật, đúng mô tả, đúng hình | "hàng chính hãng có tem", "đúng như mô tả", "giống hình 100%", "hàng thật" |
| NEG | Hàng giả, sai mô tả, giao nhầm | "hàng nhái rõ ràng", "không giống hình", "giao nhầm size", "khác xa quảng cáo" |
| NEU | Nhắc mô tả/hàng thật nhưng không khen/chê | "có tem trên hộp", "hàng Việt Nam", "có mã vạch" |
| NONE | Không nhắc gì về thật/giả/mô tả | |

**Lưu ý quan trọng:**
- Tem mác, mã vạch, đúng/sai mô tả, giống/khác hình → AUTHENTICITY.
- **"Giao nhầm size/màu/mẫu"** thuộc AUTHENTICITY NEG (vì không đúng mô tả), KHÔNG thuộc DELIVERY.
- **"Thiếu phụ kiện"** so với mô tả → AUTHENTICITY NEG.
- "Tưởng hàng xịn ai dè hàng nhái" = AUTHENTICITY NEG (kỳ vọng bị phá vỡ về tính chân thực).
- **"Sản phẩm đẹp/tốt"** chung chung → QUALITY POS, KHÔNG phải AUTHENTICITY.

---

## 4. CÁC TRƯỜNG HỢP HAY NHẦM

| # | Câu review | Sai thường gặp | Đáp án đúng | Giải thích |
|---|-----------|----------------|-------------|------------|
| 1 | "phí ship đắt" | DELIVERY NEG | **PRICE NEG** | Phí ship là về tiền → PRICE |
| 2 | "thùng bị móp" | QUALITY NEG | **PACKAGING NEG** | Thùng = bao bì → PACKAGING |
| 3 | "nồi bị móp" | PACKAGING NEG | **QUALITY NEG** | Nồi = sản phẩm → QUALITY |
| 4 | "giao nhầm size" | DELIVERY NEG | **AUTHENTICITY NEG** | Nhầm size = không đúng mô tả |
| 5 | "shop tốt" | QUALITY POS | **SERVICE POS** | Shop = dịch vụ → SERVICE |
| 6 | "sản phẩm đẹp" | AUTHENTICITY POS | **QUALITY POS** | Đẹp = chất lượng → QUALITY |
| 7 | "hàng giống hình" | QUALITY POS | **AUTHENTICITY POS** | Giống hình = đúng mô tả → AUTH |
| 8 | "giao nhanh, đóng gói kỹ" | Cả 2 vào DELIVERY | **DELIVERY POS + PACKAGING POS** | 2 khía cạnh khác nhau |
| 9 | "giá rẻ mà chất lượng tốt" | Chỉ gán QUALITY | **PRICE POS + QUALITY POS** | 2 khía cạnh khác nhau |
| 10 | "tưởng hàng xịn ai dè hàng nhái" | QUALITY NEG | **AUTHENTICITY NEG** | Kỳ vọng bị phá vỡ về thật/giả |
| 11 | "không giống hình" | QUALITY NEG | **AUTHENTICITY NEG** | Không giống hình = sai mô tả |
| 12 | "bảo hành nhanh" | DELIVERY POS | **SERVICE POS** | Bảo hành = dịch vụ shop |
| 13 | "giao nhanh" | QUALITY POS | **DELIVERY POS** | "Nhanh" đi với "giao" = giao hàng |
| 14 | "nấu nhanh" | DELIVERY POS | **QUALITY POS** | "Nhanh" đi với "nấu" = tính năng SP |

---

## 5. CÁC TỪ KHÓA THAM KHẢO THEO KHÍA CẠNH

### PRICE
Tích cực: giá rẻ, đáng tiền, tiết kiệm, sale tốt, giảm giá, freeship, miễn phí giao hàng
Tiêu cực: đắt, mắc, không đáng tiền, tăng giá, phí ship cao, phí vận chuyển đắt

### QUALITY
Tích cực: tốt, đẹp, bền, xịn, chất, pin trâu, hoạt động tốt, mềm mịn, thơm, vừa size
Tiêu cực: lỗi, hỏng, hư, lag, dỏm, xấu, mùi nhựa, nhăn nheo, nứt, vỡ (sản phẩm), sai size

### DELIVERY
Tích cực: giao nhanh, đúng hẹn, shipper dễ thương, nhận sớm, hỏa tốc
Tiêu cực: giao chậm, trễ, muộn, lâu, shipper quăng hàng, thất lạc, mất hàng

### PACKAGING
Tích cực: bọc kĩ, chắc chắn, chống sốc, đóng gói cẩn thận, bookcare, niêm phong kỹ
Tiêu cực: thùng móp, hộp méo, không chống sốc, đóng gói ẩu, sơ sài, bìa sách gập

### SERVICE
Tích cực: shop nhiệt tình, tư vấn kỹ, bảo hành nhanh, đổi trả dễ, hỗ trợ tốt, chuyên nghiệp
Tiêu cực: không phản hồi, từ chối bảo hành, thái độ tệ, tắc trách, không giải quyết, im lặng

### AUTHENTICITY
Tích cực: chính hãng, đúng mô tả, giống hình, hàng thật, có tem, chuẩn như quảng cáo
Tiêu cực: hàng giả, hàng nhái, sai mô tả, không giống hình, giao nhầm size/màu, khác xa mô tả, thiếu phụ kiện

---

## 6. QUY TRÌNH GÁN NHÃN CHO MỖI REVIEW

Khi đọc một review, thực hiện theo thứ tự sau:

1. **Đọc toàn bộ review** — hiểu tổng thể người dùng đang nói về cái gì.
2. **Xác định các khía cạnh được nhắc đến** — review này nhắc đến bao nhiêu trong 6 khía cạnh?
3. **Với mỗi khía cạnh được nhắc đến**, xác định cảm xúc:
   - Có từ khen → POS
   - Có từ chê → NEG
   - Chỉ mô tả khách quan → NEU
4. **Các khía cạnh KHÔNG được nhắc đến** → gán NONE.
5. **Kiểm tra lại** — xem có nhầm lẫn giữa các khía cạnh không (xem mục 4).

---

## 7. VÍ DỤ HOÀN CHỈNH

### Ví dụ 1:
**Review:** "Sản phẩm đẹp, chất lượng tốt. Giao hàng nhanh, đóng gói cẩn thận. Giá hơi đắt nhưng đáng tiền."

| PRICE | QUALITY | DELIVERY | PACKAGING | SERVICE | AUTHENTICITY |
|-------|---------|----------|-----------|---------|-------------|
| POS | POS | POS | POS | NONE | NONE |

Giải thích: "hơi đắt nhưng đáng tiền" → cuối cùng là khen → PRICE POS.

### Ví dụ 2:
**Review:** "Hàng nhái rõ ràng, không giống hình trên web. Shop không giải quyết, thái độ tệ."

| PRICE | QUALITY | DELIVERY | PACKAGING | SERVICE | AUTHENTICITY |
|-------|---------|----------|-----------|---------|-------------|
| NONE | NONE | NONE | NONE | NEG | NEG |

### Ví dụ 3:
**Review:** "Giao nhanh, thùng carton chắc chắn. Sản phẩm bình thường, giá 200k."

| PRICE | QUALITY | DELIVERY | PACKAGING | SERVICE | AUTHENTICITY |
|-------|---------|----------|-----------|---------|-------------|
| NEU | NEU | POS | POS | NONE | NONE |

Giải thích: "giá 200k" chỉ nêu giá, không khen/chê → NEU. "bình thường" = không rõ cảm xúc → NEU.

### Ví dụ 4:
**Review:** "Giao trễ 5 ngày, thùng bị móp méo, sản phẩm bên trong cũng bị nứt. Liên hệ shop thì không phản hồi."

| PRICE | QUALITY | DELIVERY | PACKAGING | SERVICE | AUTHENTICITY |
|-------|---------|----------|-----------|---------|-------------|
| NONE | NEG | NEG | NEG | NEG | NONE |

Giải thích: "thùng bị móp" = PACKAGING NEG. "sản phẩm bị nứt" = QUALITY NEG. "không phản hồi" = SERVICE NEG.

### Ví dụ 5:
**Review:** "Mua giá 150k, giao nhầm size, đã liên hệ shop đổi trả được."

| PRICE | QUALITY | DELIVERY | PACKAGING | SERVICE | AUTHENTICITY |
|-------|---------|----------|-----------|---------|-------------|
| NEU | NONE | NONE | NONE | POS | NEG |

Giải thích: "giá 150k" = NEU. "giao nhầm size" = AUTHENTICITY NEG. "đổi trả được" = SERVICE POS. Lưu ý "giao nhầm" KHÔNG phải DELIVERY.
