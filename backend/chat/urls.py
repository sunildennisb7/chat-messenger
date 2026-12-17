from django.urls import path
from rest_framework.authtoken.views import obtain_auth_token

from . import api

urlpatterns = [
    path("auth/register/", api.register),
    path("auth/token/", obtain_auth_token),
    path("conversations/", api.ConversationList.as_view()),
    path("conversations/direct/", api.start_direct),
    path("conversations/group/", api.create_group),
    path("conversations/<int:pk>/messages/", api.messages),
    path("conversations/<int:pk>/read/", api.mark_read),
    path("search/", api.search),
]
