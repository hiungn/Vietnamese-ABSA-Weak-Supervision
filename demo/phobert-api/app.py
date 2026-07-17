from fastapi import FastAPI
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware
from transformers import AutoTokenizer, AutoModel
import torch
import torch.nn as nn
from utils import clean_text
import os

MODEL_ID = os.getenv("MODEL_ID", "hiuS04/phobert-absa-method3")

ASPECTS = ["PRICE", "QUALITY", "DELIVERY", "PACKAGING", "SERVICE", "AUTHENTICITY"]
LABELS  = ["POS", "NEG", "NEU", "NONE"]


class PhoBERTABSA(nn.Module):
    def __init__(self, dropout=0.1):
        super().__init__()
        self.bert = AutoModel.from_pretrained("vinai/phobert-base-v2")
        self.heads = nn.ModuleList([
            nn.Linear(768, 4) for _ in range(6)
        ])
        self.dropout = nn.Dropout(dropout)

    def forward(self, input_ids, attention_mask):
        out = self.bert(input_ids=input_ids, attention_mask=attention_mask)
        cls = self.dropout(out.last_hidden_state[:, 0, :])
        return torch.stack([h(cls) for h in self.heads], dim=1)  # (B, 6, 4)


# Load tokenizer + model
tokenizer = AutoTokenizer.from_pretrained("vinai/phobert-base-v2", use_fast=False)
model = PhoBERTABSA(dropout=0.333)

# Load weights from HuggingFace Hub
from huggingface_hub import hf_hub_download
weights_path = hf_hub_download(repo_id=MODEL_ID, filename="phobert_method3_best.pt")
model.load_state_dict(torch.load(weights_path, map_location="cpu"))
model.eval()

app = FastAPI(title="PhoBERT ABSA API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class TextInput(BaseModel):
    text: str


@app.get("/")
def root():
    return {"message": "PhoBERT ABSA API — 6 aspects, 4 classes (POS/NEG/NEU/NONE)"}


@app.post("/predict")
def predict(inp: TextInput):
    raw_text = inp.text.strip()
    if not raw_text:
        return {"error": "Text cannot be empty"}

    cleaned = clean_text(raw_text)
    inputs = tokenizer(cleaned, return_tensors="pt", truncation=True, max_length=256)

    with torch.no_grad():
        logits = model(inputs["input_ids"], inputs["attention_mask"])  # (1, 6, 4)
        probs  = torch.softmax(logits, dim=-1)                         # (1, 6, 4)
        preds  = logits.argmax(dim=-1)[0].tolist()                     # (6,)

    result = {}
    for i, asp in enumerate(ASPECTS):
        label = LABELS[preds[i]]
        conf  = round(probs[0, i, preds[i]].item(), 4)
        result[asp] = {"label": label, "confidence": conf}

    return {
        "original_text": raw_text,
        "aspects": result
    }
