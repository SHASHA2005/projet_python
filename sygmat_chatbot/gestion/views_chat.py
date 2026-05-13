"""
Vues chatbot supplémentaires à intégrer dans gestion/views.py
"""

from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import generics

from .models import ConversationChat
from .serializers import MessageSerializer, ConversationChatSerializer
from .chatbot import get_chatbot_response


class ChatbotView(APIView):
    """
    POST /api/v1/chat/
    Corps : { "content": "votre question" }
    Retour : { "response": "...", "mode": "stub|rag|local" }
    """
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

        # Obtenir la réponse
        response_text = get_chatbot_response(user_message, conversation.messages)

        # Ajouter la réponse
        conversation.messages.append({
            "role": "assistant",
            "content": response_text,
            "timestamp": timezone.now().isoformat(),
        })
        conversation.save()

        import os
        return Response({
            "response": response_text,
            "mode": os.getenv("CHATBOT_MODE", "stub"),
        })


class HistoriqueConversationView(generics.ListAPIView):
    """
    GET /api/v1/chat/historique/
    Retourne toutes les conversations de l'utilisateur connecté.
    """
    serializer_class = ConversationChatSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return ConversationChat.objects.filter(
            utilisateur=self.request.user
        ).order_by("-date")


class ClearConversationView(APIView):
    """
    DELETE /api/v1/chat/clear/
    Supprime toutes les conversations de l'utilisateur connecté.
    """
    permission_classes = [permissions.IsAuthenticated]

    def delete(self, request):
        count, _ = ConversationChat.objects.filter(
            utilisateur=request.user
        ).delete()
        return Response({"detail": f"{count} conversation(s) supprimée(s)."})
