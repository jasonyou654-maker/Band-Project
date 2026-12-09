from django.urls import path

from . import detail_views, reader_views, space_views, views


app_name = "bands"

urlpatterns = [
    path("", views.home, name="home"),
    path("library/", views.index, name="index"),
    path("bands/login/", views.band_login, name="band_login"),
    path("account/", views.account, name="account"),
    path("bands/", space_views.spaces, name="spaces"),
    path("bands/create/", space_views.create, name="space_create"),
    path("bands/join/", space_views.join, name="space_join"),
    path("bands/<int:space_id>/", space_views.detail, name="space"),
    path("bands/<int:space_id>/invite/", space_views.invite, name="space_invite"),
    path("bands/<int:space_id>/instrument/", space_views.set_instrument, name="space_instrument"),
    path("bands/<int:space_id>/chat/", space_views.send_chat, name="space_chat"),
    path("bands/<int:space_id>/chat/history/", space_views.chat_history, name="space_chat_history"),
    path("bands/<int:space_id>/charts/new/", space_views.chart, name="space_chart_new"),
    path("bands/<int:space_id>/charts/<int:chart_id>/", space_views.chart, name="space_chart"),
    path("bands/<int:space_id>/charts/<int:chart_id>/read/", reader_views.reader, name="space_reader_start"),
    path("bands/<int:space_id>/charts/<int:chart_id>/read/<int:page>/", reader_views.reader, name="space_reader"),
    path("bands/<int:space_id>/charts/<int:chart_id>/pages/<int:revision>/<int:page>/", reader_views.pdf_page, name="space_pdf_page"),
    path("bands/<int:space_id>/charts/<int:chart_id>/notes/<int:note_id>/remove/", reader_views.remove_note, name="space_note_remove"),
    path("bands/<int:space_id>/charts/<int:chart_id>/preview/", space_views.chart_file, name="space_chart_preview"),
    path("bands/<int:space_id>/charts/<int:chart_id>/download/", space_views.chart_file, {"attachment": True}, name="space_chart_download"),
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
