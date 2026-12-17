from django.conf import settings
from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVector
from django.db import models
from django.db.models import Q


class Conversation(models.Model):
    DIRECT = "direct"
    GROUP = "group"
    KINDS = [(DIRECT, "Direct"), (GROUP, "Group")]

    kind = models.CharField(max_length=6, choices=KINDS)
    title = models.CharField(max_length=80, blank=True)
    # For direct chats: "<smaller user id>:<larger user id>", so a pair has one chat only.
    direct_key = models.CharField(max_length=41, null=True, blank=True)
    members = models.ManyToManyField(settings.AUTH_USER_MODEL, through="Membership", related_name="conversations")
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["direct_key"], condition=Q(kind="direct"), name="one_direct_chat_per_pair"),
            models.CheckConstraint(
                condition=Q(kind="group", direct_key__isnull=True) | Q(kind="direct", direct_key__isnull=False),
                name="direct_key_only_for_direct",
            ),
        ]

    @staticmethod
    def key_for(user_a, user_b):
        low, high = sorted([user_a.pk, user_b.pk])
        return f"{low}:{high}"

    def __str__(self):
        return self.title or f"{self.get_kind_display()} chat {self.pk}"


class Membership(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memberships")
    last_read = models.ForeignKey("Message", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    joined = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["conversation", "user"], name="one_membership_per_user")]


class Message(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="sent_messages")
    body = models.TextField(max_length=4000)
    created = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["id"]
        indexes = [
            models.Index(fields=["conversation", "-id"], name="msg_conversation_latest"),
            GinIndex(SearchVector("body", config="english"), name="msg_body_search"),
        ]

    def __str__(self):
        return f"{self.sender}: {self.body[:40]}"
