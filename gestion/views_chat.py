import os
import json
from django.utils import timezone
from rest_framework import permissions, status, generics
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import ConversationChat
from .serializers import MessageSerializer, ConversationChatSerializer

import urllib.request
import urllib.error


def call_claude_api(user_message: str, history: list) -> str:
    """Appelle l'API Claude Sonnet directement depuis Django."""

    ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

    SYSTEM = (
        "Tu es l'assistant IA de SyGMAT, le système de gestion de matériel topographique "
        "de l'UFR Sciences de l'Ingénieur. Tu es expert en topographie et géodésie. "
        "Tu réponds en français, de façon précise et pratique. "
        "Domaines : stations totales, GNSS/GPS, RTK, PDOP, nivellement géométrique, "
        "télémètres laser, procédures d'emprunt SyGMAT, maintenance du matériel. "
        "Sois détaillé, utilise des listes et des émojis pour structurer tes réponses."
    )

    # Construire l'historique (10 derniers messages)
    messages = []
    for msg in history[-10:]:
        role = "user" if msg.get("role") == "user" else "assistant"
        content = msg.get("content", "")
        if content:
            messages.append({"role": role, "content": content})

    # Ajouter le message actuel
    messages.append({"role": "user", "content": user_message})

    payload = json.dumps({
        "model": "claude-sonnet-4-20250514",
        "max_tokens": 1000,
        "system": SYSTEM,
        "messages": messages,
    }).encode("utf-8")

    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "x-api-key": ANTHROPIC_API_KEY,
            "anthropic-version": "2023-06-01",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data["content"][0]["text"]
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8")
        # Fallback si pas de clé API : utiliser le mode stub
        if e.code == 401:
            from .chatbot import get_chatbot_response
            return get_chatbot_response(user_message, history)
        return f"Erreur API ({e.code}): {body[:200]}"
    except Exception as e:
        # Fallback sur le stub en cas d'erreur réseau
        from .chatbot import get_chatbot_response
        return get_chatbot_response(user_message, history)


class ChatbotView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = MessageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user_message = serializer.validated_data["content"].strip()
        if not user_message:
            return Response(
                {"detail": "Le message ne peut pas être vide."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Récupérer ou créer la conversation du jour
        today = timezone.now().date()
        conversation = (
            ConversationChat.objects
            .filter(utilisateur=request.user, date__date=today)
            .order_by("-date")
            .first()
        )
        if conversation is None:
            conversation = ConversationChat.objects.create(
                utilisateur=request.user,
                messages=[],
            )

        # Ajouter le message utilisateur
        conversation.messages.append({
            "role": "user",
            "content": user_message,
            "timestamp": timezone.now().isoformat(),
        })

        # Obtenir la réponse via Claude
        response_text = call_claude_api(user_message, conversation.messages)

        # Sauvegarder la réponse
        conversation.messages.append({
            "role": "assistant",
            "content": response_text,
            "timestamp": timezone.now().isoformat(),
        })
        conversation.save()

        return Response({
            "response": response_text,
            "mode": "claude" if os.getenv("ANTHROPIC_API_KEY") else "stub",
        })


class HistoriqueConversationView(generics.ListAPIView):
    serializer_class = ConversationChatSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return ConversationChat.objects.filter(
            utilisateur=self.request.user
        ).order_by("-date")


class ClearConversationView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def delete(self, request):
        count, _ = ConversationChat.objects.filter(
            utilisateur=request.user
        ).delete()
        return Response({"detail": f"{count} conversation(s) supprimée(s)."})