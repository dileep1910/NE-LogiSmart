
import logging

from django.conf import settings
from django.contrib import messages
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from django.core.mail import EmailMessage
from django.shortcuts import render, redirect

from contact_messages.models import ContactMessage


logger = logging.getLogger(__name__)


def home(request):

    if request.method == "POST" and request.POST.get("contact_form") == "1":

        name = request.POST.get("name", "").strip()
        email = request.POST.get("email", "").strip()
        subject = request.POST.get("subject", "").strip()
        message = request.POST.get("message", "").strip()

        if not all([name, email, subject, message]):
            messages.error(
                request,
                "Please complete all contact form fields."
            )
            return redirect("/?public=1#contact")

        if (
            len(name) > 100
            or len(email) > 254
            or len(subject) > 200
            or len(message) > 5000
        ):
            messages.error(
                request,
                "One or more fields exceed the allowed length."
            )
            return redirect("/?public=1#contact")

        try:
            validate_email(email)
        except ValidationError:
            messages.error(
                request,
                "Please enter a valid email address."
            )
            return redirect("/?public=1#contact")

        # Save contact message in database
        contact_message = ContactMessage.objects.create(
            name=name,
            email=email,
            subject=subject,
            message=message,
        )

        email_subject = f"NE-LogiSmart Contact: {subject}"

        email_body = (
            "You have received a new contact message "
            "through NE-LogiSmart.\n\n"
            f"Name: {name}\n"
            f"Email: {email}\n"
            f"Subject: {subject}\n\n"
            "Message:\n"
            f"{message}\n\n"
            f"Database Message ID: {contact_message.pk}"
        )

        try:

            if (
                not settings.EMAIL_HOST_USER
                or not settings.EMAIL_HOST_PASSWORD
            ):
                raise ValueError(
                    "Email credentials are not configured."
                )

            # EmailMessage supports the reply_to parameter
            email_message = EmailMessage(
                subject=email_subject,
                body=email_body,
                from_email=settings.DEFAULT_FROM_EMAIL,
                to=[settings.CONTACT_EMAIL],
                reply_to=[email],
            )

            email_message.send(fail_silently=False)

            messages.success(
                request,
                "Thank you! Your message has been submitted "
                "and an email notification has been sent."
            )

        except Exception:

            logger.exception(
                "Failed to send NE-LogiSmart contact email. "
                "Database Message ID: %s",
                contact_message.pk
            )

            messages.warning(
                request,
                "Your message was saved successfully, but the "
                "email notification could not be sent. "
                "Please try again later."
            )

        return redirect("/?public=1#contact")

    if request.GET.get("public") == "1":
        return render(request, "home.html")

    if not request.user.is_authenticated:
        return render(request, "home.html")

    profile = getattr(request.user, "profile", None)

    if profile and profile.role == "ADMIN":
        return redirect("accounts:admin_dashboard")

    return redirect("accounts:user_dashboard")
