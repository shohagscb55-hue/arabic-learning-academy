from django.urls import path

from . import views

urlpatterns = [
    path("typing/letters/", views.LetterListView.as_view(), name="typing-letters"),
    path("typing/words/lookup/", views.WordLookupView.as_view(), name="typing-word-lookup"),
]
