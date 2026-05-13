from rest_framework.permissions import BasePermission


class IsAdminOrTechnicien(BasePermission):
    """Autorise uniquement les administrateurs et techniciens."""

    def has_permission(self, request, view):
        return (
            request.user.is_authenticated
            and request.user.role in ['administrateur', 'technicien']
        )


class IsOwnerOrAdmin(BasePermission):
    """Autorise le propriétaire de l'objet ou un admin/technicien."""

    def has_object_permission(self, request, view, obj):
        if request.user.role in ['administrateur', 'technicien']:
            return True
        return getattr(obj, 'utilisateur', None) == request.user
