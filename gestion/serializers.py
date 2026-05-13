from rest_framework import serializers
from .models import (
    Utilisateur, Categorie, Materiel, Demande,
    LigneDemande, Emplacement, Restitution,
    Maintenance, ConversationChat,
)


# ─────────────────────────────
# UTILISATEUR
# ─────────────────────────────

class UtilisateurSerializer(serializers.ModelSerializer):
    class Meta:
        model = Utilisateur
        fields = ['id', 'username', 'first_name', 'last_name', 'email',
                  'role', 'filiere', 'niveau', 'telephone']
        read_only_fields = ['id']


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)

    class Meta:
        model = Utilisateur
        fields = ['username', 'first_name', 'last_name', 'email',
                  'password', 'filiere', 'niveau', 'telephone']

    def create(self, validated_data):
        password = validated_data.pop('password')
        user = Utilisateur(**validated_data)
        user.set_password(password)
        user.save()
        return user


# ─────────────────────────────
# CATEGORIE
# ─────────────────────────────

class CategorieSerializer(serializers.ModelSerializer):
    class Meta:
        model = Categorie
        fields = '__all__'


# ─────────────────────────────
# MATERIEL
# ─────────────────────────────

class MaterielSerializer(serializers.ModelSerializer):
    categorie_nom = serializers.CharField(source='categorie.libelle', read_only=True)

    class Meta:
        model = Materiel
        fields = ['id', 'nom', 'categorie', 'categorie_nom', 'numero_serie',
                  'etat', 'photo', 'description', 'date_acquisition', 'actif']


# ─────────────────────────────
# LIGNE DEMANDE
# ─────────────────────────────

class LigneDemandeSerializer(serializers.ModelSerializer):
    materiel_nom = serializers.CharField(source='materiel.nom', read_only=True)

    class Meta:
        model = LigneDemande
        fields = ['id', 'materiel', 'materiel_nom', 'quantite']


# ─────────────────────────────
# EMPLACEMENT
# ─────────────────────────────

class EmplacementSerializer(serializers.ModelSerializer):
    class Meta:
        model = Emplacement
        fields = ['id', 'libelle', 'adresse', 'latitude', 'longitude']


# ─────────────────────────────
# DEMANDE (READ)
# ─────────────────────────────

class DemandeReadSerializer(serializers.ModelSerializer):
    utilisateur = UtilisateurSerializer(read_only=True)
    lignes = LigneDemandeSerializer(many=True, read_only=True)
    emplacement = EmplacementSerializer(read_only=True)

    class Meta:
        model = Demande
        fields = ['id', 'utilisateur', 'date_demande', 'date_debut', 'date_fin',
                  'statut', 'motif', 'lignes', 'emplacement',
                  'commentaire_validation', 'date_validation']


# ─────────────────────────────
# DEMANDE (CREATE)
# ─────────────────────────────

class DemandeCreateSerializer(serializers.ModelSerializer):
    lignes = LigneDemandeSerializer(many=True)
    emplacement = EmplacementSerializer()

    class Meta:
        model = Demande
        fields = ['date_debut', 'date_fin', 'motif', 'lignes', 'emplacement']

    def create(self, validated_data):
        lignes_data = validated_data.pop('lignes')
        emplacement_data = validated_data.pop('emplacement')

        demande = Demande.objects.create(**validated_data)

        for ligne in lignes_data:
            LigneDemande.objects.create(demande=demande, **ligne)

        Emplacement.objects.create(demande=demande, **emplacement_data)

        return demande


# ─────────────────────────────
# VALIDATION DEMANDE
# ─────────────────────────────

class ValidationDemandeSerializer(serializers.Serializer):
    statut = serializers.ChoiceField(choices=['approuvee', 'refusee'])
    commentaire = serializers.CharField(required=False, allow_blank=True)


# ─────────────────────────────
# RESTITUTION
# ─────────────────────────────

class RestitutionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Restitution
        fields = ['id', 'demande', 'date_retour', 'etat_materiel', 'observations']
        read_only_fields = ['id', 'demande']


# ─────────────────────────────
# MAINTENANCE
# ─────────────────────────────

class MaintenanceSerializer(serializers.ModelSerializer):
    materiel_nom = serializers.CharField(source='materiel.nom', read_only=True)

    class Meta:
        model = Maintenance
        fields = ['id', 'materiel', 'materiel_nom', 'type', 'date_signalement',
                  'date_resolution', 'statut', 'description']


# ─────────────────────────────
# CHAT
# ─────────────────────────────

class MessageSerializer(serializers.Serializer):
    content = serializers.CharField(max_length=1000)


class ConversationChatSerializer(serializers.ModelSerializer):
    class Meta:
        model = ConversationChat
        fields = ['id', 'date', 'messages']
        read_only_fields = ['id', 'date']
