from django.urls import path

from . import views

urlpatterns = [
    path("typing/letters/", views.LetterListView.as_view(), name="typing-letters"),
]
