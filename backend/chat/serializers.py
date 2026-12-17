from django.contrib.auth import get_user_model
from rest_framework import serializers

from .models import Conversation, Message

User = get_user_model()


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)

    class Meta:
        model = User
        fields = ["username", "password"]

    def create(self, data):
        return User.objects.create_user(**data)


class MessageSerializer(serializers.ModelSerializer):
    sender = serializers.CharField(source="sender.username", read_only=True)

    class Meta:
        model = Message
        fields = ["id", "conversation", "sender", "body", "created"]
        read_only_fields = ["conversation", "created"]


class ConversationSerializer(serializers.ModelSerializer):
    members = serializers.SlugRelatedField(slug_field="username", many=True, read_only=True)
    name = serializers.SerializerMethodField()
    last_message = serializers.SerializerMethodField()
    unread = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Conversation
        fields = ["id", "kind", "name", "members", "last_message", "unread"]

    def get_name(self, convo):
        if convo.kind == Conversation.GROUP:
            return convo.title
        me = self.context["request"].user
        others = [m.username for m in convo.members.all() if m.pk != me.pk]
        return others[0] if others else me.username

    def get_last_message(self, convo):
        if getattr(convo, "last_message_id", None) is None:
            return None
        return {"id": convo.last_message_id, "body": convo.last_message_body, "created": convo.last_message_at}


class StartDirectSerializer(serializers.Serializer):
    username = serializers.SlugRelatedField(slug_field="username", queryset=User.objects.all())


class CreateGroupSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=80)
    members = serializers.SlugRelatedField(slug_field="username", queryset=User.objects.all(), many=True)
