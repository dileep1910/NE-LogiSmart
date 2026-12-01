
from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import UserProfile

from .models import NewsPost, IncidentReport


# =====================================================
# ROLE AND PERMISSION HELPERS
# =====================================================

def is_admin(user):
    if not user.is_authenticated:
        return False

    try:
        return user.profile.role == UserProfile.ROLE_ADMIN
    except UserProfile.DoesNotExist:
        return False


def admin_required(view_func):
    @wraps(view_func)
    @login_required
    def wrapper(request, *args, **kwargs):
        if not is_admin(request.user):
            messages.error(
                request,
                "You do not have permission to perform this action."
            )
            return redirect("news:news_feed")

        return view_func(request, *args, **kwargs)

    return wrapper


# =====================================================
# PUBLIC NEWS FEED
# =====================================================

def news_feed(request):
    posts = NewsPost.objects.filter(
        status="published"
    ).order_by("-published_at", "-created_at")

    return render(
        request,
        "news/news_feed.html",
        {"news_posts": posts},
    )


# =====================================================
# NEWS DETAIL
# =====================================================

def news_detail(request, pk):
    post = get_object_or_404(
        NewsPost,
        pk=pk,
        status="published",
    )

    return render(
        request,
        "news/news_detail.html",
        {"post": post},
    )


# =====================================================
# USER INCIDENT REPORT SUBMISSION
# =====================================================

@login_required
def submit_incident_report(request):

    if is_admin(request.user):
        messages.warning(
            request,
            "Administrators should manage incidents through the admin panel."
        )
        return redirect("news:news_feed")

    if request.method == "POST":

        heading = request.POST.get("heading", "").strip()
        description = request.POST.get("description", "").strip()
        category = request.POST.get("category", "other")
        state = request.POST.get("state", "").strip()
        district = request.POST.get("district", "").strip()
        location = request.POST.get("location", "").strip()
        image = request.FILES.get("image")

        valid_categories = dict(IncidentReport.CATEGORY_CHOICES)

        if not all([heading, description, state, district]):
            messages.error(
                request,
                "Please fill in all required fields."
            )

        elif len(heading) > 250:
            messages.error(
                request,
                "The heading cannot exceed 250 characters."
            )

        elif category not in valid_categories:
            messages.error(
                request,
                "Please select a valid incident category."
            )

        else:
            IncidentReport.objects.create(
                reported_by=request.user,
                heading=heading,
                description=description,
                category=category,
                state=state,
                district=district,
                location=location,
                image=image,
                status="pending",
            )

            messages.success(
                request,
                "Your incident report has been submitted "
                "and is awaiting admin verification."
            )

            return redirect("news:my_reports")

    return render(
        request,
        "news/submit_report.html",
        {
            "categories": IncidentReport.CATEGORY_CHOICES,
        },
    )


# =====================================================
# USER'S OWN INCIDENT REPORTS
# =====================================================

@login_required
def my_reports(request):

    reports = IncidentReport.objects.filter(
        reported_by=request.user
    ).order_by("-created_at")

    return render(
        request,
        "news/my_reports.html",
        {"reports": reports},
    )


# =====================================================
# ADMIN: CREATE NEWS
# =====================================================

@admin_required
def create_news(request):

    if request.method == "POST":

        heading = request.POST.get("heading", "").strip()
        description = request.POST.get("description", "").strip()
        category = request.POST.get("category", "other")
        severity = request.POST.get("severity", "low")
        state = request.POST.get("state", "").strip()
        district = request.POST.get("district", "").strip()
        location = request.POST.get("location", "").strip()
        source = request.POST.get("source", "").strip()
        status = request.POST.get("status", "draft")
        image = request.FILES.get("image")

        valid_categories = dict(NewsPost.CATEGORY_CHOICES)
        valid_severities = dict(NewsPost.SEVERITY_CHOICES)
        valid_statuses = dict(NewsPost.STATUS_CHOICES)

        if not heading or not description:
            messages.error(
                request,
                "Heading and description are required."
            )

        elif len(heading) > 250:
            messages.error(
                request,
                "The heading cannot exceed 250 characters."
            )

        elif category not in valid_categories:
            messages.error(request, "Invalid news category.")

        elif severity not in valid_severities:
            messages.error(request, "Invalid severity level.")

        elif status not in valid_statuses:
            messages.error(request, "Invalid publication status.")

        else:
            published_at = (
                timezone.now() if status == "published" else None
            )

            NewsPost.objects.create(
                heading=heading,
                description=description,
                category=category,
                severity=severity,
                state=state,
                district=district,
                location=location,
                source=source,
                image=image,
                status=status,
                created_by=request.user,
                published_at=published_at,
            )

            messages.success(
                request,
                "News post created successfully."
            )

            return redirect("news:news_feed")

    return render(
        request,
        "news/create_news.html",
        {
            "categories": NewsPost.CATEGORY_CHOICES,
            "severities": NewsPost.SEVERITY_CHOICES,
            "statuses": NewsPost.STATUS_CHOICES,
        },
    )


# =====================================================
# ADMIN: EDIT NEWS
# =====================================================

@admin_required
def edit_news(request, pk):

    post = get_object_or_404(NewsPost, pk=pk)

    if request.method == "POST":

        heading = request.POST.get("heading", "").strip()
        description = request.POST.get("description", "").strip()
        category = request.POST.get("category", "other")
        severity = request.POST.get("severity", "low")
        state = request.POST.get("state", "").strip()
        district = request.POST.get("district", "").strip()
        location = request.POST.get("location", "").strip()
        source = request.POST.get("source", "").strip()
        status = request.POST.get("status", "draft")

        valid_categories = dict(NewsPost.CATEGORY_CHOICES)
        valid_severities = dict(NewsPost.SEVERITY_CHOICES)
        valid_statuses = dict(NewsPost.STATUS_CHOICES)

        if not heading or not description:
            messages.error(
                request,
                "Heading and description are required."
            )

        elif len(heading) > 250:
            messages.error(
                request,
                "The heading cannot exceed 250 characters."
            )

        elif category not in valid_categories:
            messages.error(request, "Invalid category.")

        elif severity not in valid_severities:
            messages.error(request, "Invalid severity.")

        elif status not in valid_statuses:
            messages.error(request, "Invalid status.")

        else:
            post.heading = heading
            post.description = description
            post.category = category
            post.severity = severity
            post.state = state
            post.district = district
            post.location = location
            post.source = source

            if status == "published" and not post.published_at:
                post.published_at = timezone.now()

            post.status = status

            new_image = request.FILES.get("image")

            if new_image:
                post.image = new_image

            post.save()

            messages.success(
                request,
                "News post updated successfully."
            )

            return redirect("news:news_feed")

    return render(
        request,
        "news/edit_news.html",
        {
            "post": post,
            "categories": NewsPost.CATEGORY_CHOICES,
            "severities": NewsPost.SEVERITY_CHOICES,
            "statuses": NewsPost.STATUS_CHOICES,
        },
    )


# =====================================================
# ADMIN: ARCHIVE NEWS
# =====================================================

@admin_required
@require_POST
def archive_news(request, pk):

    post = get_object_or_404(NewsPost, pk=pk)

    post.archive()

    messages.success(
        request,
        "News post archived successfully."
    )

    return redirect("news:news_feed")


# =====================================================
# ADMIN: VIEW INCIDENT REPORTS
# =====================================================

@admin_required
def admin_incident_reports(request):

    reports = IncidentReport.objects.select_related(
        "reported_by",
        "reviewed_by",
    ).order_by("-created_at")

    status = request.GET.get("status")

    if status in dict(IncidentReport.STATUS_CHOICES):
        reports = reports.filter(status=status)

    return render(
        request,
        "news/admin_reports.html",
        {"reports": reports},
    )


# =====================================================
# ADMIN: VERIFY OR REJECT INCIDENT REPORT
# =====================================================

@admin_required
@require_POST
def review_incident_report(request, pk):

    report = get_object_or_404(
        IncidentReport,
        pk=pk,
    )

    if report.status != "pending":
        messages.warning(
            request,
            "This incident report has already been reviewed."
        )
        return redirect("news:admin_reports")

    decision = request.POST.get("decision")
    review_notes = request.POST.get("review_notes", "").strip()

    if decision not in ["verified", "rejected"]:
        messages.error(
            request,
            "Invalid verification decision."
        )
        return redirect("news:admin_reports")

    report.status = decision
    report.reviewed_by = request.user
    report.review_notes = review_notes
    report.reviewed_at = timezone.now()

    report.save(
        update_fields=[
            "status",
            "reviewed_by",
            "review_notes",
            "reviewed_at",
        ]
    )

    messages.success(
        request,
        f"Incident report {decision} successfully."
    )

    return redirect("news:admin_reports")


# =====================================================
# ADMIN: DELETE INCIDENT REPORT
# =====================================================

@admin_required
@require_POST
def delete_incident_report(request, pk):

    report = get_object_or_404(
        IncidentReport,
        pk=pk,
    )

    report_heading = report.heading

    # Delete the incident from the database.
    report.delete()

    messages.success(
        request,
        f'Incident report "{report_heading}" deleted successfully.'
    )

    return redirect("news:admin_reports")
