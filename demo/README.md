# Demo — Tiki ABSA Analyzer

Phân tích cảm xúc theo 6 khía cạnh (PRICE, QUALITY, DELIVERY, PACKAGING, SERVICE, AUTHENTICITY) trên review Tiki.vn.

---

## Cấu trúc

```
demo/
├── phobert-api/          ← FastAPI server (deploy lên HuggingFace Spaces)
│   ├── app.py
│   ├── utils.py
│   ├── requirements.txt
│   ├── Dockerfile
│   └── upload_model.py   ← upload model weights lên HF Hub
└── phobert-extension/    ← Chrome extension inject vào tiki.vn
    ├── content.js
    ├── manifest.json
    ├── styles.css
    └── icons/icon.jpg
```

---

## Bước 1 — Upload model lên Hugging Face Hub

```bash
pip install huggingface_hub
python -c "from huggingface_hub import notebook_login; notebook_login()"
# Hoặc dùng token trực tiếp:
# python -c "from huggingface_hub import login; login(token='hf_xxx')"

cd demo/phobert-api
python upload_model.py
```

Sau khi chạy xong, model sẽ ở: `https://huggingface.co/hiuS04/phobert-absa-method3`

---

## Bước 2 — Deploy API lên Hugging Face Spaces

1. Vào https://huggingface.co/new-space
2. Chọn **Docker** SDK
3. Tạo Space tên: `phobert-absa-server`
4. Upload toàn bộ file trong `demo/phobert-api/` lên Space
5. Sau khi build xong, API endpoint sẽ là:
   ```
   https://hiuS04-phobert-absa-server.hf.space/predict
   ```

> Nếu Space chậm lần đầu (cold start ~30s) là bình thường — giống kỳ trước.

---

## Bước 3 — Cài extension vào Chrome

1. Mở Chrome → `chrome://extensions/`
2. Bật **Developer mode** (góc trên phải)
3. Click **Load unpacked** → chọn thư mục `demo/phobert-extension/`
4. Extension hiện trong danh sách là thành công

---

## Bước 4 — Chạy demo

1. Vào trang sản phẩm Tiki bất kỳ (URL dạng `tiki.vn/.../p\d+.html`)
2. Click nút **📊 Phân tích ABSA** (góc dưới phải)
3. Extension tự fetch từng batch review → gọi API → hiển thị real-time theo khía cạnh
4. Click **📋 Xem chi tiết** để xem review theo từng khía cạnh (tab PRICE, QUALITY, ...)
5. Nút **⏸ Tạm dừng** / **▶ Tiếp tục** để kiểm soát luồng

---

## Lưu ý nếu API chưa deploy

Để test local trước khi deploy HF Spaces:

```bash
cd demo/phobert-api
pip install -r requirements.txt
uvicorn app:app --host 0.0.0.0 --port 7860
```

Sau đó đổi `API_URL` trong `content.js` thành:
```js
const API_URL = "http://localhost:7860/predict";
```
