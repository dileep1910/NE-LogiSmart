
import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import (
    authenticate,
    get_user_model,
    login,
    logout,
)
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.db import transaction
from django.db.models import Avg, Count, Sum
from django.db.models.functions import TruncDate
from django.shortcuts import render, redirect
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import RegisterForm
from .models import UserProfile

from logistics.models import Route, RouteSearchHistory, SavedRoute
from news.models import NewsPost, IncidentReport


ADMIN_CODE_MAX_ATTEMPTS = 5
ADMIN_CODE_WINDOW_SECONDS = 15 * 60


# ==========================================
# ROLE AND DASHBOARD HELPERS
# ==========================================

def get_user_role(user):
    """Return the application role of a user."""
    try:
        return user.profile.role
    except UserProfile.DoesNotExist:
        return UserProfile.ROLE_USER


def get_dashboard_url(user):
    """Return the appropriate dashboard URL."""
    if get_user_role(user) == UserProfile.ROLE_ADMIN:
        return "accounts:admin_dashboard"

    return "accounts:user_dashboard"


# ==========================================
# ADMIN REGISTRATION RATE LIMITING
# ==========================================

def get_client_ip(request):
    return request.META.get("REMOTE_ADDR", "unknown")


def get_admin_attempt_key(request):
    ip_address = get_client_ip(request)

    hashed_ip = hashlib.sha256(
        ip_address.encode("utf-8")
    ).hexdigest()

    return f"admin_registration_attempts_{hashed_ip}"


# ==========================================
# ANALYTICS HELPERS
# ==========================================

def get_daily_counts(queryset, date_field, start_date, end_date):
    """
    Return daily record counts for a date range.
    Missing dates are included with a zero count.
    """
    results = (
        queryset
        .filter(**{
            f"{date_field}__date__range": (start_date, end_date)
        })
        .annotate(day=TruncDate(date_field))
        .values("day")
        .annotate(total=Count("id"))
        .order_by("day")
    )

    count_map = {
        item["day"]: item["total"]
        for item in results
    }

    labels = []
    values = []

    current_date = start_date

    while current_date <= end_date:
        labels.append(current_date.strftime("%d %b"))
        values.append(count_map.get(current_date, 0))
        current_date += timedelta(days=1)

    return {
        "labels": labels,
        "values": values,
    }


def get_grouped_chart_data(queryset, field):
    """Return labels and counts for a grouped chart."""
    results = (
        queryset
        .values(field)
        .annotate(total=Count("id"))
        .order_by("-total")
    )

    return {
        "labels": [
            str(item[field] or "Unknown")
            for item in results
        ],
        "values": [
            item["total"]
            for item in results
        ],
    }


# ==========================================
# ADMIN ANALYTICS
# ==========================================

def get_admin_analytics():
    """Build database-backed analytics for the admin dashboard."""

    User = get_user_model()

    today = timezone.localdate()
    now = timezone.now()

    start_date = today - timedelta(days=13)
    active_since = now - timedelta(days=30)

    # --------------------------------------
    # PLATFORM OVERVIEW
    # --------------------------------------

    total_users = User.objects.count()

    active_users = User.objects.filter(
        last_login__gte=active_since
    ).count()

    total_route_searches = RouteSearchHistory.objects.count()
    total_saved_routes = SavedRoute.objects.count()
    total_route_records = Route.objects.count()

    total_news = NewsPost.objects.count()

    published_news = NewsPost.objects.filter(
        status="published"
    ).count()

    draft_news = NewsPost.objects.filter(
        status="draft"
    ).count()

    archived_news = NewsPost.objects.filter(
        status="archived"
    ).count()

    total_incident_reports = IncidentReport.objects.count()

    pending_incidents = IncidentReport.objects.filter(
        status="pending"
    ).count()

    verified_incidents = IncidentReport.objects.filter(
        status="verified"
    ).count()

    rejected_incidents = IncidentReport.objects.filter(
        status="rejected"
    ).count()

    # --------------------------------------
    # ROUTE SEARCH ANALYTICS
    # --------------------------------------

    daily_searches = get_daily_counts(
        RouteSearchHistory.objects.all(),
        "searched_at",
        start_date,
        today,
    )

    preference_chart = get_grouped_chart_data(
        RouteSearchHistory.objects.all(),
        "selected_preference",
    )

    popular_routes = (
        RouteSearchHistory.objects
        .values(
            "source__name",
            "destination__name",
        )
        .annotate(total=Count("id"))
        .order_by("-total")[:5]
    )

    popular_routes_data = [
        {
            "source": item["source__name"] or "Unknown",
            "destination": item["destination__name"] or "Unknown",
            "searches": item["total"],
        }
        for item in popular_routes
    ]

    total_estimated_cost = (
        RouteSearchHistory.objects.aggregate(
            total=Sum("estimated_total_cost")
        )["total"] or 0
    )

    average_cargo_weight = (
        RouteSearchHistory.objects.aggregate(
            average=Avg("cargo_weight_kg")
        )["average"] or 0
    )

    vehicle_popularity = (
        RouteSearchHistory.objects
        .exclude(vehicle_name_snapshot="")
        .values("vehicle_name_snapshot")
        .annotate(total=Count("id"))
        .order_by("-total")[:5]
    )

    vehicle_chart = {
        "labels": [
            item["vehicle_name_snapshot"]
            for item in vehicle_popularity
        ],
        "values": [
            item["total"]
            for item in vehicle_popularity
        ],
    }

    # --------------------------------------
    # USER REGISTRATION ANALYTICS
    # --------------------------------------

    daily_registrations = get_daily_counts(
        User.objects.all(),
        "date_joined",
        start_date,
        today,
    )

    # --------------------------------------
    # NEWS ANALYTICS
    # --------------------------------------

    news_category_chart = get_grouped_chart_data(
        NewsPost.objects.all(),
        "category",
    )

    news_severity_chart = get_grouped_chart_data(
        NewsPost.objects.filter(status="published"),
        "severity",
    )

    # --------------------------------------
    # INCIDENT ANALYTICS
    # --------------------------------------

    incident_status_chart = get_grouped_chart_data(
        IncidentReport.objects.all(),
        "status",
    )

    incident_category_chart = get_grouped_chart_data(
        IncidentReport.objects.all(),
        "category",
    )

    # --------------------------------------
    # DASHBOARD CONTEXT
    # --------------------------------------

    return {
        "analytics": {
            "total_users": total_users,
            "active_users": active_users,

            "total_route_searches": total_route_searches,
            "total_saved_routes": total_saved_routes,
            "total_route_records": total_route_records,

            "total_news": total_news,
            "published_news": published_news,
            "draft_news": draft_news,
            "archived_news": archived_news,

            "total_incident_reports": total_incident_reports,
            "pending_incidents": pending_incidents,
            "verified_incidents": verified_incidents,
            "rejected_incidents": rejected_incidents,

            "total_estimated_cost": round(
                float(total_estimated_cost), 2
            ),

            "average_cargo_weight": round(
                float(average_cargo_weight), 2
            ),
        },

        "daily_searches": daily_searches,
        "daily_registrations": daily_registrations,

        "preference_chart": preference_chart,
        "vehicle_chart": vehicle_chart,

        "popular_routes": popular_routes_data,

        "news_category_chart": news_category_chart,
        "news_severity_chart": news_severity_chart,

        "incident_status_chart": incident_status_chart,
        "incident_category_chart": incident_category_chart,

        "analytics_period_start": start_date,
        "analytics_period_end": today,
    }


# ==========================================
# REGISTRATION
# ==========================================

def register(request):
    if request.user.is_authenticated:
        return redirect(get_dashboard_url(request.user))

    if request.method == "POST":
        form = RegisterForm(request.POST)

        if form.is_valid():
            selected_role = form.cleaned_data["role"]

            if selected_role == UserProfile.ROLE_ADMIN:
                attempt_key = get_admin_attempt_key(request)
                attempts = cache.get(attempt_key, 0)

                if attempts >= ADMIN_CODE_MAX_ATTEMPTS:
                    form.add_error(
                        "admin_code",
                        "Too many failed attempts. "
                        "Please try again after 15 minutes."
                    )

                else:
                    submitted_code = form.cleaned_data.get(
                        "admin_code", ""
                    )

                    configured_code = getattr(
                        settings,
                        "ADMIN_REGISTRATION_CODE",
                        None,
                    )

                    if not configured_code:
                        form.add_error(
                            None,
                            "Admin registration is temporarily unavailable."
                        )

                    elif not secrets.compare_digest(
                        submitted_code,
                        configured_code,
                    ):
                        cache.add(
                            attempt_key,
                            0,
                            timeout=ADMIN_CODE_WINDOW_SECONDS,
                        )
                        cache.incr(attempt_key)

                        form.add_error(
                            "admin_code",
                            "Invalid Admin registration code."
                        )

                    else:
                        cache.delete(attempt_key)

            if form.is_valid():
                with transaction.atomic():
                    user = form.save(commit=False)
                    user.save()

                    UserProfile.objects.create(
                        user=user,
                        role=selected_role,
                    )

                login(request, user)

                messages.success(
                    request,
                    "Your account has been created successfully!",
                )

                return redirect(get_dashboard_url(user))

    else:
        form = RegisterForm()

    return render(
        request,
        "accounts/register.html",
        {"form": form},
    )


# ==========================================
# LOGIN
# ==========================================

def login_view(request):
    if request.user.is_authenticated:
        return redirect(get_dashboard_url(request.user))

    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")

        user = authenticate(
            request,
            username=username,
            password=password,
        )

        if user is not None:
            login(request, user)

            messages.success(
                request,
                f"Welcome back, {user.username}!",
            )

            return redirect(get_dashboard_url(user))

        messages.error(
            request,
            "Invalid username or password."
        )

    return render(request, "accounts/login.html")


# ==========================================
# USER DASHBOARD
# ==========================================

@login_required
def user_dashboard(request):

    if get_user_role(request.user) != UserProfile.ROLE_USER:
        messages.warning(
            request,
            "You do not have permission to access that dashboard."
        )
        return redirect(get_dashboard_url(request.user))

    return render(
        request,
        "accounts/user_dashboard.html",
    )


# ==========================================
# ADMIN DASHBOARD
# ==========================================

@login_required
def admin_dashboard(request):

    if get_user_role(request.user) != UserProfile.ROLE_ADMIN:
        messages.warning(
            request,
            "You do not have permission to access that dashboard."
        )
        return redirect(get_dashboard_url(request.user))

    context = get_admin_analytics()

    return render(
        request,
        "accounts/admin_dashboard.html",
        context,
    )


# ==========================================
# LOGOUT
# ==========================================

@require_POST
def logout_view(request):
    logout(request)

    messages.success(
        request,
        "You have been logged out successfully."
    )

    return redirect("home")
