import csv
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.http import HttpResponse
from django.utils.timezone import now
from .models import (
    Utilisateur, Categorie, Materiel,
    Demande, LigneDemande, Emplacement,
    Restitution, Maintenance, ConversationChat,
)

# --- PERSONNALISATION DE L'INTERFACE ADMIN ---
admin.site.site_header = "Administration SyGMAT"
admin.site.site_title = "SyGMAT Admin"
admin.site.index_title = "Gestion du Système"


# ─────────────────────────────────────────────
# ACTIONS RÉUTILISABLES
# ─────────────────────────────────────────────

def export_csv(fields, filename):
    """Fabrique une action d'export CSV générique."""
    def action(modeladmin, request, queryset):
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename="{filename}_{now().strftime("%Y%m%d")}.csv"'
        writer = csv.writer(response)
        writer.writerow([f.replace('__', ' > ') for f in fields])  # en-tête
        for obj in queryset:
            row = []
            for f in fields:
                val = obj
                for part in f.split('__'):
                    val = getattr(val, part, '')
                    if callable(val):
                        val = val()
                row.append(str(val) if val is not None else '')
            writer.writerow(row)
        return response
    action.short_description = f"📥 Exporter en CSV"
    action.__name__ = f"export_csv_{filename}"
    return action


# ─────────────────────────────────────────────
# UTILISATEUR
# ─────────────────────────────────────────────

@admin.register(Utilisateur)
class UtilisateurAdmin(UserAdmin):
    list_display = ('username', 'get_full_name', 'email', 'role', 'filiere', 'niveau', 'is_active')
    list_filter = ('role', 'filiere', 'niveau', 'is_active')
    search_fields = ('username', 'first_name', 'last_name', 'email', 'telephone')
    list_editable = ('is_active',)
    actions = [export_csv(
        ['username', 'first_name', 'last_name', 'email', 'role', 'filiere', 'niveau', 'telephone'],
        'utilisateurs'
    )]
    fieldsets = UserAdmin.fieldsets + (
        ('Informations UFR', {
            'fields': ('role', 'filiere', 'niveau', 'telephone')
        }),
    )


# ─────────────────────────────────────────────
# CATÉGORIE
# ─────────────────────────────────────────────

@admin.register(Categorie)
class CategorieAdmin(admin.ModelAdmin):
    list_display = ('libelle', 'description')
    search_fields = ('libelle', 'description')


# ─────────────────────────────────────────────
# MATÉRIEL
# ─────────────────────────────────────────────

def marquer_disponible(modeladmin, request, queryset):
    queryset.update(etat='disponible')
marquer_disponible.short_description = "✅ Marquer Disponible"

def marquer_en_maintenance(modeladmin, request, queryset):
    queryset.update(etat='maintenance')  # ✓ déjà correct
marquer_en_maintenance.short_description = "🔧 Mettre en Maintenance"

def marquer_hors_service(modeladmin, request, queryset):
    queryset.update(etat='hors_service')  # ← nouveau, manquait
marquer_hors_service.short_description = "💀 Marquer Hors service"

def marquer_inactif(modeladmin, request, queryset):
    queryset.update(actif=False)
marquer_inactif.short_description = "🚫 Désactiver le matériel"


class LigneDemandeInline(admin.TabularInline):
    model = LigneDemande
    extra = 1
    readonly_fields = ('materiel',)


class EmplacementInline(admin.StackedInline):
    model = Emplacement
    extra = 0


@admin.register(Materiel)
class MaterielAdmin(admin.ModelAdmin):
    list_display = ('nom', 'categorie', 'numero_serie', 'etat', 'actif')
    list_filter = ('etat', 'actif', 'categorie')
    search_fields = ('nom', 'numero_serie', 'categorie__libelle')
    list_editable = ('etat', 'actif')
    actions = [
        marquer_disponible,
        marquer_en_maintenance,
        marquer_hors_service,  # ← nouveau
        marquer_inactif,
        export_csv(
            ['nom', 'categorie__libelle', 'numero_serie', 'etat', 'actif'],
            'materiels'
        ),
    ]


# ─────────────────────────────────────────────
# DEMANDE
# ─────────────────────────────────────────────

def approuver_demandes(modeladmin, request, queryset):
    queryset.update(statut='approuvee')
approuver_demandes.short_description = "✅ Approuver les demandes sélectionnées"

def refuser_demandes(modeladmin, request, queryset):
    queryset.update(statut='refusee')   # ← 'rejetee' corrigé en 'refusee'
refuser_demandes.short_description = "❌ Refuser les demandes sélectionnées"

def marquer_en_cours(modeladmin, request, queryset):
    queryset.update(statut='en_cours')
marquer_en_cours.short_description = "🔄 Marquer En cours"

def marquer_restituee(modeladmin, request, queryset):
    queryset.update(statut='restituee')  # ← 'terminee' corrigé en 'restituee'
marquer_restituee.short_description = "🏁 Marquer Restituée"

def marquer_en_retard(modeladmin, request, queryset):
    queryset.update(statut='en_retard')  # ← nouveau, manquait avant
marquer_en_retard.short_description = "⚠️ Marquer En retard"


@admin.register(Demande)
class DemandeAdmin(admin.ModelAdmin):
    list_display = ('pk', 'utilisateur', 'date_demande', 'date_debut', 'date_fin', 'statut')
    list_filter = ('statut', 'date_demande', 'date_debut')
    search_fields = ('utilisateur__username', 'utilisateur__first_name', 'utilisateur__last_name')
    readonly_fields = ('date_demande',)
    date_hierarchy = 'date_demande'   # navigation temporelle en haut de la liste
    inlines = [LigneDemandeInline, EmplacementInline]
    actions = [
        approuver_demandes,
        refuser_demandes,  # ← était rejeter_demandes
        marquer_en_cours,
        marquer_restituee,  # ← était marquer_terminee
        marquer_en_retard,  # ← nouveau
        export_csv(
            ['pk', 'utilisateur__username', 'date_demande', 'date_debut', 'date_fin', 'statut'],
            'demandes'
        ),
    ]

# ─────────────────────────────────────────────
# MAINTENANCE
# ─────────────────────────────────────────────

def marquer_maintenance_en_cours(modeladmin, request, queryset):
    queryset.update(statut='en_cours')
marquer_maintenance_en_cours.short_description = "🔄 Marquer En cours"

def marquer_maintenance_resolue(modeladmin, request, queryset):
    queryset.update(statut='resolu')   # ← 'resolue' corrigé en 'resolu'
marquer_maintenance_resolue.short_description = "✅ Marquer Résolue"

@admin.register(Maintenance)
class MaintenanceAdmin(admin.ModelAdmin):
    list_display = ('materiel', 'type', 'date_signalement', 'statut')
    list_filter = ('statut', 'type', 'date_signalement')
    search_fields = ('materiel__nom', 'materiel__numero_serie')
    date_hierarchy = 'date_signalement'
    actions = [
        marquer_maintenance_en_cours,  # ← nouveau
        marquer_maintenance_resolue,
        export_csv(
            ['materiel__nom', 'materiel__numero_serie', 'type', 'date_signalement', 'statut'],
            'maintenances'
        ),
    ]


# ─────────────────────────────────────────────
# CONVERSATION CHAT
# ─────────────────────────────────────────────

@admin.register(ConversationChat)
class ConversationChatAdmin(admin.ModelAdmin):
    list_display = ('utilisateur', 'date')
    list_filter = ('date',)
    search_fields = ('utilisateur__username',)
    date_hierarchy = 'date'
    readonly_fields = ('date',)