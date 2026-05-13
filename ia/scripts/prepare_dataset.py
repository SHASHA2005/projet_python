#!/usr/bin/env python3
"""
ia/scripts/prepare_dataset.py
==============================
Prépare le dataset de fine-tuning au format instruction/réponse (JSONL).

Sources acceptées :
  - PDF  (manuels Leica, Trimble, Topcon, polycopiés UFR)
  - TXT  (FAQ, retours terrain)
  - JSON (paires question-réponse déjà formatées)

Sortie :
  ia/data/dataset_train.jsonl
  ia/data/dataset_eval.jsonl

Usage :
  python ia/scripts/prepare_dataset.py --source ia/data/raw/ --output ia/data/
"""

from __future__ import annotations

import argparse
import json
import re
import random
from pathlib import Path


# ──────────────────────────────────────────────────────────────────────────────
# Extraction de texte
# ──────────────────────────────────────────────────────────────────────────────

def extract_pdf(path: Path) -> str:
    """Extrait le texte d'un PDF (nécessite pdfplumber)."""
    try:
        import pdfplumber
        text_parts = []
        with pdfplumber.open(path) as pdf:
            for page in pdf.pages:
                t = page.extract_text()
                if t:
                    text_parts.append(t)
        return "\n".join(text_parts)
    except ImportError:
        raise RuntimeError("pdfplumber requis : pip install pdfplumber")


def extract_txt(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def chunk_text(text: str, chunk_size: int = 400, overlap: int = 80) -> list[str]:
    """
    Découpe le texte en chunks de taille fixe avec chevauchement.
    Essaie de couper sur les fins de phrases.
    """
    sentences = re.split(r"(?<=[.!?])\s+", text)
    chunks, current, size = [], [], 0
    for sent in sentences:
        words = sent.split()
        if size + len(words) > chunk_size and current:
            chunks.append(" ".join(current))
            # conserver le chevauchement
            overlap_words = current[-overlap:] if len(current) > overlap else current
            current = list(overlap_words)
            size = len(current)
        current.extend(words)
        size += len(words)
    if current:
        chunks.append(" ".join(current))
    return chunks


# ──────────────────────────────────────────────────────────────────────────────
# Génération de paires Q/R synthétiques à partir de chunks
# ──────────────────────────────────────────────────────────────────────────────

# Templates de questions génériques pour les chunks documentaires
_QA_TEMPLATES = [
    ("Que décrit ce passage ?", "{chunk}"),
    ("Expliquez en détail : {chunk[:80]}…", "{chunk}"),
    ("Quelle est la procédure pour {topic} ?", "{chunk}"),
    ("Quels sont les points clés concernant {topic} ?", "{chunk}"),
    ("Résumez les informations suivantes :", "{chunk}"),
    ("Comment réaliser {topic} correctement ?", "{chunk}"),
]

# Exemples manuels de haute qualité (seed dataset)
SEED_PAIRS: list[dict] = [
    {
        "instruction": "Comment mettre en station une station totale Leica ?",
        "input": "",
        "output": (
            "Pour mettre en station une station totale Leica, suivez ces étapes :\n\n"
            "1. **Installation du trépied** : placez-le sur sol stable, pieds bien ancrés, "
            "plateau approximativement horizontal.\n"
            "2. **Pose de l'instrument** : fixez la station sur la platine, serrez la vis centrale.\n"
            "3. **Centrage grossier** : déplacez les pieds pour centrer la bulle sphérique.\n"
            "4. **Nivellement précis** : ajustez les trois vis calantes pour centrer la nivelle torique.\n"
            "5. **Centrage fin** : utilisez le plomb optique ou laser pour centrer sur le point au sol.\n"
            "6. **Itération** : répétez nivellement et centrage jusqu'à atteindre une tolérance < 1 mm.\n"
            "7. **Vérification** : allumez l'instrument et contrôlez le compensateur électronique.\n\n"
            "⚠️ Vérifiez toujours la nivelle après tout déplacement du trépied."
        ),
    },
    {
        "instruction": "Quelle est la signification du PDOP dans les mesures GNSS ?",
        "input": "",
        "output": (
            "Le PDOP (Position Dilution of Precision) est un indicateur de la géométrie des "
            "satellites GNSS visibles. Il mesure l'impact de la disposition des satellites sur "
            "la précision de la position calculée.\n\n"
            "Valeurs de référence :\n"
            "- PDOP < 1 : excellent\n"
            "- PDOP 1–2 : très bon\n"
            "- PDOP 2–5 : acceptable pour la topographie de précision\n"
            "- PDOP 5–10 : médiocre, résultats à contrôler\n"
            "- PDOP > 10 : mesures déconseillées\n\n"
            "Pour les travaux topographiques, visez toujours un PDOP < 3. "
            "Un PDOP élevé se produit généralement quand les satellites sont regroupés dans "
            "une même zone du ciel ou quand des obstacles masquent une partie de l'horizon."
        ),
    },
    {
        "instruction": "Comment réaliser un nivellement géométrique double ?",
        "input": "",
        "output": (
            "Le nivellement géométrique double (aller-retour) est une technique de contrôle "
            "permettant d'atteindre une haute précision altimétrique.\n\n"
            "Procédure :\n"
            "1. **Aller** : mesurez la dénivelée de A vers B.\n"
            "   - Dénivelée aller = Σ(lectures arrière) − Σ(lectures avant)\n"
            "2. **Retour** : recommencez de B vers A sans retourner les mires.\n"
            "   - Dénivelée retour = Σ(lectures arrière B→A) − Σ(lectures avant B→A)\n"
            "3. **Tolérance** de fermeture : |Δh_aller + Δh_retour| ≤ 3 mm × √(D en km)\n"
            "4. **Résultat** : Δh_définitif = (Δh_aller − Δh_retour) / 2\n\n"
            "Précautions :\n"
            "- Égaliser les distances avant/arrière (< 10 m d'écart)\n"
            "- Protéger le niveau du soleil direct\n"
            "- Attendre la stabilisation thermique le matin"
        ),
    },
    {
        "instruction": "Quelles précautions prendre pour le transport d'une station totale ?",
        "input": "",
        "output": (
            "Le transport d'une station totale demande des précautions spécifiques pour "
            "préserver la précision instrumentale :\n\n"
            "**Dans le véhicule :**\n"
            "- Toujours transporter dans la mallette d'origine, bien fermée\n"
            "- Poser la mallette à plat ou dans le sens préconisé par le fabricant\n"
            "- Utiliser de la mousse anti-vibration si terrain accidenté\n\n"
            "**À pied sur le terrain :**\n"
            "- Démonter l'instrument du trépied pour les déplacements > 50 m\n"
            "- Si transport sur trépied, maintenir l'instrument horizontal, lunette en position repos\n"
            "- Tenir le trépied par les pieds, instrument face à soi\n\n"
            "**Après transport :**\n"
            "- Vérifier la nivelle avant toute mesure\n"
            "- Contrôler l'erreur de collimation si choc ou vibration importante\n"
            "- Laisser l'instrument s'acclimater 15 min avant utilisation en conditions extrêmes"
        ),
    },
    {
        "instruction": "Comment créer une demande d'emprunt de matériel dans SyGMAT ?",
        "input": "",
        "output": (
            "Pour créer une demande d'emprunt dans SyGMAT :\n\n"
            "1. **Connectez-vous** avec votre email universitaire et votre mot de passe.\n"
            "2. Accédez au **Catalogue matériel** et filtrez par état = *Disponible*.\n"
            "3. Sélectionnez le ou les équipements souhaités et cliquez **Emprunter**.\n"
            "4. Remplissez le formulaire :\n"
            "   - Date de début et de fin\n"
            "   - Motif (TP terrain, projet de semestre, mémoire…)\n"
            "   - Emplacement d'utilisation : cliquez sur la carte pour placer le point GPS\n"
            "5. Cliquez **Soumettre la demande**.\n\n"
            "Votre demande passe en statut *En attente*. "
            "Vous recevrez une notification email lors de la validation par le technicien.\n\n"
            "⚠️ Soumettez votre demande **au moins 48h avant** la date souhaitée."
        ),
    },
    {
        "instruction": "Qu'est-ce que la méthode RTK et quand l'utiliser ?",
        "input": "",
        "output": (
            "Le RTK (Real-Time Kinematic) est une technique de positionnement GNSS "
            "différentiel en temps réel.\n\n"
            "**Principe :**\n"
            "Une station de base fixe (coordonnées connues) envoie des corrections "
            "en temps réel au rover via radio UHF ou réseau NTRIP/internet. "
            "Le rover calcule sa position corrigée en temps réel.\n\n"
            "**Précision :** 1–3 cm en planimétrie, 2–4 cm en altimétrie.\n\n"
            "**Quand l'utiliser :**\n"
            "- Levés topographiques nécessitant une précision centimétrique\n"
            "- Implantation de points (bornes, axes de route, bâtiments)\n"
            "- Suivi de travaux en temps réel\n\n"
            "**Conditions requises :**\n"
            "- Ciel dégagé (masque < 15°), PDOP < 3\n"
            "- Statut FIXED requis avant de mesurer\n"
            "- Base dans un rayon de 10–15 km du rover (radio) ou connexion NTRIP\n\n"
            "**Alternative :** Si le statut FIXED n'est pas atteint en 5 min, "
            "changez d'emplacement ou utilisez le post-traitement statique."
        ),
    },
]


# ──────────────────────────────────────────────────────────────────────────────
# Construction du dataset
# ──────────────────────────────────────────────────────────────────────────────

def build_dataset(source_dir: Path, output_dir: Path, eval_ratio: float = 0.1) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    all_pairs: list[dict] = list(SEED_PAIRS)  # commencer par les exemples manuels

    # Parcourir les fichiers sources
    for f in sorted(source_dir.rglob("*")):
        if f.suffix.lower() == ".pdf":
            print(f"  [PDF] {f.name}")
            try:
                text = extract_pdf(f)
                chunks = chunk_text(text)
                for chunk in chunks:
                    if len(chunk.strip()) > 80:
                        all_pairs.append({
                            "instruction": "Expliquez ou résumez le passage suivant sur le matériel topographique.",
                            "input": chunk.strip(),
                            "output": chunk.strip(),  # à remplacer par vraie génération
                        })
            except Exception as e:
                print(f"    ⚠ Erreur : {e}")

        elif f.suffix.lower() in (".txt", ".md"):
            print(f"  [TXT] {f.name}")
            text   = extract_txt(f)
            chunks = chunk_text(text)
            for chunk in chunks:
                if len(chunk.strip()) > 80:
                    all_pairs.append({
                        "instruction": "Répondez à la question ou expliquez le contenu suivant.",
                        "input": chunk.strip(),
                        "output": chunk.strip(),
                    })

        elif f.suffix.lower() == ".json":
            print(f"  [JSON] {f.name}")
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
                if isinstance(data, list):
                    all_pairs.extend(data)
            except Exception as e:
                print(f"    ⚠ Erreur JSON : {e}")

    # Mélanger et séparer train/eval
    random.seed(42)
    random.shuffle(all_pairs)
    n_eval  = max(1, int(len(all_pairs) * eval_ratio))
    n_train = len(all_pairs) - n_eval

    # Formater en prompt complet (format Alpaca)
    def format_pair(p: dict) -> dict:
        inp = p.get("input", "").strip()
        prompt = (
            f"### Instruction:\n{p['instruction']}\n"
            + (f"### Entrée:\n{inp}\n" if inp else "")
            + f"\n### Réponse:\n{p['output']}"
        )
        return {"text": prompt}

    train_path = output_dir / "dataset_train.jsonl"
    eval_path  = output_dir / "dataset_eval.jsonl"

    with open(train_path, "w", encoding="utf-8") as f:
        for p in all_pairs[:n_train]:
            f.write(json.dumps(format_pair(p), ensure_ascii=False) + "\n")

    with open(eval_path, "w", encoding="utf-8") as f:
        for p in all_pairs[n_train:]:
            f.write(json.dumps(format_pair(p), ensure_ascii=False) + "\n")

    print(f"\n✅ Dataset généré :")
    print(f"   Train : {n_train} exemples → {train_path}")
    print(f"   Eval  : {n_eval}  exemples → {eval_path}")


# ──────────────────────────────────────────────────────────────────────────────
# Point d'entrée
# ──────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Prépare le dataset SyGMAT pour le fine-tuning")
    parser.add_argument("--source",  default="ia/data/raw",  help="Dossier des documents sources")
    parser.add_argument("--output",  default="ia/data",      help="Dossier de sortie (JSONL)")
    parser.add_argument("--eval",    type=float, default=0.1, help="Fraction de données pour l'évaluation")
    args = parser.parse_args()

    print("🔧 Préparation du dataset SyGMAT…")
    build_dataset(Path(args.source), Path(args.output), args.eval)
