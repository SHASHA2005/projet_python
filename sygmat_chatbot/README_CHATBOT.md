# Module Chatbot IA — SyGMAT

Assistant conversationnel spécialisé en matériel topographique et géodésique.

---

## Trois modes de fonctionnement

### 1. Mode STUB (défaut — zéro dépendance)
Réponses prédéfinies basées sur des mots-clés. Couvre :
- Station totale (mise en station, orientation, calibration)
- GNSS/GPS (procédures, RTK, PDOP)
- Nivellement géométrique
- Télémètre laser
- Procédures d'emprunt et restitution
- Signalement de pannes

```bash
export CHATBOT_MODE=stub
python manage.py runserver
```

---

### 2. Mode RAG (Retrieval-Augmented Generation)
Recherche sémantique dans les manuels PDF indexés.

#### Installation
```bash
pip install sentence-transformers faiss-cpu pdfplumber numpy
```

#### Construction de l'index
```bash
# Placez vos PDF dans ia/data/raw/
mkdir -p ia/data/raw
cp /chemin/vers/manuels/*.pdf ia/data/raw/

# Construire l'index FAISS
python ia/scripts/build_index.py --source ia/data/raw/ --output ia/index/
```

#### Activation
```bash
export CHATBOT_MODE=rag
export CHATBOT_INDEX_PATH=./ia/index
python manage.py runserver
```

---

### 3. Mode LOCAL (LLM fine-tuné)
Inférence sur un modèle Mistral 7B ou LLaMA 2 fine-tuné avec QLoRA.

#### Installation GPU
```bash
pip install torch transformers peft bitsandbytes accelerate trl datasets
```

#### Étape 1 — Préparer le dataset
```bash
mkdir -p ia/data/raw
# Copiez vos PDF, TXT, JSON dans ia/data/raw/

python ia/scripts/prepare_dataset.py \
  --source ia/data/raw/ \
  --output ia/data/ \
  --eval 0.1
```

Le dataset seed (6 paires Q/R manuelles de haute qualité) est inclus par défaut.

#### Étape 2 — Fine-tuning QLoRA
```bash
# Mistral 7B (recommandé)
python ia/scripts/finetune.py \
  --base_model mistralai/Mistral-7B-v0.1 \
  --train_file ia/data/dataset_train.jsonl \
  --eval_file  ia/data/dataset_eval.jsonl \
  --output_dir ./modele_ia \
  --epochs 3

# LLaMA 2 7B
python ia/scripts/finetune.py --base_model meta-llama/Llama-2-7b-hf

# Test léger sur CPU (GPT-2)
python ia/scripts/finetune.py --base_model gpt2 --epochs 1
```

**Ressources GPU :**
- T4 16GB (Google Colab Pro) ✅
- RTX 3090 24GB ✅
- CPU uniquement → utiliser gpt2 ou le mode RAG

#### Étape 3 — Activation
```bash
export CHATBOT_MODE=local
export CHATBOT_MODEL_PATH=./modele_ia
python manage.py runserver
```

---

## Amélioration : RAG + LLM combinés

Activer `CHATBOT_MODE=rag` avec un modèle fine-tuné disponible :
le système utilisera automatiquement le LLM pour générer une réponse
enrichie par le contexte documentaire récupéré.

---

## Structure des fichiers

```
gestion/
├── chatbot.py          ← Point d'entrée principal (3 modes)
├── views_chat.py       ← Vues Django REST chatbot
├── views_pages.py      ← Vue HTML page chatbot
└── templates/gestion/
    └── chatbot.html    ← Interface frontend complète

ia/
├── scripts/
│   ├── prepare_dataset.py   ← Préparation dataset JSONL
│   ├── finetune.py          ← Fine-tuning QLoRA
│   └── build_index.py       ← Construction index FAISS (RAG)
├── data/
│   ├── raw/                 ← Documents sources (PDF, TXT)
│   ├── dataset_train.jsonl  ← Dataset entraînement (généré)
│   └── dataset_eval.jsonl   ← Dataset évaluation (généré)
└── index/
    ├── index.faiss          ← Index vectoriel (généré)
    └── chunks.json          ← Textes indexés (généré)
```

---

## Évaluation du modèle

Métriques suivies après fine-tuning :

| Métrique | Description |
|----------|-------------|
| BLEU-4 | Similarité n-grammes avec références |
| ROUGE-L | Rappel sur séquences communes |
| Évaluation humaine | Pertinence, précision technique, fluidité |

Lancez l'évaluation :
```bash
# À venir : ia/scripts/evaluate.py
```

---

## Format du dataset (Alpaca)

```jsonl
{"text": "### Instruction:\nComment mettre en station une station totale ?\n\n### Réponse:\nPour mettre en station..."}
```
