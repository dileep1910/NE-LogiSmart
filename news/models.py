
from django.conf import settings
from django.db import models
from django.utils import timezone


class NewsPost(models.Model):

    CATEGORY_CHOICES = [
        ("accident", "Accident"),
        ("landslide", "Landslide"),
        ("natural_disaster", "Natural Disaster"),
        ("road_damage", "Road Damage"),
        ("vehicle_breakdown", "Vehicle Breakdown"),
        ("road_closure", "Road Closure"),
        ("weather_alert", "Weather Alert"),
        ("government_advisory", "Government Advisory"),
        ("general_announcement", "General Announcement"),
        ("other", "Other"),
    ]

    SEVERITY_CHOICES = [
        ("low", "Low"),
        ("moderate", "Moderate"),
        ("high", "High"),
        ("critical", "Critical"),
    ]

    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("published", "Published"),
        ("archived", "Archived"),
    ]

    heading = models.CharField(max_length=250)
    description = models.TextField()

    image = models.ImageField(
        upload_to="news/images/",
        blank=True,
        null=True,
    )

    category = models.CharField(
        max_length=30,
        choices=CATEGORY_CHOICES,
        default="other",
        db_index=True,
    )

    severity = models.CharField(
        max_length=15,
        choices=SEVERITY_CHOICES,
        default="low",
        db_index=True,
    )

    state = models.CharField(max_length=100, blank=True)
    district = models.CharField(max_length=100, blank=True)
    location = models.CharField(max_length=255, blank=True)

    source = models.CharField(max_length=255, blank=True)

    status = models.CharField(
        max_length=15,
        choices=STATUS_CHOICES,
        default="draft",
        db_index=True,
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="news_posts_created",
    )

    published_at = models.DateTimeField(
        blank=True,
        null=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "category"]),
            models.Index(fields=["status", "severity"]),
            models.Index(fields=["state", "district"]),
        ]

    def __str__(self):
        return self.heading

    def publish(self):
        self.status = "published"

        if not self.published_at:
            self.published_at = timezone.now()

        self.save()

    def archive(self):
        self.status = "archived"
        self.save()


class IncidentReport(models.Model):

    STATUS_CHOICES = [
        ("pending", "Pending Verification"),
        ("verified", "Verified"),
        ("rejected", "Rejected"),
    ]

    CATEGORY_CHOICES = NewsPost.CATEGORY_CHOICES

    reported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="incident_reports",
    )

    heading = models.CharField(max_length=250)
    description = models.TextField()

    image = models.ImageField(
        upload_to="news/reports/",
        blank=True,
        null=True,
    )

    category = models.CharField(
        max_length=30,
        choices=CATEGORY_CHOICES,
        default="other",
    )

    state = models.CharField(max_length=100)
    district = models.CharField(max_length=100)
    location = models.CharField(max_length=255, blank=True)

    status = models.CharField(
        max_length=15,
        choices=STATUS_CHOICES,
        default="pending",
        db_index=True,
    )

    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="incident_reports_reviewed",
    )

    review_notes = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.heading} - {self.get_status_display()}"
