#!/usr/bin/env python3
"""
ia/scripts/finetune.py
=======================
Fine-tuning QLoRA d'un LLM (Mistral 7B ou LLaMA 2 7B) sur le corpus SyGMAT.

Prérequis :
  pip install transformers peft bitsandbytes accelerate datasets trl

GPU recommandé : 16 GB VRAM (RTX 3090, A100) ou Google Colab Pro (T4/A100).
Avec QLoRA 4-bit, fonctionne sur T4 (16 GB) sans OOM.

Usage :
  python ia/scripts/finetune.py
  python ia/scripts/finetune.py --base_model mistralai/Mistral-7B-v0.1
  python ia/scripts/finetune.py --base_model meta-llama/Llama-2-7b-hf
  python ia/scripts/finetune.py --base_model gpt2  # pour test sur CPU
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import torch
from datasets import load_dataset
from transformers import (
    AutoTokenizer,
    AutoModelForCausalLM,
    TrainingArguments,
    BitsAndBytesConfig,
)
from peft import LoraConfig, get_peft_model, TaskType
from trl import SFTTrainer


# ──────────────────────────────────────────────────────────────────────────────
# Configuration par défaut
# ──────────────────────────────────────────────────────────────────────────────

DEFAULTS = {
    "base_model":  "mistralai/Mistral-7B-v0.1",
    "train_file":  "ia/data/dataset_train.jsonl",
    "eval_file":   "ia/data/dataset_eval.jsonl",
    "output_dir":  "./modele_ia",
    "max_seq_len": 1024,
    "epochs":      3,
    "batch_size":  4,
    "grad_accum":  4,
    "lr":          2e-4,
    # LoRA
    "lora_r":      16,
    "lora_alpha":  32,
    "lora_dropout": 0.05,
}


# ──────────────────────────────────────────────────────────────────────────────
# Chargement du modèle en 4-bit
# ──────────────────────────────────────────────────────────────────────────────

def load_base_model(model_name: str):
    print(f"📦 Chargement du modèle de base : {model_name}")

    bnb_config = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_compute_dtype=torch.float16,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_use_double_quant=True,
    )

    tokenizer = AutoTokenizer.from_pretrained(model_name, use_fast=True)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
        tokenizer.padding_side = "right"

    model = AutoModelForCausalLM.from_pretrained(
        model_name,
        quantization_config=bnb_config,
        device_map="auto",
        trust_remote_code=True,
    )
    model.config.use_cache = False  # requis pour gradient checkpointing

    return tokenizer, model


# ──────────────────────────────────────────────────────────────────────────────
# Application de LoRA
# ──────────────────────────────────────────────────────────────────────────────

def apply_lora(model, r: int, alpha: int, dropout: float):
    print(f"🔗 Application de LoRA (r={r}, alpha={alpha})")

    # Cibles : couches d'attention (q_proj, v_proj — standard pour Mistral/LLaMA)
    lora_config = LoraConfig(
        task_type=TaskType.CAUSAL_LM,
        r=r,
        lora_alpha=alpha,
        lora_dropout=dropout,
        bias="none",
        target_modules=["q_proj", "v_proj", "k_proj", "o_proj",
                        "gate_proj", "up_proj", "down_proj"],
    )

    model = get_peft_model(model, lora_config)
    model.print_trainable_parameters()
    return model


# ──────────────────────────────────────────────────────────────────────────────
# Fine-tuning
# ──────────────────────────────────────────────────────────────────────────────

def finetune(cfg: dict) -> None:
    tokenizer, model = load_base_model(cfg["base_model"])
    model = apply_lora(model, cfg["lora_r"], cfg["lora_alpha"], cfg["lora_dropout"])

    # Dataset
    print("📂 Chargement du dataset…")
    data_files = {"train": cfg["train_file"]}
    if Path(cfg["eval_file"]).exists():
        data_files["validation"] = cfg["eval_file"]

    dataset = load_dataset("json", data_files=data_files)
    print(f"   Train : {len(dataset['train'])} exemples")
    if "validation" in dataset:
        print(f"   Eval  : {len(dataset['validation'])} exemples")

    # Arguments d'entraînement
    training_args = TrainingArguments(
        output_dir=cfg["output_dir"],
        num_train_epochs=cfg["epochs"],
        per_device_train_batch_size=cfg["batch_size"],
        gradient_accumulation_steps=cfg["grad_accum"],
        learning_rate=cfg["lr"],
        fp16=True,
        logging_steps=10,
        evaluation_strategy="epoch" if "validation" in dataset else "no",
        save_strategy="epoch",
        save_total_limit=2,
        load_best_model_at_end=True if "validation" in dataset else False,
        warmup_ratio=0.05,
        lr_scheduler_type="cosine",
        report_to="none",
        dataloader_num_workers=2,
        gradient_checkpointing=True,
        optim="paged_adamw_8bit",
    )

    # Trainer SFT (Supervised Fine-Tuning)
    trainer = SFTTrainer(
        model=model,
        tokenizer=tokenizer,
        train_dataset=dataset["train"],
        eval_dataset=dataset.get("validation"),
        dataset_text_field="text",
        max_seq_length=cfg["max_seq_len"],
        args=training_args,
        packing=True,   # pack plusieurs séquences courtes dans un même batch
    )

    print("\n🚀 Démarrage de l'entraînement…")
    trainer.train()

    # Sauvegarder le modèle fusionné
    print(f"\n💾 Sauvegarde du modèle dans {cfg['output_dir']}…")
    trainer.save_model(cfg["output_dir"])
    tokenizer.save_pretrained(cfg["output_dir"])

    print("✅ Fine-tuning terminé !")
    print(f"   Modèle sauvegardé : {cfg['output_dir']}")
    print(f"   Activez-le : export CHATBOT_MODE=local CHATBOT_MODEL_PATH={cfg['output_dir']}")


# ──────────────────────────────────────────────────────────────────────────────
# Point d'entrée
# ──────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Fine-tuning QLoRA — SyGMAT")
    parser.add_argument("--base_model",    default=DEFAULTS["base_model"])
    parser.add_argument("--train_file",    default=DEFAULTS["train_file"])
    parser.add_argument("--eval_file",     default=DEFAULTS["eval_file"])
    parser.add_argument("--output_dir",    default=DEFAULTS["output_dir"])
    parser.add_argument("--epochs",        type=int,   default=DEFAULTS["epochs"])
    parser.add_argument("--batch_size",    type=int,   default=DEFAULTS["batch_size"])
    parser.add_argument("--lr",            type=float, default=DEFAULTS["lr"])
    parser.add_argument("--lora_r",        type=int,   default=DEFAULTS["lora_r"])
    args = parser.parse_args()

    cfg = dict(DEFAULTS)
    cfg.update(vars(args))
    finetune(cfg)
