
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect, get_object_or_404

from accounts.views import get_user_role, get_dashboard_url
from accounts.models import UserProfile

from .models import ContactMessage


@login_required
def admin_inbox(request):
    if get_user_role(request.user) != UserProfile.ROLE_ADMIN:
        messages.warning(
            request,
            "You do not have permission to access contact messages."
        )
        return redirect(get_dashboard_url(request.user))

    if request.method == "POST":
        message_id = request.POST.get("message_id")
        action = request.POST.get("action")

        contact_message = get_object_or_404(
            ContactMessage,
            pk=message_id
        )

        if action == "mark_read":
            if not contact_message.is_read:
                contact_message.is_read = True
                contact_message.save(update_fields=["is_read"])

            messages.success(request, "Message marked as read.")

        elif action == "delete":
            contact_message.delete()
            messages.success(request, "Contact message deleted successfully.")

        else:
            messages.warning(request, "Invalid action.")

        return redirect("contact_messages:admin_inbox")

    contact_messages = ContactMessage.objects.all()

    context = {
        "contact_messages": contact_messages,
        "total_messages": contact_messages.count(),
        "unread_messages": contact_messages.filter(is_read=False).count(),
    }

    return render(
        request,
        "contact_messages/admin_inbox.html",
        context
    )
