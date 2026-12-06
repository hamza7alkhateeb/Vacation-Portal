from django.contrib.auth import get_user_model, login, logout
from django.db.models import Q
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.generics import ListAPIView
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Team
from .permissions import IsHRAdmin
from .serializers import LoginSerializer, TeamSerializer, UserDirectorySerializer, UserSerializer


@method_decorator(ensure_csrf_cookie, name="dispatch")
class CsrfView(APIView):
    """Sets the csrftoken cookie and returns the token for the X-CSRFToken header."""

    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"csrfToken": get_token(request)})


# DRF only enforces CSRF for already-authenticated sessions; protect login too
# (prevents login CSRF, where an attacker logs the victim into another account).
@method_decorator(csrf_protect, name="dispatch")
class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        login(request, user)  # rotates the session key and the CSRF token
        return Response(
            {"user": UserSerializer(user).data, "csrfToken": get_token(request)}
        )


class LogoutView(APIView):
    # Authenticated users only (default permission); SessionAuthentication enforces CSRF.
    def post(self, request):
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    def get(self, request):
        return Response(UserSerializer(request.user).data)


class UserDirectoryView(ListAPIView):
    """HR Admin only: active users, searchable by ?search= (username or name), or one by ?id=."""

    serializer_class = UserDirectorySerializer
    permission_classes = [IsHRAdmin]

    def get_queryset(self):
        qs = get_user_model().objects.filter(is_active=True).select_related("team").order_by("first_name", "username")
        user_id = self.request.query_params.get("id")
        if user_id:
            if not user_id.isdigit():
                raise ValidationError({"id": "Must be an id."})
            qs = qs.filter(pk=int(user_id))
        search = self.request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(
                Q(username__icontains=search) | Q(first_name__icontains=search) | Q(last_name__icontains=search)
            )
        return qs


class TeamListView(ListAPIView):
    """All teams (names only). Used to filter the HR calendar view."""

    queryset = Team.objects.all()
    serializer_class = TeamSerializer
    pagination_class = None  # small reference list for a dropdown
