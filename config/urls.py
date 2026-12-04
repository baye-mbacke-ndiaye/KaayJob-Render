
from django.contrib import admin
from django.urls import path, include
from django.contrib.sitemaps.views import sitemap

from offres.sitemaps import StaticViewSitemap, OffreSitemap
from offres import views

sitemaps = {
    "pages": StaticViewSitemap,
    "offres": OffreSitemap,
}

urlpatterns = [
    path("admin/", admin.site.urls),
    path("robots.txt", views.robots_txt, name="robots_txt"),
    path("", include("offres.urls")),
    path(
        "sitemap.xml",
        sitemap,
        {"sitemaps": sitemaps},
        name="django.contrib.sitemaps.views.sitemap",
    ),
]

handler404 = "offres.views.erreur_404"
handler500 = "offres.views.erreur_500"
