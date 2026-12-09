from django.urls import path

from . import detail_views, space_views, views


app_name = "bands"

urlpatterns = [
    path("", views.index, name="index"),
    path("account/", views.account, name="account"),
    path("bands/", space_views.spaces, name="spaces"),
    path("bands/create/", space_views.create, name="space_create"),
    path("bands/join/", space_views.join, name="space_join"),
    path("bands/<int:space_id>/", space_views.detail, name="space"),
    path("bands/<int:space_id>/invite/", space_views.invite, name="space_invite"),
    path("bands/<int:space_id>/scores/<int:score_id>/add/", space_views.add_score, name="space_add_score"),
    path("bands/<int:space_id>/scores/<int:score_id>/remove/", space_views.remove_score, name="space_remove_score"),
    path("api/scores/", views.scores, name="scores"),
    path("scores/<int:score_id>/", detail_views.detail, name="detail"),
    path("scores/<int:score_id>/preview/", detail_views.preview, name="preview"),
    path("scores/<int:score_id>/thumbnail/", detail_views.pdf_thumbnail, name="pdf_thumbnail"),
    path("scores/<int:score_id>/reaction/<str:kind>/", detail_views.reaction, name="react"),
    path("scores/<int:score_id>/download/", views.download_score, name="download_score"),
    path("api/session/login/", views.sign_in, name="sign_in"),
    path("api/session/register/", views.sign_up, name="sign_up"),
    path("api/session/logout/", views.sign_out, name="sign_out"),
]
