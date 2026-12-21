import secrets
from datetime import timedelta

from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import serializers
from rest_framework.parsers import JSONParser
from rest_framework.response import Response
from rest_framework.views import APIView

from .authentication import digest
from .models import MobileSession
from .permissions import OptionalAPIKeyPermission


class Credentials(serializers.Serializer):
    username = serializers.RegexField(r"^[a-zA-Z0-9_.-]{3,40}$")
    password = serializers.CharField(trim_whitespace=False, max_length=256, write_only=True)


class Login(APIView):
    authentication_classes = []
    permission_classes = [OptionalAPIKeyPermission]
    parser_classes = [JSONParser]
    throttle_scope = "login"
    register = False

    def post(self, request):
        form = Credentials(data=request.data)
        form.is_valid(raise_exception=True)
        name = form.validated_data["username"].lower()
        password = form.validated_data["password"]
        if self.register:
            user = get_user_model()(username=name)
            try:
                validate_password(password, user)
            except ValidationError as exc:
                return Response({"message": " ".join(exc.messages)}, status=400)
            user.set_password(password)
        else:
            user = authenticate(request=request, username=name, password=password)
            if user is None:
                return Response({"message": "Incorrect username or password."}, status=400)

        token = secrets.token_hex(32)
        try:
            with transaction.atomic():
                if self.register:
                    user.save(force_insert=True)
                session, _ = MobileSession.objects.update_or_create(
                    user=user, defaults={
                        "digest": digest(token),
                        "password_stamp": digest(user.password),
                        "expires_at": timezone.now() + timedelta(hours=12),
                    },
                )
        except IntegrityError:
            return Response({"message": "Could not create account. Try a different username."}, status=400)
        return Response({"token": token, "username": user.username, "account_id": str(session.account_id)},
                        status=201 if self.register else 200, headers={"Cache-Control": "no-store"})


class Register(Login):
    register = True
    throttle_scope = "register"


class Logout(APIView):
    def post(self, request):
        MobileSession.objects.filter(user=request.user, digest=request.auth.digest).update(digest=None)
        return Response(status=204)


class ConfirmedAccountAction(APIView):
    parser_classes = [JSONParser]

    @transaction.atomic
    def post(self, request):
        password = request.data.get("password") if isinstance(request.data, dict) else None
        session = MobileSession.objects.select_for_update().select_related("user").filter(
            pk=request.auth.pk, digest=request.auth.digest, user=request.user,
            expires_at__gt=timezone.now(),
        ).first()
        if (session is None or session.user.is_staff or session.user.is_superuser
                or not isinstance(password, str) or not 1 <= len(password) <= 256
                or not session.user.check_password(password)):
            return Response({"message": "Could not confirm account password."}, status=400)
        return self.perform(session, request.data)


class ChangePassword(ConfirmedAccountAction):
    throttle_scope = "change_password"

    def perform(self, session, data):
        new = data.get("new_password")
        if not isinstance(new, str) or not new.strip() or len(new) > 256 or "\x00" in new:
            return Response({"message": "Enter a valid new password."}, status=400)
        if new == data["password"]:
            return Response({"message": "Choose a different password."}, status=400)
        try:
            validate_password(new, session.user)
        except ValidationError as exc:
            return Response({"message": " ".join(exc.messages)}, status=400)
        session.user.set_password(new)
        session.user.save(update_fields=["password"])
        session.digest = None
        session.save(update_fields=["digest"])
        return Response({"changed": True}, headers={"Cache-Control": "no-store"})


class DeleteAccount(ConfirmedAccountAction):
    throttle_scope = "delete_account"

    def perform(self, session, data):
        session.user.delete()
        return Response({"deleted": True}, headers={"Cache-Control": "no-store"})
