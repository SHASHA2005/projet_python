"""
chatbot.py
==========
Module chatbot SyGMAT — trois modes de fonctionnement :

  CHATBOT_MODE=stub    → Réponses prédéfinies par mots-clés (défaut, zéro dépendance)
  CHATBOT_MODE=rag     → Recherche dans un index de documents (FAISS + sentence-transformers)
  CHATBOT_MODE=local   → Inférence directe sur un LLM fine-tuné (Mistral/LLaMA via HuggingFace)

Variables d'environnement :
  CHATBOT_MODE         stub | rag | local
  CHATBOT_MODEL_PATH   chemin vers le modèle fine-tuné  (défaut : ./modele_ia)
  CHATBOT_INDEX_PATH   chemin vers l'index FAISS        (défaut : ./ia/index)
"""

from __future__ import annotations

import os
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────────────────────────────────────
# Configuration
# ──────────────────────────────────────────────────────────────────────────────

CHATBOT_MODE   = os.getenv("CHATBOT_MODE", "stub")
MODEL_PATH     = os.getenv("CHATBOT_MODEL_PATH", "./modele_ia")
INDEX_PATH     = os.getenv("CHATBOT_INDEX_PATH", "./ia/index")

# ──────────────────────────────────────────────────────────────────────────────
# Singletons (chargés une seule fois au besoin)
# ──────────────────────────────────────────────────────────────────────────────

_pipeline  = None   # HuggingFace pipeline (mode local)
_retriever = None   # RAGRetriever (mode rag)


# ──────────────────────────────────────────────────────────────────────────────
# API publique
# ──────────────────────────────────────────────────────────────────────────────

def get_chatbot_response(user_message: str, history: list | None = None) -> str:
    """
    Point d'entrée principal.
    Retourne la réponse du chatbot selon CHATBOT_MODE.
    """
    history = history or []

    if CHATBOT_MODE == "local":
        return _response_local(user_message, history)

    if CHATBOT_MODE == "rag":
        return _response_rag(user_message, history)

    return _response_stub(user_message)


# ──────────────────────────────────────────────────────────────────────────────
# MODE STUB — réponses par mots-clés (aucune dépendance IA)
# ──────────────────────────────────────────────────────────────────────────────

# Base de connaissances structurée : chaque entrée = (mots-clés, réponse)
_KB: list[tuple[list[str], str]] = [

    # ── Stations totales ──────────────────────────────────────────────────────
    (["station totale", "total station", "mise en station", "stationner"],
     """📍 **Mise en station d'une station totale**

1. **Installer le trépied** sur sol stable, pieds bien ancrés.
2. **Poser l'instrument** sur la platine et serrer la vis centrale.
3. **Centrage grossier** — déplacer les pieds du trépied pour centrer la bulle sphérique.
4. **Nivellement fin** — ajuster les vis calantes pour centrer la nivelle torique.
5. **Centrage précis** — utiliser le plomb optique/laser pour centrer sur le point.
6. **Répéter** nivellement + centrage jusqu'à tolérance < 1 mm.
7. **Allumer** et vérifier la compensation électronique de l'axe vertical.

⚠️ Toujours vérifier la nivelle après chaque déplacement de trépied."""),

    (["orienter", "orientation", "point de référence", "calage", "azimut"],
     """🧭 **Orientation d'une station totale**

1. Visez un point de référence connu (borne, cible, autre station).
2. Entrez les coordonnées du point visé dans l'instrument.
3. Initialisez la direction horizontale (Hz = 0 ou azimut connu).
4. Effectuez un **retournement de lunette** (face 1 → face 2) pour détecter les erreurs d'axe.
5. Calculez la correction si écart > tolérance instrumentale.

💡 Utilisez au minimum **2 points d'orientation** pour contrôler."""),

    (["collimation", "erreur", "calibration station", "vérification"],
     """🔧 **Calibration et vérification d'une station totale**

- **Erreur de collimation (c)** : viser cible en F1 et F2, c = (Hz_F1 − Hz_F2 ± 200g) / 2
- **Erreur d'inclinaison (i)** : correction automatique si compensateur actif
- **Index vertical** : viser cible en F1 et F2, corriger si écart > 30″
- **Distance** : comparer avec une base étalonnée ; tolérance ≈ 2 mm + 2 ppm

Refaire la calibration tous les 6 mois ou après choc."""),

    # ── GNSS / GPS ────────────────────────────────────────────────────────────
    (["gnss", "gps", "récepteur", "antenne", "satellite"],
     """🛰️ **Procédure d'utilisation d'un récepteur GNSS**

1. **Installer l'antenne** en zone dégagée (masque d'horizon < 15°).
2. **Connexion** : relier l'antenne au récepteur ou vérifier le module intégré.
3. **Paramétrage** : système de coordonnées (RGF93/Lambert-93 ou local), intervalle d'enregistrement.
4. **Attendre la fixation** : statut FIXED requis (≥ 5 satellites, PDOP < 3).
5. **Mesure** : méthode statique (≥ 20 min) ou cinématique RTK selon précision requise.
6. **Exporter** les données (.RINEX ou format propriétaire).

🎯 Précision attendue : RTK → 1–3 cm | Statique post-traitement → 5–10 mm."""),

    (["pdop", "hdop", "gdop", "dilution", "dop"],
     """📡 **Indices DOP (Dilution of Precision)**

| DOP | Qualité |
|-----|---------|
| < 1 | Idéal |
| 1–2 | Excellent |
| 2–5 | Bon (suffisant pour topographie) |
| 5–10 | Modéré — résultats à contrôler |
| > 10 | Médiocre — éviter les mesures |

**PDOP** (Position) = indicateur global — viser **PDOP < 3** pour la topographie de précision."""),

    (["rtk", "temps réel", "corrections différentielles", "base station"],
     """📶 **RTK (Real-Time Kinematic)**

- Nécessite une **station de base** (fixe, coordonnées connues) et un **rover** (mobile).
- Les corrections différentielles sont transmises via radio UHF ou réseau NTRIP.
- **Initialisation** : attendre le statut FIXED (30 s à 2 min selon signal).
- **Précision** : 1–3 cm en planimétrie, 2–4 cm en altimétrie.
- **Contrôle** : mesurer 2 fois un point connu → tolérance < 3 cm."""),

    # ── Nivellement ───────────────────────────────────────────────────────────
    (["nivellement", "niveau", "mire", "altimétrie"],
     """📏 **Nivellement géométrique**

1. Installer le niveau (bulle centrée, compensateur actif).
2. Visée **arrière** sur la mire (point connu) → lecture AR.
3. Visée **avant** sur la mire (point à déterminer) → lecture AV.
4. **Dénivelée** : Δh = AR − AV
5. **Fermeture** : tolérance = ±10 mm × √(nombre de stations)

📌 Toujours égaliser les distances avant/arrière pour annuler l'erreur de courbure-réfraction."""),

    # ── Télémètre / Distancemètre ─────────────────────────────────────────────
    (["télémètre", "distancemètre", "disto", "mesure de distance"],
     """📐 **Utilisation d'un télémètre laser**

1. **Vérification** : batterie chargée, lentille propre.
2. **Ciblage** : pointer le faisceau sur une surface réfléchissante (cible, mur mat).
3. **Mesure** : maintenir stable pendant l'émission (0,5–2 s).
4. **Répéter** 3 fois et prendre la médiane.
5. **Corrections** : température, pression atmosphérique si distance > 200 m.

Précision typique : ±1–2 mm sur courte portée, ±3–5 mm sur 100 m."""),

    # ── Emprunt ───────────────────────────────────────────────────────────────
    (["emprunt", "réserver", "demande", "emprunter", "prêt"],
     """📋 **Procédure d'emprunt de matériel**

1. **Connexion** à votre compte SyGMAT (email universitaire + mot de passe).
2. **Catalogue** → sélectionnez le matériel souhaité (filtrer par état = Disponible).
3. **Formulaire** → renseignez :
   - Date de début / fin d'utilisation
   - Motif (TP, projet, mémoire…)
   - Emplacement GPS sur la carte interactive
4. **Soumettre** — la demande passe en statut *En attente*.
5. **Notification** par email lors de la validation par le technicien.
6. **Restitution** → signalez le retour via l'application et indiquez l'état du matériel.

⚠️ Toute restitution en retard déclenche une alerte automatique."""),

    (["restitution", "retour", "rendre", "restituer"],
     """🔄 **Procédure de restitution**

1. Accédez à **Mes demandes** → demande en cours.
2. Cliquez **Restituer**.
3. Indiquez l'état du matériel : *Bon état* | *Abîmé* | *Perdu*.
4. Ajoutez des observations si nécessaire.
5. Confirmez — le matériel repasse en statut *Disponible*.

📌 En cas de dommage, un rapport de maintenance est créé automatiquement."""),

    (["statut", "suivi", "où en est", "état demande"],
     """📊 **Statuts d'une demande d'emprunt**

| Statut | Signification |
|--------|---------------|
| ⏳ En attente | Soumise, pas encore traitée |
| ✅ Approuvée | Validée, matériel réservé |
| ❌ Refusée | Refusée (voir commentaire) |
| 🔄 En cours | Matériel sorti |
| ✔️ Restituée | Matériel rendu |
| 🚨 En retard | Dépassement de la date de fin |"""),

    # ── Maintenance ───────────────────────────────────────────────────────────
    (["maintenance", "panne", "réparation", "signaler", "défaut"],
     """🔧 **Signaler une panne ou un problème**

1. Accédez à la **fiche matériel** concerné.
2. Cliquez **Signaler une panne**.
3. Choisissez le type : *Panne* | *Révision* | *Calibration* | *Autre*.
4. Décrivez le problème précisément.
5. Soumettez — le technicien est notifié et prend en charge.

Suivi disponible dans l'onglet **Maintenances** (admin/technicien uniquement)."""),

    # ── Général ───────────────────────────────────────────────────────────────
    (["bonjour", "salut", "hello", "bonsoir"],
     """👋 Bonjour ! Je suis l'assistant SyGMAT.

Je peux vous aider sur :
- 📍 Utilisation du matériel topographique (station totale, GNSS, niveau, télémètre)
- 📋 Procédures d'emprunt et de restitution
- 🔧 Signalement de pannes et suivi maintenance

Posez-moi votre question !"""),

    (["aide", "help", "que sais-tu", "que peux-tu", "fonctionnalités"],
     """ℹ️ **Aide — Assistant SyGMAT**

Je suis spécialisé dans :

**Matériel topographique**
- Station totale : mise en station, orientation, calibration
- GNSS/GPS : procédures, RTK, indices DOP
- Niveau de chantier : nivellement géométrique
- Télémètre : utilisation et précisions

**Gestion des emprunts**
- Demande, suivi, restitution
- Signalement de pannes

Tapez votre question directement — je ferai de mon mieux !"""),
]


def _response_stub(message: str) -> str:
    """Recherche par mots-clés dans la base de connaissances."""
    msg = message.lower().strip()

    # Cherche la première entrée qui matche
    for keywords, response in _KB:
        if any(kw in msg for kw in keywords):
            return response

    # Réponse par défaut
    return (
        "🤔 Je n'ai pas trouvé de réponse précise à votre question.\n\n"
        "Essayez des termes comme : *station totale*, *GNSS*, *emprunt*, "
        "*restitution*, *maintenance*, *nivellement*, *télémètre*.\n\n"
        "Ou contactez un technicien de l'UFR si la question est urgente."
    )


# ──────────────────────────────────────────────────────────────────────────────
# MODE RAG — Retrieval-Augmented Generation
# ──────────────────────────────────────────────────────────────────────────────

class RAGRetriever:
    """
    Recherche sémantique dans les documents indexés (manuels, fiches techniques).
    Nécessite : sentence-transformers, faiss-cpu, numpy
    """

    def __init__(self, index_path: str):
        import faiss
        import numpy as np
        import json

        self.index_path = Path(index_path)
        self.np = np

        # Charger l'index FAISS
        self.index = faiss.read_index(str(self.index_path / "index.faiss"))

        # Charger les chunks (textes + métadonnées)
        with open(self.index_path / "chunks.json", encoding="utf-8") as f:
            self.chunks: list[dict] = json.load(f)

        # Charger le modèle d'encodage
        from sentence_transformers import SentenceTransformer
        self.encoder = SentenceTransformer("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")

        logger.info(f"RAG chargé : {len(self.chunks)} chunks, index FAISS shape={self.index.ntotal}")

    def retrieve(self, query: str, k: int = 3) -> list[dict]:
        """Retourne les k chunks les plus pertinents."""
        vec = self.encoder.encode([query], convert_to_numpy=True).astype("float32")
        distances, indices = self.index.search(vec, k)
        results = []
        for dist, idx in zip(distances[0], indices[0]):
            if idx < len(self.chunks):
                chunk = dict(self.chunks[idx])
                chunk["score"] = float(dist)
                results.append(chunk)
        return results


def _load_retriever() -> Optional[RAGRetriever]:
    global _retriever
    if _retriever is not None:
        return _retriever
    try:
        _retriever = RAGRetriever(INDEX_PATH)
    except Exception as e:
        logger.error(f"Erreur chargement RAG : {e}")
        _retriever = None
    return _retriever


def _response_rag(message: str, history: list) -> str:
    """Réponse augmentée par récupération de documents."""
    retriever = _load_retriever()

    if retriever is None:
        logger.warning("RAG non disponible — fallback stub")
        return _response_stub(message)

    try:
        docs = retriever.retrieve(message, k=3)
        if not docs:
            return _response_stub(message)

        # Construire le contexte à partir des chunks récupérés
        context_parts = []
        for i, doc in enumerate(docs, 1):
            source = doc.get("source", "Manuel")
            text   = doc.get("text", "")
            context_parts.append(f"[Source {i} — {source}]\n{text}")

        context = "\n\n".join(context_parts)

        # Si un LLM est disponible, l'utiliser avec le contexte
        pipe = _load_pipeline()
        if pipe:
            return _generate_with_context(pipe, message, context, history)

        # Sinon, formater la réponse à partir des documents bruts
        return _format_rag_response(message, docs)

    except Exception as e:
        logger.error(f"Erreur RAG : {e}")
        return _response_stub(message)


def _format_rag_response(query: str, docs: list[dict]) -> str:
    """Formate les résultats RAG sans LLM (mode RAG pur)."""
    lines = [f"📚 Voici ce que j'ai trouvé pour **\"{query}\"** :\n"]
    for i, doc in enumerate(docs, 1):
        source = doc.get("source", "Document")
        text   = doc.get("text", "").strip()[:600]
        lines.append(f"**{i}. {source}**\n{text}…\n")
    lines.append("\n💡 Pour plus de détails, consultez les manuels disponibles à l'UFR.")
    return "\n".join(lines)


# ──────────────────────────────────────────────────────────────────────────────
# MODE LOCAL — inférence LLM fine-tuné
# ──────────────────────────────────────────────────────────────────────────────

def _load_pipeline():
    """Charge le pipeline HuggingFace (singleton)."""
    global _pipeline

    if _pipeline is not None:
        return _pipeline

    model_dir = Path(MODEL_PATH)
    if not model_dir.exists():
        logger.warning(f"Modèle introuvable : {MODEL_PATH}")
        return None

    try:
        from transformers import AutoTokenizer, AutoModelForCausalLM, pipeline
        import torch

        logger.info(f"Chargement du modèle depuis {MODEL_PATH}…")

        tokenizer = AutoTokenizer.from_pretrained(MODEL_PATH, use_fast=True)

        # Ajout du token de padding si absent
        if tokenizer.pad_token is None:
            tokenizer.pad_token = tokenizer.eos_token

        # Chargement en 4-bit si bitsandbytes disponible (QLoRA)
        try:
            from transformers import BitsAndBytesConfig
            bnb_config = BitsAndBytesConfig(
                load_in_4bit=True,
                bnb_4bit_compute_dtype=torch.float16,
                bnb_4bit_quant_type="nf4",
            )
            model = AutoModelForCausalLM.from_pretrained(
                MODEL_PATH,
                quantization_config=bnb_config,
                device_map="auto",
            )
            logger.info("Modèle chargé en 4-bit (QLoRA)")
        except Exception:
            model = AutoModelForCausalLM.from_pretrained(
                MODEL_PATH,
                device_map="auto",
                torch_dtype=torch.float16,
            )
            logger.info("Modèle chargé en float16")

        _pipeline = pipeline(
            "text-generation",
            model=model,
            tokenizer=tokenizer,
            max_new_tokens=512,
            temperature=0.7,
            top_p=0.9,
            repetition_penalty=1.15,
            do_sample=True,
        )
        logger.info("Pipeline prêt.")

    except Exception as e:
        logger.error(f"Erreur chargement modèle : {e}")
        _pipeline = None

    return _pipeline


def _build_prompt(message: str, context: str, history: list) -> str:
    """Construit le prompt au format instruction/réponse."""
    system = (
        "Tu es un assistant expert en topographie et géodésie de l'UFR Sciences de l'Ingénieur. "
        "Tu réponds en français, de façon précise et pratique, aux questions sur le matériel "
        "(stations totales, récepteurs GNSS, niveaux, télémètres) et les procédures d'emprunt. "
        "Si tu ne sais pas, dis-le honnêtement."
    )

    # Historique (4 derniers tours max)
    hist_text = ""
    for msg in history[-8:]:
        role    = "Utilisateur" if msg.get("role") == "user" else "Assistant"
        content = msg.get("content", "")
        hist_text += f"{role}: {content}\n"

    ctx_text = f"\nContexte documentaire:\n{context}\n" if context.strip() else ""

    prompt = (
        f"### Système:\n{system}\n"
        f"{ctx_text}"
        f"### Historique:\n{hist_text}"
        f"### Question:\n{message}\n\n"
        f"### Réponse:\n"
    )
    return prompt


def _generate_with_context(pipe, message: str, context: str, history: list) -> str:
    """Génération avec un contexte RAG."""
    prompt = _build_prompt(message, context, history)
    try:
        result = pipe(prompt, max_new_tokens=512)[0]["generated_text"]
        if "### Réponse:" in result:
            return result.split("### Réponse:")[-1].strip()
        return result.strip()
    except Exception as e:
        logger.error(f"Erreur génération : {e}")
        return _response_stub(message)


def _response_local(message: str, history: list) -> str:
    """Réponse par inférence directe sur le LLM fine-tuné."""
    pipe = _load_pipeline()
    if pipe is None:
        logger.warning("Pipeline non disponible — fallback stub")
        return _response_stub(message)

    prompt = _build_prompt(message, "", history)

    try:
        result = pipe(prompt)[0]["generated_text"]
        if "### Réponse:" in result:
            return result.split("### Réponse:")[-1].strip()
        return result.strip()
    except Exception as e:
        logger.error(f"Erreur inférence : {e}")
        return _response_stub(message)
