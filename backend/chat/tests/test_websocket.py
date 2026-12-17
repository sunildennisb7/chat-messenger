from channels.db import database_sync_to_async
from channels.testing import WebsocketCommunicator
from django.contrib.auth import get_user_model
from django.test import TransactionTestCase
from rest_framework.authtoken.models import Token

from chat import services
from config.asgi import application

User = get_user_model()


class WebsocketTests(TransactionTestCase):
    def setUp(self):
        self.anu = User.objects.create_user("anu", password="pw-12345678")
        self.ravi = User.objects.create_user("ravi", password="pw-12345678")
        self.kiran = User.objects.create_user("kiran", password="pw-12345678")
        self.convo, _ = services.get_or_create_direct(self.anu, self.ravi)
        self.tokens = {u.pk: Token.objects.create(user=u).key for u in (self.anu, self.ravi, self.kiran)}

    def socket(self, user):
        token = self.tokens[user.pk]
        return WebsocketCommunicator(application, f"/ws/conversations/{self.convo.pk}/?token={token}")

    async def test_members_receive_new_messages_live(self):
        ws = self.socket(self.ravi)
        connected, _ = await ws.connect()
        self.assertTrue(connected)
        await database_sync_to_async(services.send_message)(self.convo, self.anu, "Are you there?")
        event = await ws.receive_json_from(timeout=2)
        self.assertEqual(event["type"], "message")
        self.assertEqual(event["message"]["body"], "Are you there?")
        self.assertEqual(event["message"]["sender"], "anu")
        await ws.disconnect()

    async def test_typing_goes_to_the_other_member_only(self):
        anu, ravi = self.socket(self.anu), self.socket(self.ravi)
        await anu.connect()
        await ravi.connect()
        await anu.send_json_to({"type": "typing"})
        self.assertEqual(await ravi.receive_json_from(timeout=2), {"type": "typing", "user": "anu"})
        self.assertTrue(await anu.receive_nothing(timeout=0.3))
        await anu.disconnect()
        await ravi.disconnect()

    async def test_non_members_are_rejected(self):
        connected, code = await self.socket(self.kiran).connect()
        self.assertFalse(connected)
        self.assertEqual(code, 4403)

    async def test_missing_token_is_rejected(self):
        ws = WebsocketCommunicator(application, f"/ws/conversations/{self.convo.pk}/")
        connected, _ = await ws.connect()
        self.assertFalse(connected)
