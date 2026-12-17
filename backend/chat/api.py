from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, status
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from . import services
from .models import Conversation, Message
from .serializers import (
    ConversationSerializer,
    CreateGroupSerializer,
    MessageSerializer,
    RegisterSerializer,
    StartDirectSerializer,
)

PAGE_SIZE = 30


@api_view(["POST"])
@permission_classes([permissions.AllowAny])
def register(request):
    serializer = RegisterSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    user = serializer.save()
    return Response({"token": Token.objects.create(user=user).key}, status=status.HTTP_201_CREATED)


class ConversationList(generics.ListAPIView):
    serializer_class = ConversationSerializer

    def get_queryset(self):
        return services.conversations_for(self.request.user)


@api_view(["POST"])
def start_direct(request):
    serializer = StartDirectSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    try:
        convo, created = services.get_or_create_direct(request.user, serializer.validated_data["username"])
    except ValueError as exc:
        return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    convo = services.conversations_for(request.user).get(pk=convo.pk)
    data = ConversationSerializer(convo, context={"request": request}).data
    return Response(data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


@api_view(["POST"])
def create_group(request):
    serializer = CreateGroupSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    convo = services.create_group(request.user, **serializer.validated_data)
    convo = services.conversations_for(request.user).get(pk=convo.pk)
    return Response(ConversationSerializer(convo, context={"request": request}).data, status=status.HTTP_201_CREATED)


def my_conversation(request, pk):
    return get_object_or_404(Conversation, pk=pk, memberships__user=request.user)


@api_view(["GET", "POST"])
def messages(request, pk):
    """GET: newest page of messages, or older ones with ?before=<id>. POST: send {"body": "..."}."""
    convo = my_conversation(request, pk)
    if request.method == "POST":
        try:
            msg = services.send_message(convo, request.user, request.data.get("body", ""))
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(MessageSerializer(msg).data, status=status.HTTP_201_CREATED)

    qs = convo.messages.select_related("sender").order_by("-id")
    before = request.query_params.get("before")
    if before:
        if not before.isdigit():
            return Response({"detail": "before must be a message id."}, status=status.HTTP_400_BAD_REQUEST)
        qs = qs.filter(id__lt=int(before))
    page = list(qs[: PAGE_SIZE + 1])
    return Response({
        "results": MessageSerializer(reversed(page[:PAGE_SIZE]), many=True).data,
        "has_more": len(page) > PAGE_SIZE,
    })


@api_view(["POST"])
def mark_read(request, pk):
    convo = my_conversation(request, pk)
    message = get_object_or_404(Message, pk=request.data.get("message_id"), conversation=convo)
    services.mark_read(convo, request.user, message.pk)
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(["GET"])
def search(request):
    text = request.query_params.get("q", "").strip()
    if len(text) < 2:
        return Response({"detail": "Search for at least 2 characters."}, status=status.HTTP_400_BAD_REQUEST)
    hits = services.search_messages(request.user, text)
    return Response([
        {**MessageSerializer(m).data, "snippet": m.snippet, "rank": round(m.rank, 4)} for m in hits
    ])
