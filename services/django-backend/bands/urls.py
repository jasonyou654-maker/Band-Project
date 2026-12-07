from django.urls import path

from . import views


app_name = "bands"

urlpatterns = [
    path("", views.index, name="index"),
    path("api/scores/", views.scores, name="scores"),
    path("scores/<int:score_id>/download/", views.download_score, name="download_score"),
    path("api/session/login/", views.sign_in, name="sign_in"),
    path("api/session/register/", views.sign_up, name="sign_up"),
    path("api/session/logout/", views.sign_out, name="sign_out"),
]
