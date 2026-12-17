from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.contrib.postgres.search import SearchHeadline, SearchQuery, SearchRank, SearchVector
from django.db import IntegrityError, transaction
from django.db.models import Count, F, OuterRef, Q, Subquery
from django.db.models.functions import Coalesce

from .models import Conversation, Membership, Message


def group_name(conversation_id):
    return f"conversation-{conversation_id}"


def conversations_for(user):
    """A user's chats, newest activity first, with last message and unread count."""
    latest = Message.objects.filter(conversation=OuterRef("pk")).order_by("-id")
    my_last_read = Membership.objects.filter(conversation=OuterRef(OuterRef("pk")), user=user).values("last_read")
    unread = (
        Message.objects.filter(conversation=OuterRef("pk"), id__gt=Coalesce(Subquery(my_last_read), 0))
        .exclude(sender=user)
        .values("conversation")
        .annotate(n=Count("id"))
        .values("n")
    )
    return (
        Conversation.objects.filter(memberships__user=user)
        .annotate(
            last_message_id=Subquery(latest.values("id")[:1]),
            last_message_body=Subquery(latest.values("body")[:1]),
            last_message_at=Subquery(latest.values("created")[:1]),
            unread=Coalesce(Subquery(unread), 0),
        )
        .order_by(F("last_message_at").desc(nulls_last=True), "-created")
        .prefetch_related("members")
    )


def get_or_create_direct(user, other):
    if user == other:
        raise ValueError("You can't start a chat with yourself.")
    key = Conversation.key_for(user, other)
    existing = Conversation.objects.filter(kind=Conversation.DIRECT, direct_key=key).first()
    if existing:
        return existing, False
    try:
        with transaction.atomic():
            convo = Conversation.objects.create(kind=Conversation.DIRECT, direct_key=key)
            Membership.objects.bulk_create(
                [Membership(conversation=convo, user=user), Membership(conversation=convo, user=other)]
            )
            return convo, True
    except IntegrityError:
        # The other person opened the same chat at the same moment.
        return Conversation.objects.get(kind=Conversation.DIRECT, direct_key=key), False


def create_group(creator, title, members):
    with transaction.atomic():
        convo = Conversation.objects.create(kind=Conversation.GROUP, title=title)
        people = {creator, *members}
        Membership.objects.bulk_create([Membership(conversation=convo, user=u) for u in people])
    return convo


def send_message(conversation, sender, body):
    body = body.strip()
    if not body:
        raise ValueError("Message is empty.")
    message = Message.objects.create(conversation=conversation, sender=sender, body=body)
    Membership.objects.filter(conversation=conversation, user=sender).update(last_read=message)
    broadcast(conversation.pk, {"type": "message.new", "message": message_payload(message)})
    return message


def mark_read(conversation, user, message_id):
    """Move the read marker forward. It never moves backwards."""
    updated = Membership.objects.filter(
        Q(last_read__isnull=True) | Q(last_read__lt=message_id),
        conversation=conversation,
        user=user,
    ).update(last_read_id=message_id)
    if updated:
        broadcast(conversation.pk, {"type": "message.read", "user": user.username, "message_id": message_id})
    return bool(updated)


def search_messages(user, text, limit=20):
    query = SearchQuery(text, config="english", search_type="websearch")
    vector = SearchVector("body", config="english")
    return (
        Message.objects.annotate(document=vector)
        .filter(document=query, conversation__memberships__user=user)
        .annotate(rank=SearchRank(vector, query))
        .annotate(snippet=SearchHeadline("body", query, config="english", start_sel="<b>", stop_sel="</b>"))
        .select_related("sender")
        .order_by("-rank", "-id")[:limit]
    )


def message_payload(message):
    return {
        "id": message.pk,
        "conversation": message.conversation_id,
        "sender": message.sender.username,
        "body": message.body,
        "created": message.created.isoformat(),
    }


def broadcast(conversation_id, event):
    layer = get_channel_layer()
    if layer is not None:
        async_to_sync(layer.group_send)(group_name(conversation_id), event)
