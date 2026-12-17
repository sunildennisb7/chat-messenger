from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from .models import Membership
from .services import group_name


class ConversationConsumer(AsyncJsonWebsocketConsumer):
    """Pushes new messages and read receipts for one conversation to its members."""

    async def connect(self):
        self.user = self.scope.get("user")
        self.conversation_id = int(self.scope["url_route"]["kwargs"]["pk"])
        if not self.user or not self.user.is_authenticated or not await self.is_member():
            await self.close(code=4403)
            return
        self.group = group_name(self.conversation_id)
        await self.channel_layer.group_add(self.group, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        if hasattr(self, "group"):
            await self.channel_layer.group_discard(self.group, self.channel_name)

    async def receive_json(self, content, **kwargs):
        if content.get("type") == "typing":
            await self.channel_layer.group_send(
                self.group, {"type": "user.typing", "user": self.user.username}
            )

    async def message_new(self, event):
        await self.send_json({"type": "message", "message": event["message"]})

    async def message_read(self, event):
        await self.send_json({"type": "read", "user": event["user"], "message_id": event["message_id"]})

    async def user_typing(self, event):
        if event["user"] != self.user.username:
            await self.send_json({"type": "typing", "user": event["user"]})

    @database_sync_to_async
    def is_member(self):
        return Membership.objects.filter(conversation_id=self.conversation_id, user=self.user).exists()
