from rest_framework.permissions import SAFE_METHODS, BasePermission

from .models import User


def is_hr_admin(user):
    return bool(user and user.is_authenticated and user.role == User.Role.HR_ADMIN)


class IsHRAdmin(BasePermission):
    """§2: HR-only actions (manage holidays, adjust balances). BR-05: enforced server-side."""

    message = "Only HR Admins can do this."

    def has_permission(self, request, view):
        return is_hr_admin(request.user)


class IsHRAdminOrReadOnly(IsHRAdmin):
    """Any authenticated user may read; only HR Admins may write."""

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return bool(request.user and request.user.is_authenticated)
        return super().has_permission(request, view)
