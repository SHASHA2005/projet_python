from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .views import (
    RegisterView, ProfileView,
    CategorieViewSet, MaterielViewSet,
    DemandeViewSet, MaintenanceViewSet,
    DashboardView,
)
from .views_chat import ChatbotView, HistoriqueConversationView, ClearConversationView
from .views_pages import chatbot_page_view , etudiant_page_view   # vue HTML

router = DefaultRouter()
router.register(r'categories',   CategorieViewSet,   basename='categorie')
router.register(r'materiels',    MaterielViewSet,    basename='materiel')
router.register(r'demandes',     DemandeViewSet,     basename='demande')
router.register(r'maintenances', MaintenanceViewSet, basename='maintenance')

urlpatterns = [
    # Auth JWT
    path('auth/register/',         RegisterView.as_view(),       name='register'),
    path('auth/token/',            TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('auth/token/refresh/',    TokenRefreshView.as_view(),    name='token_refresh'),
    path('auth/profile/',          ProfileView.as_view(),         name='profile'),

    # CRUD API
    path('', include(router.urls)),

    # Dashboard
    path('dashboard/',             DashboardView.as_view(),       name='dashboard'),

    # Chatbot API
    path('chat/',                  ChatbotView.as_view(),                name='chat'),
    path('chat/historique/',       HistoriqueConversationView.as_view(), name='chat-historique'),
    path('chat/clear/',            ClearConversationView.as_view(),      name='chat-clear'),
# Page HTML chatbot
path('chatbot/',                   chatbot_page_view,                     name='chatbot-page'),
path('etudiant/',                  etudiant_page_view,                    name='etudiant-page'),
]
