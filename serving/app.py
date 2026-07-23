from __future__ import annotations

import os
from contextlib import asynccontextmanager

import torch
from fastapi import FastAPI
from pydantic import BaseModel, Field
from transformers import AutoModelForSequenceClassification, AutoTokenizer


MODEL_ID = os.getenv("MODEL_ID", "Beor/smarlin-pr-reranker")
tokenizer = None
model = None


class PropertyCandidate(BaseModel):
    id: str
    text: str = Field(min_length=1, max_length=20_000)


class RankRequest(BaseModel):
    query: str = Field(min_length=2, max_length=2_000)
    properties: list[PropertyCandidate] = Field(min_length=1, max_length=100)


@asynccontextmanager
async def lifespan(_: FastAPI):
    global tokenizer, model
    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
    model = AutoModelForSequenceClassification.from_pretrained(MODEL_ID)
    model.eval()
    yield


app = FastAPI(title="Smarlin PR Reranker", version="0.1.0", lifespan=lifespan)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "model": MODEL_ID}


@app.post("/rank")
def rank(payload: RankRequest) -> dict:
    pairs = [(payload.query, candidate.text) for candidate in payload.properties]
    encoded = tokenizer(
        [pair[0] for pair in pairs],
        [pair[1] for pair in pairs],
        padding=True,
        truncation=True,
        max_length=512,
        return_tensors="pt",
    )
    with torch.inference_mode():
        logits = model(**encoded).logits.squeeze(-1)
        scores = torch.sigmoid(logits).tolist()
    ranked = sorted(
        (
            {"propertyId": candidate.id, "score": float(score)}
            for candidate, score in zip(payload.properties, scores, strict=True)
        ),
        key=lambda item: item["score"],
        reverse=True,
    )
    return {"model": MODEL_ID, "results": ranked}

