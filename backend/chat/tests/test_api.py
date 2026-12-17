from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from chat import services
from chat.models import Conversation

User = get_user_model()


class ChatTestCase(TestCase):
    def setUp(self):
        self.anu = User.objects.create_user("anu", password="pw-12345678")
        self.ravi = User.objects.create_user("ravi", password="pw-12345678")
        self.kiran = User.objects.create_user("kiran", password="pw-12345678")

    def client_for(self, user):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Token {Token.objects.get_or_create(user=user)[0].key}")
        return client


class AuthTests(ChatTestCase):
    def test_register_returns_token(self):
        r = APIClient().post("/api/auth/register/", {"username": "meera", "password": "long-enough-1"})
        self.assertEqual(r.status_code, 201)
        self.assertTrue(r.json()["token"])

    def test_endpoints_need_a_token(self):
        self.assertEqual(APIClient().get("/api/conversations/").status_code, 401)


class DirectChatTests(ChatTestCase):
    def test_same_pair_gets_one_chat_whoever_starts_it(self):
        a = self.client_for(self.anu).post("/api/conversations/direct/", {"username": "ravi"})
        b = self.client_for(self.ravi).post("/api/conversations/direct/", {"username": "anu"})
        self.assertEqual(a.status_code, 201)
        self.assertEqual(b.status_code, 200)
        self.assertEqual(a.json()["id"], b.json()["id"])
        self.assertEqual(a.json()["name"], "ravi")
        self.assertEqual(b.json()["name"], "anu")

    def test_database_refuses_a_second_direct_chat_for_a_pair(self):
        services.get_or_create_direct(self.anu, self.ravi)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Conversation.objects.create(kind="direct", direct_key=Conversation.key_for(self.ravi, self.anu))

    def test_cannot_chat_with_yourself(self):
        r = self.client_for(self.anu).post("/api/conversations/direct/", {"username": "anu"})
        self.assertEqual(r.status_code, 400)


class MessageTests(ChatTestCase):
    def setUp(self):
        super().setUp()
        self.convo, _ = services.get_or_create_direct(self.anu, self.ravi)
        self.url = f"/api/conversations/{self.convo.pk}/messages/"

    def test_send_and_read_history(self):
        anu = self.client_for(self.anu)
        self.assertEqual(anu.post(self.url, {"body": "Hi Ravi"}).status_code, 201)
        self.client_for(self.ravi).post(self.url, {"body": "Hey Anu!"})
        bodies = [m["body"] for m in anu.get(self.url).json()["results"]]
        self.assertEqual(bodies, ["Hi Ravi", "Hey Anu!"])

    def test_empty_message_is_refused(self):
        self.assertEqual(self.client_for(self.anu).post(self.url, {"body": "   "}).status_code, 400)

    def test_outsiders_cannot_read_or_post(self):
        kiran = self.client_for(self.kiran)
        self.assertEqual(kiran.get(self.url).status_code, 404)
        self.assertEqual(kiran.post(self.url, {"body": "hello?"}).status_code, 404)

    def test_history_pages_backwards(self):
        for i in range(35):
            services.send_message(self.convo, self.anu, f"message {i}")
        anu = self.client_for(self.anu)
        first = anu.get(self.url).json()
        self.assertEqual(len(first["results"]), 30)
        self.assertTrue(first["has_more"])
        self.assertEqual(first["results"][-1]["body"], "message 34")
        older = anu.get(self.url, {"before": first["results"][0]["id"]}).json()
        self.assertEqual([m["body"] for m in older["results"]], [f"message {i}" for i in range(5)])
        self.assertFalse(older["has_more"])


class UnreadTests(ChatTestCase):
    def test_unread_counts_and_read_marker(self):
        convo, _ = services.get_or_create_direct(self.anu, self.ravi)
        services.send_message(convo, self.anu, "one")
        services.send_message(convo, self.anu, "two")
        last = services.send_message(convo, self.anu, "three")

        ravi = self.client_for(self.ravi)
        [chat] = ravi.get("/api/conversations/").json()
        self.assertEqual(chat["unread"], 3)
        self.assertEqual(chat["last_message"]["body"], "three")

        # Own messages never count as unread.
        self.assertEqual(self.client_for(self.anu).get("/api/conversations/").json()[0]["unread"], 0)

        r = ravi.post(f"/api/conversations/{convo.pk}/read/", {"message_id": last.pk})
        self.assertEqual(r.status_code, 204)
        self.assertEqual(ravi.get("/api/conversations/").json()[0]["unread"], 0)

    def test_read_marker_never_moves_back(self):
        convo, _ = services.get_or_create_direct(self.anu, self.ravi)
        first = services.send_message(convo, self.anu, "one")
        second = services.send_message(convo, self.anu, "two")
        self.assertTrue(services.mark_read(convo, self.ravi, second.pk))
        self.assertFalse(services.mark_read(convo, self.ravi, first.pk))

    def test_conversations_sorted_by_latest_message(self):
        old, _ = services.get_or_create_direct(self.anu, self.ravi)
        new, _ = services.get_or_create_direct(self.anu, self.kiran)
        services.send_message(new, self.anu, "first")
        services.send_message(old, self.anu, "later")
        ids = [c["id"] for c in self.client_for(self.anu).get("/api/conversations/").json()]
        self.assertEqual(ids, [old.pk, new.pk])


class GroupTests(ChatTestCase):
    def test_create_group(self):
        r = self.client_for(self.anu).post(
            "/api/conversations/group/", {"title": "Weekend trip", "members": ["ravi", "kiran"]}, format="json"
        )
        self.assertEqual(r.status_code, 201)
        self.assertEqual(sorted(r.json()["members"]), ["anu", "kiran", "ravi"])
        self.assertEqual(r.json()["name"], "Weekend trip")


class SearchTests(ChatTestCase):
    def test_full_text_search_uses_stemming_and_membership(self):
        mine, _ = services.get_or_create_direct(self.anu, self.ravi)
        theirs, _ = services.get_or_create_direct(self.ravi, self.kiran)
        services.send_message(mine, self.ravi, "We are meeting at the station tomorrow")
        services.send_message(mine, self.anu, "Bring the tickets")
        services.send_message(theirs, self.kiran, "Secret meeting notes")

        hits = self.client_for(self.anu).get("/api/search/", {"q": "meet"}).json()
        self.assertEqual(len(hits), 1)  # "meeting" matches "meet"; Kiran's chat is not Anu's
        self.assertIn("<b>meeting</b>", hits[0]["snippet"])

    def test_short_queries_are_refused(self):
        self.assertEqual(self.client_for(self.anu).get("/api/search/", {"q": "a"}).status_code, 400)
