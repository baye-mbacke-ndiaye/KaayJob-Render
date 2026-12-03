
from django.contrib.sitemaps import Sitemap
from django.urls import reverse
from django.utils import timezone

from .models import Offre


class StaticViewSitemap(Sitemap):
    changefreq = "weekly"
    priority = 0.8

    def items(self):
        return ["rechercher_offres", "contact"]

    def location(self, item):
        return reverse(item)


class OffreSitemap(Sitemap):
    changefreq = "daily"
    priority = 0.9

    def items(self):
        return Offre.objects.filter(
            statut="ouverte",
            date_limite__gte=timezone.localdate()
        ).order_by("pk")

    def location(self, obj):
        return reverse("detail_offre", args=[obj.pk])
