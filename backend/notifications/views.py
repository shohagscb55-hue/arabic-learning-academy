from django.conf import settings
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import permissions, serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.schema import errors

from .models import PushDevice


class DeviceSerializer(serializers.ModelSerializer):
    class Meta:
        model = PushDevice
        fields = ["token", "platform", "app_version", "reminders"]
        extra_kwargs = {"token": {"validators": []}}  # re-registering an existing token moves it (upsert)

    def validate_token(self, value):
        if not (value.startswith("ExponentPushToken[") or value.startswith("ExpoPushToken[")) or not value.endswith("]"):
            raise serializers.ValidationError("Expo push token দিন।")
        return value


@extend_schema(tags=["notifications"])
class DeviceView(APIView):
    """Register this app installation for push notifications (re-registering moves the token to this user)."""

    @extend_schema(request=DeviceSerializer, responses={201: DeviceSerializer, **errors(400)})
    def post(self, request):
        ser = DeviceSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        device, _ = PushDevice.objects.update_or_create(
            token=ser.validated_data["token"],
            defaults={**ser.validated_data, "user": request.user, "active": True})
        return Response(DeviceSerializer(device).data, status=status.HTTP_201_CREATED)

    @extend_schema(request=inline_serializer("DeviceDelete", {"token": serializers.CharField()}), responses={204: None})
    def delete(self, request):
        """On sign-out: stop sending to this installation."""
        PushDevice.objects.filter(user=request.user, token=request.data.get("token", "")).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


@extend_schema(tags=["app"], responses={200: inline_serializer("AppVersion", {
    "min_version": serializers.CharField(), "latest_version": serializers.CharField(),
    "store_url": serializers.CharField(), "message_bn": serializers.CharField()})})
class AppVersionView(APIView):
    """The Android app asks on start-up whether it must update (older than min_version) or may update."""

    authentication_classes: list = []
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        return Response({
            "min_version": settings.APP_MIN_VERSION, "latest_version": settings.APP_LATEST_VERSION,
            "store_url": settings.APP_STORE_URL,
            "message_bn": "অ্যাপের নতুন সংস্করণ এসেছে। চালিয়ে যেতে আপডেট করুন।",
        })
