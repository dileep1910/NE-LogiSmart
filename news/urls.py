
from django.urls import path
from . import views

app_name = "news"

urlpatterns = [
    # Public news
    path("", views.news_feed, name="news_feed"),
    path("<int:pk>/", views.news_detail, name="news_detail"),

    # User incident reports
    path("report/submit/", views.submit_incident_report, name="submit_report"),
    path("report/my-reports/", views.my_reports, name="my_reports"),

    # Admin news management
    path("admin/create/", views.create_news, name="create_news"),
    path("admin/edit/<int:pk>/", views.edit_news, name="edit_news"),
    path("admin/archive/<int:pk>/", views.archive_news, name="archive_news"),

    # Admin incident verification
    path("admin/reports/", views.admin_incident_reports, name="admin_reports"),
    path(
        "admin/reports/<int:pk>/review/",
        views.review_incident_report,
        name="review_report",
    ),
    path(
    "admin/reports/<int:pk>/delete/",
    views.delete_incident_report,
    name="delete_report",
    ),
]
