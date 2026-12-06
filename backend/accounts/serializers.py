from django.contrib.auth import authenticate, get_user_model
from rest_framework import serializers

from .models import Team


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = get_user_model()
        fields = ("id", "username", "first_name", "last_name", "email", "role")
        read_only_fields = fields


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(trim_whitespace=False, write_only=True)

    def validate(self, attrs):
        user = authenticate(
            request=self.context.get("request"),
            username=attrs["username"],
            password=attrs["password"],
        )
        # Same message for unknown user, wrong password and inactive account,
        # so the endpoint doesn't reveal which usernames exist.
        if user is None:
            raise serializers.ValidationError("Invalid username or password.", code="authorization")
        attrs["user"] = user
        return attrs


class TeamSerializer(serializers.ModelSerializer):
    class Meta:
        model = Team
        fields = ("id", "name")
        read_only_fields = fields


class UserDirectorySerializer(serializers.ModelSerializer):
    """User list for HR Admin screens (e.g. choosing whose balance to adjust)."""

    team = TeamSerializer(read_only=True)

    class Meta:
        model = get_user_model()
        fields = ("id", "username", "first_name", "last_name", "role", "team")
        read_only_fields = fields
