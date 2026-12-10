from django.urls import path

from . import views

app_name = "b2b"

urlpatterns = [
    path("", views.landing, name="landing"),
    path("lang/<str:lang>/", views.set_lang, name="set_lang"),
    path("rfq/", views.rfq_new, name="rfq_new"),
    path("rfq/thanks/", views.rfq_thanks, name="rfq_thanks"),
    path("opportunities/", views.opportunities, name="opportunities"),
    path("network/", views.network_list, name="network_list"),
    path("network/profile/", views.profile_edit, name="profile_edit"),
    path("network/profile/documents/add/", views.document_add, name="document_add"),
    path("network/profile/documents/<int:pk>/delete/", views.document_delete, name="document_delete"),
    path("network/<slug:slug>/", views.network_detail, name="network_detail"),
]
