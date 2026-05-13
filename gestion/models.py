from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone


# ─────────────────────────────────────────
# Utilisateur personnalisé
# ─────────────────────────────────────────

class Utilisateur(AbstractUser):

    ROLE_CHOICES = [
        ('etudiant', 'Étudiant'),
        ('enseignant', 'Enseignant'),
        ('technicien', 'Technicien'),
        ('administrateur', 'Administrateur'),
    ]

    FILIERE_CHOICES = [
        ('geomatique', 'Géomatique'),
        ('genie_civil', 'Génie Civil'),
        ('topographie', 'Topographie'),
        ('geotechnique', 'geotechnique'),
        ('resmin', 'resmin'),
        ('qhse', 'QHSE'),

    ]

    NIVEAU_CHOICES = [
        ('licence1', 'Licence 1'),
        ('licence2', 'Licence 2'),
        ('licence3', 'Licence 3'),
        ('master1', 'Master 1'),
        ('master2', 'Master 2'),

    ]

    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='etudiant')
    filiere = models.CharField(max_length=50, choices=FILIERE_CHOICES, blank=True, null=True)
    niveau = models.CharField(max_length=20, choices=NIVEAU_CHOICES, blank=True, null=True)
    telephone = models.CharField(max_length=20, blank=True, null=True)
# ─────────────────────────────────────────
# Catégorie de matériel
# ─────────────────────────────────────────

class Categorie(models.Model):
    libelle = models.CharField(max_length=100)
    description = models.TextField(blank=True)

    def __str__(self):
        return self.libelle

    class Meta:
        verbose_name = "Catégorie"
        verbose_name_plural = "Catégories"


# ─────────────────────────────────────────
# Matériel
# ─────────────────────────────────────────

class Materiel(models.Model):
    ETAT_CHOICES = [
        ('disponible', 'Disponible'),
        ('emprunte', 'Emprunté'),
        ('maintenance', 'En maintenance'),
        ('hors_service', 'Hors service'),
    ]

    nom = models.CharField(max_length=200)
    categorie = models.ForeignKey(
        Categorie, on_delete=models.SET_NULL, null=True, related_name='materiels'
    )
    numero_serie = models.CharField(max_length=100, unique=True)
    etat = models.CharField(max_length=20, choices=ETAT_CHOICES, default='disponible')
    photo = models.ImageField(upload_to='materiels/', blank=True, null=True)
    description = models.TextField(blank=True)
    date_acquisition = models.DateField(null=True, blank=True)
    actif = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.nom} [{self.numero_serie}]"

    class Meta:
        verbose_name = "Matériel"
        verbose_name_plural = "Matériels"


# ─────────────────────────────────────────
# Demande d'emprunt
# ─────────────────────────────────────────

class Demande(models.Model):
    STATUT_CHOICES = [
        ('en_attente', 'En attente'),
        ('approuvee', 'Approuvée'),
        ('refusee', 'Refusée'),
        ('en_cours', 'En cours'),
        ('restituee', 'Restituée'),
        ('en_retard', 'En retard'),
    ]

    utilisateur = models.ForeignKey(
        Utilisateur, on_delete=models.CASCADE, related_name='demandes'
    )
    date_demande = models.DateTimeField(default=timezone.now)
    date_debut = models.DateField()
    date_fin = models.DateField()
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='en_attente')
    motif = models.TextField(blank=True)

    validateur = models.ForeignKey(
        Utilisateur,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='demandes_validees'
    )
    date_validation = models.DateTimeField(null=True, blank=True)
    commentaire_validation = models.TextField(blank=True)

    def __str__(self):
        return f"Demande #{self.pk} – {self.utilisateur} ({self.statut})"

    class Meta:
        verbose_name = "Demande"
        ordering = ['-date_demande']


# ─────────────────────────────────────────
# Ligne de demande
# ─────────────────────────────────────────

class LigneDemande(models.Model):
    demande = models.ForeignKey(Demande, on_delete=models.CASCADE, related_name='lignes')
    materiel = models.ForeignKey(Materiel, on_delete=models.CASCADE)
    quantite = models.PositiveIntegerField(default=1)

    def __str__(self):
        return f"{self.materiel} x{self.quantite}"

    class Meta:
        verbose_name = "Ligne de demande"


# ─────────────────────────────────────────
# Emplacement
# ─────────────────────────────────────────

class Emplacement(models.Model):
    demande = models.OneToOneField(
        Demande, on_delete=models.CASCADE, related_name='emplacement'
    )
    libelle = models.CharField(max_length=200)
    adresse = models.TextField(blank=True)
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)

    def __str__(self):
        return f"{self.libelle} ({self.latitude}, {self.longitude})"


# ─────────────────────────────────────────
# Restitution
# ─────────────────────────────────────────

class Restitution(models.Model):
    ETAT_CHOICES = [
        ('bon', 'Bon état'),
        ('abime', 'Abîmé'),
        ('perdu', 'Perdu'),
    ]

    demande = models.OneToOneField(
        Demande, on_delete=models.CASCADE, related_name='restitution'
    )
    date_retour = models.DateTimeField(default=timezone.now)
    etat_materiel = models.CharField(max_length=20, choices=ETAT_CHOICES, default='bon')
    observations = models.TextField(blank=True)

    def __str__(self):
        return f"Restitution – Demande #{self.demande.pk}"


# ─────────────────────────────────────────
# Maintenance
# ─────────────────────────────────────────

class Maintenance(models.Model):
    TYPE_CHOICES = [
        ('panne', 'Panne'),
        ('revision', 'Révision'),
        ('calibration', 'Calibration'),
        ('autre', 'Autre'),
    ]
    STATUT_CHOICES = [
        ('signale', 'Signalé'),
        ('en_cours', 'En cours'),
        ('resolu', 'Résolu'),
    ]

    materiel = models.ForeignKey(
        Materiel, on_delete=models.CASCADE, related_name='maintenances'
    )
    type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    date_signalement = models.DateTimeField(default=timezone.now)
    date_resolution = models.DateTimeField(null=True, blank=True)
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='signale')
    description = models.TextField(blank=True)

    def __str__(self):
        return f"Maintenance {self.materiel} – {self.type} ({self.statut})"

    class Meta:
        verbose_name = "Maintenance"


# ─────────────────────────────────────────
# Conversation Chat
# ─────────────────────────────────────────

class ConversationChat(models.Model):
    utilisateur = models.ForeignKey(
        Utilisateur, on_delete=models.CASCADE, related_name='conversations'
    )
    date = models.DateTimeField(default=timezone.now)
    messages = models.JSONField(default=list)

    def __str__(self):
        return f"Conversation – {self.utilisateur} le {self.date.strftime('%d/%m/%Y')}"

    class Meta:
        verbose_name = "Conversation Chat"
        ordering = ['-date']
