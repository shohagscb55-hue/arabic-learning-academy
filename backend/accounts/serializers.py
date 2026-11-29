from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from .models import LearningGoal, LearningProfile

User = get_user_model()


class LearningProfileSerializer(serializers.ModelSerializer):
    goals = serializers.ListField(child=serializers.ChoiceField(choices=LearningGoal.choices), allow_empty=True)

    class Meta:
        model = LearningProfile
        fields = [
            "address_form", "native_language", "nationality", "current_country", "arabic_level", "english_level",
            "goals", "show_english", "show_harakat", "daily_target_minutes", "speech_rate",
            "ai_difficulty", "updated_at",
        ]
        read_only_fields = ["updated_at"]


class UserSerializer(serializers.ModelSerializer):
    profile = LearningProfileSerializer(read_only=True)

    class Meta:
        model = User
        fields = ["id", "username", "email", "display_name", "is_staff", "date_joined", "profile"]
        read_only_fields = ["id", "username", "is_staff", "date_joined"]


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, style={"input_type": "password"})

    class Meta:
        model = User
        fields = ["username", "email", "display_name", "password"]

    def validate_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("এই ইমেইল দিয়ে আগেই অ্যাকাউন্ট খোলা হয়েছে।")
        return value

    def validate(self, attrs):
        try:
            validate_password(attrs["password"], User(username=attrs.get("username"), email=attrs.get("email")))
        except Exception as exc:  # django ValidationError -> DRF field error
            raise serializers.ValidationError({"password": list(getattr(exc, "messages", [str(exc)]))})
        return attrs

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True)

    def validate_old_password(self, value):
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError("পুরোনো পাসওয়ার্ড সঠিক নয়।")
        return value

    def validate_new_password(self, value):
        try:
            validate_password(value, self.context["request"].user)
        except Exception as exc:
            raise serializers.ValidationError(list(getattr(exc, "messages", [str(exc)])))
        return value
