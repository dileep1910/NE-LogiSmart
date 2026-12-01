
from django.contrib import admin
from .models import NewsPost, IncidentReport


@admin.register(NewsPost)
class NewsPostAdmin(admin.ModelAdmin):

    list_display = (
        "heading",
        "category",
        "severity",
        "state",
        "district",
        "status",
        "created_by",
        "created_at",
        "published_at",
    )

    list_filter = (
        "status",
        "category",
        "severity",
        "state",
        "created_at",
    )

    search_fields = (
        "heading",
        "description",
        "state",
        "district",
        "location",
        "source",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
        "published_at",
    )

    list_per_page = 25

    date_hierarchy = "created_at"

    fieldsets = (
        ("News Information", {
            "fields": (
                "heading",
                "description",
                "image",
                "category",
                "severity",
            )
        }),
        ("Location Information", {
            "fields": (
                "state",
                "district",
                "location",
            )
        }),
        ("Publication Information", {
            "fields": (
                "source",
                "status",
                "created_by",
                "published_at",
            )
        }),
        ("Timestamps", {
            "fields": (
                "created_at",
                "updated_at",
            )
        }),
    )


@admin.register(IncidentReport)
class IncidentReportAdmin(admin.ModelAdmin):

    list_display = (
        "heading",
        "category",
        "state",
        "district",
        "reported_by",
        "status",
        "created_at",
        "reviewed_by",
    )

    list_filter = (
        "status",
        "category",
        "state",
        "created_at",
    )

    search_fields = (
        "heading",
        "description",
        "state",
        "district",
        "location",
        "reported_by__username",
    )

    readonly_fields = (
        "reported_by",
        "created_at",
        "reviewed_at",
    )

    list_per_page = 25

    date_hierarchy = "created_at"

    fieldsets = (
        ("Report Information", {
            "fields": (
                "heading",
                "description",
                "image",
                "category",
            )
        }),
        ("Location", {
            "fields": (
                "state",
                "district",
                "location",
            )
        }),
        ("Verification", {
            "fields": (
                "status",
                "reviewed_by",
                "review_notes",
                "reviewed_at",
            )
        }),
        ("Submission Details", {
            "fields": (
                "reported_by",
                "created_at",
            )
        }),
    )
