# ============================================================
# INSTRUCTIONS D'INTÉGRATION — SyGMAT
# ============================================================

# ── 1. ENDPOINT chat/clear/ ──────────────────────────────────
# Dans gestion/views.py, AJOUTER cette classe :

class ChatClearView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def delete(self, request):
        ConversationChat.objects.filter(utilisateur=request.user).delete()
        return Response({'detail': 'Conversation effacée.'}, status=204)


# ── 2. URLS ──────────────────────────────────────────────────
# Dans gestion/urls.py, ajouter dans urlpatterns :

#   path('chat/clear/', ChatClearView.as_view(), name='chat-clear'),

# Exemple de gestion/urls.py COMPLET si vous n'avez pas le fichier :
"""
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from . import views

router = DefaultRouter()
router.register('categories',  views.CategorieViewSet,    basename='categorie')
router.register('materiels',   views.MaterielViewSet,     basename='materiel')
router.register('demandes',    views.DemandeViewSet,      basename='demande')
router.register('maintenances',views.MaintenanceViewSet,  basename='maintenance')

urlpatterns = [
    # Auth JWT
    path('auth/token/',          TokenObtainPairView.as_view(),  name='token_obtain'),
    path('auth/token/refresh/',  TokenRefreshView.as_view(),     name='token_refresh'),
    path('auth/register/',       views.RegisterView.as_view(),   name='register'),
    path('auth/profile/',        views.ProfileView.as_view(),    name='profile'),

    # Chatbot
    path('chat/',                views.ChatbotView.as_view(),         name='chat'),
    path('chat/clear/',          views.ChatClearView.as_view(),       name='chat-clear'),
    path('chat/historique/',     views.HistoriqueConversationView.as_view(), name='chat-history'),

    # Dashboard admin
    path('dashboard/',           views.DashboardView.as_view(),       name='dashboard'),

    # Utilisateurs (pour la section admin)
    path('utilisateurs/',        views.UtilisateursListView.as_view(),name='utilisateurs'),

    # ViewSets
    path('', include(router.urls)),
]
"""

# Exemple de monprojet/urls.py COMPLET :
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from gestion.views import home_view

urlpatterns = [
    path('admin/', admin.site.urls),
    path('',       home_view,  name='home'),
    path('catalogue/', ...,    name='catalogue'),   # voir point 3
    path('demande/',   ...,    name='demande'),
    path('dashboard/', ...,    name='dashboard'),
    path('chatbot/',   ...,    name='chatbot'),
    path('api/v1/', include('gestion.urls')),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
"""

# ── 3. TEMPLATES ─────────────────────────────────────────────
# Copier les 3 fichiers HTML dans :
#   gestion/templates/gestion/dashboard.html
#   gestion/templates/gestion/catalogue.html
#   gestion/templates/gestion/demande.html

# Ajouter dans gestion/views.py ces 3 vues simples :
"""
def dashboard_view(request):
    return render(request, 'gestion/dashboard.html')

def catalogue_view(request):
    return render(request, 'gestion/catalogue.html')

def demande_view(request):
    return render(request, 'gestion/demande.html')
"""

# Et dans monprojet/urls.py :
"""
from gestion.views import home_view, dashboard_view, catalogue_view, demande_view

urlpatterns = [
    ...
    path('',          home_view,      name='home'),
    path('dashboard/',dashboard_view, name='dashboard'),
    path('catalogue/',catalogue_view, name='catalogue'),
    path('demande/',  demande_view,   name='demande'),
    path('chatbot/',  chatbot_view,   name='chatbot'),   # déjà fait
    path('api/v1/',   include('gestion.urls')),
]
"""

# ── 4. VUE UTILISATEURS MANQUANTE ────────────────────────────
# À ajouter dans views.py pour que le dashboard admin fonctionne :
"""
class UtilisateursListView(generics.ListAPIView):
    serializer_class = UtilisateurSerializer
    permission_classes = [IsAdminOrTechnicien]
    queryset = Utilisateur.objects.all().order_by('last_name')
"""

# ── 5. FILTRE STATUT SUR LES DEMANDES ────────────────────────
# Le dashboard filtre par ?statut=en_attente
# Ajouter dans DemandeViewSet.get_queryset() :
"""
def get_queryset(self):
    qs = super().get_queryset()   # ou la logique existante
    statut = self.request.query_params.get('statut')
    if statut:
        qs = qs.filter(statut=statut)
    return qs
"""
