from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone
from rest_framework import viewsets, permissions, status, generics
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import (
    Utilisateur, Categorie, Materiel, Demande,
    Restitution, Maintenance, ConversationChat,
)
from .serializers import (
    UtilisateurSerializer, RegisterSerializer,
    CategorieSerializer, MaterielSerializer,
    DemandeReadSerializer, DemandeCreateSerializer,
    ValidationDemandeSerializer,
    RestitutionSerializer, MaintenanceSerializer,
    MessageSerializer, ConversationChatSerializer,
)
from .permissions import IsAdminOrTechnicien
from .chatbot import get_chatbot_response


# ─────────────────────────────
# PAGE D'ACCUEIL (HTML)
# ─────────────────────────────

def home_view(request):
    return render(request, 'gestion/home.html')


# ─────────────────────────────
# AUTH
# ─────────────────────────────

class RegisterView(generics.CreateAPIView):
    queryset = Utilisateur.objects.all()
    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]


class ProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = UtilisateurSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user


# ─────────────────────────────
# CATEGORIE
# ─────────────────────────────

class CategorieViewSet(viewsets.ModelViewSet):
    queryset = Categorie.objects.all()
    serializer_class = CategorieSerializer

    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [IsAdminOrTechnicien()]
        return [permissions.IsAuthenticated()]


# ─────────────────────────────
# MATERIEL
# ─────────────────────────────

class MaterielViewSet(viewsets.ModelViewSet):
    queryset = Materiel.objects.filter(actif=True).select_related('categorie')
    serializer_class = MaterielSerializer

    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [IsAdminOrTechnicien()]
        return [permissions.IsAuthenticated()]

    @action(detail=False, methods=['get'])
    def disponibles(self, request):
        qs = self.queryset.filter(etat='disponible')
        serializer = self.get_serializer(qs, many=True)
        return Response(serializer.data)


# ─────────────────────────────
# DEMANDE
# ─────────────────────────────

class DemandeViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if user.role in ['administrateur', 'technicien']:
            return Demande.objects.all().select_related(
                'utilisateur', 'emplacement'
            ).prefetch_related('lignes')
        return Demande.objects.filter(utilisateur=user).select_related(
            'emplacement'
        ).prefetch_related('lignes')

    def get_serializer_class(self):
        if self.action == 'create':
            return DemandeCreateSerializer
        return DemandeReadSerializer

    def perform_create(self, serializer):
        serializer.save(utilisateur=self.request.user)

    @action(detail=True, methods=['post'], permission_classes=[IsAdminOrTechnicien])
    def valider(self, request, pk=None):
        demande = self.get_object()
        serializer = ValidationDemandeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        demande.statut = serializer.validated_data['statut']
        demande.commentaire_validation = serializer.validated_data.get('commentaire', '')
        demande.validateur = request.user
        demande.date_validation = timezone.now()
        demande.save()

        return Response({'detail': f"Demande {demande.statut}."})

    @action(detail=True, methods=['post'])
    def restituer(self, request, pk=None):
        demande = self.get_object()

        if (
            demande.utilisateur != request.user
            and request.user.role not in ['administrateur', 'technicien']
        ):
            return Response({'detail': 'Non autorisé.'}, status=status.HTTP_403_FORBIDDEN)

        serializer = RestitutionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(demande=demande)

        demande.statut = 'restituee'
        demande.save()

        for ligne in demande.lignes.all():
            ligne.materiel.etat = 'disponible'
            ligne.materiel.save()

        return Response({'detail': 'Restitution enregistrée.'})


# ─────────────────────────────
# MAINTENANCE
# ─────────────────────────────

class MaintenanceViewSet(viewsets.ModelViewSet):
    queryset = Maintenance.objects.select_related('materiel')
    serializer_class = MaintenanceSerializer
    permission_classes = [IsAdminOrTechnicien]

    @action(detail=True, methods=['post'])
    def resoudre(self, request, pk=None):
        maintenance = self.get_object()
        maintenance.statut = 'resolu'
        maintenance.date_resolution = timezone.now()
        maintenance.save()

        maintenance.materiel.etat = 'disponible'
        maintenance.materiel.save()

        return Response({'detail': 'Maintenance résolue.'})


# ─────────────────────────────
# DASHBOARD
# ─────────────────────────────

class DashboardView(APIView):
    permission_classes = [IsAdminOrTechnicien]

    def get(self, request):
        data = {
            'materiels': {
                'total': Materiel.objects.filter(actif=True).count(),
                'disponibles': Materiel.objects.filter(etat='disponible').count(),
                'empruntes': Materiel.objects.filter(etat='emprunte').count(),
                'maintenance': Materiel.objects.filter(etat='maintenance').count(),
            },
            'demandes': {
                'en_attente': Demande.objects.filter(statut='en_attente').count(),
                'en_cours': Demande.objects.filter(statut='en_cours').count(),
                'en_retard': Demande.objects.filter(statut='en_retard').count(),
            },
            'maintenances_ouvertes': Maintenance.objects.exclude(statut='resolu').count(),
        }
        return Response(data)


# ─────────────────────────────
# CHATBOT
# ─────────────────────────────

class ChatbotView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = MessageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user_message = serializer.validated_data['content']

        conversation, _ = ConversationChat.objects.get_or_create(
            utilisateur=request.user,
            defaults={'messages': []}
        )

        conversation.messages.append({
            'role': 'user',
            'content': user_message,
            'timestamp': timezone.now().isoformat(),
        })

        response_text = get_chatbot_response(user_message, conversation.messages)

        conversation.messages.append({
            'role': 'assistant',
            'content': response_text,
            'timestamp': timezone.now().isoformat(),
        })

        conversation.save()

        return Response({'response': response_text})


class HistoriqueConversationView(generics.ListAPIView):
    serializer_class = ConversationChatSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return ConversationChat.objects.filter(utilisateur=self.request.user)
