# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "accelerate>=1.0",
#   "datasets>=3.0",
#   "huggingface-hub>=0.28",
#   "trackio>=0.4",
#   "transformers>=4.51",
# ]
# ///
"""Train Smarlin-PR-Reranker and push it to a private Hugging Face repository.

This script is intended to run after the generated dataset has been reviewed.
It can run locally with `uv run` or be submitted inline to Hugging Face Jobs.
"""

from __future__ import annotations

import argparse
import os

from datasets import load_dataset
from transformers import (
    AutoModelForSequenceClassification,
    AutoTokenizer,
    DataCollatorWithPadding,
    Trainer,
    TrainingArguments,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--train-file", default="data/training/train.jsonl")
    parser.add_argument("--validation-file", default="data/training/validation.jsonl")
    parser.add_argument(
        "--base-model",
        default="tomaarsen/Qwen3-Reranker-0.6B-seq-cls",
    )
    parser.add_argument(
        "--hub-model-id",
        default=os.getenv("HF_MODEL_REPO", "Beor/smarlin-pr-reranker"),
    )
    parser.add_argument("--output-dir", default="outputs/smarlin-pr-reranker")
    parser.add_argument("--epochs", type=float, default=2)
    parser.add_argument("--learning-rate", type=float, default=2e-5)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    dataset = load_dataset(
        "json",
        data_files={"train": args.train_file, "validation": args.validation_file},
    )
    tokenizer = AutoTokenizer.from_pretrained(args.base_model)

    def tokenize(batch: dict) -> dict:
        encoded = tokenizer(
            batch["query"],
            batch["property_text"],
            truncation=True,
            max_length=512,
        )
        encoded["labels"] = batch["label"]
        return encoded

    columns = dataset["train"].column_names
    tokenized = dataset.map(tokenize, batched=True, remove_columns=columns)
    model = AutoModelForSequenceClassification.from_pretrained(
        args.base_model,
        num_labels=1,
        problem_type="regression",
    )
    training_args = TrainingArguments(
        output_dir=args.output_dir,
        learning_rate=args.learning_rate,
        num_train_epochs=args.epochs,
        per_device_train_batch_size=4,
        per_device_eval_batch_size=8,
        gradient_accumulation_steps=8,
        gradient_checkpointing=True,
        eval_strategy="epoch",
        save_strategy="epoch",
        load_best_model_at_end=True,
        metric_for_best_model="eval_loss",
        push_to_hub=True,
        hub_model_id=args.hub_model_id,
        hub_private_repo=True,
        report_to=["trackio"],
        run_name="smarlin-pr-reranker-v1",
        logging_steps=20,
        fp16=True,
    )
    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=tokenized["train"],
        eval_dataset=tokenized["validation"],
        processing_class=tokenizer,
        data_collator=DataCollatorWithPadding(tokenizer),
    )
    trainer.train()
    trainer.push_to_hub()


if __name__ == "__main__":
    main()

