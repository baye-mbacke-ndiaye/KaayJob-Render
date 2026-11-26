from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("offres.urls")),
]

handler404 = "offres.views.erreur_404"
handler500 = "offres.views.erreur_500"
