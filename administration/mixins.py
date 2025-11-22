from django.contrib.auth.mixins import AccessMixin
from django.shortcuts import redirect
from authen.models import *

class OrganizerAndLoginRequiredMixin(AccessMixin):
    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated or not request.user.is_organizer:
            return redirect("administration:member-list")
        return super().dispatch(request, *args, **kwargs)