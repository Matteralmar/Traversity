import random
from django.core.mail import send_mail
from django.shortcuts import render, reverse, get_object_or_404
from django.views import generic
from django.contrib.auth.mixins import LoginRequiredMixin
from authen.models import *
from .forms import *
from .mixins import *
from django.db.models import Q
import random
from django.utils.text import slugify
import pandas as pd
from django.shortcuts import redirect
from django.contrib import messages
from django.views import View

class MemberImportView(OrganizerAndLoginRequiredMixin, View):
    template_name = "administration/member_import.html"

    def get(self, request):
        form = MemberImportForm()
        return render(request, self.template_name, {"form": form})

    def post(self, request):
        form = MemberImportForm(request.POST, request.FILES)
        if form.is_valid():
            file = form.cleaned_data['file']

            # Read file with pandas
            try:
                if file.name.endswith('.csv'):
                    df = pd.read_csv(file)
                else:
                    messages.error(request, "Unsupported file type.")
                    return redirect("administration:member-import")
            except Exception as e:
                messages.error(request, f"Error reading file: {e}")
                return redirect("administration:member-import")

            created_count = 0
            for _, row in df.iterrows():
                email = row.get('email')
                if not email or User.objects.filter(email=email).exists():
                    continue  # skip duplicates or empty emails

                user = User.objects.create_user(
                    username=f"{row.get('first_name', '').lower()}_{row.get('last_name', '').lower()}",
                    email=email,
                    first_name=row.get('first_name', ''),
                    last_name=row.get('last_name', ''),
                    role=row.get('role', 'developer'),
                    password=f"pass{random.randint(1000,9999)}",
                    is_organizer=False,
                )

                Member.objects.create(
                    user=user,
                    organisation=request.user.account,
                    primary_skill=row.get('primary_skill', ''),
                    secondary_skill=row.get('secondary', ''),
                    target_role=row.get('target_role', ''),
                )

                created_count += 1

            messages.success(request, f"{created_count} members successfully imported.")
            return redirect("administration:member-list")

        return render(request, self.template_name, {"form": form})


class MemberListView(OrganizerAndLoginRequiredMixin, generic.ListView):
    template_name = "administration/member_list.html"
    context_object_name = "members"

    def get_queryset(self):
        user = self.request.user
        user = User.objects.filter(member__organisation=user.account)
        return user


class MemberCreateView(OrganizerAndLoginRequiredMixin, generic.CreateView):
    template_name = "administration/member_create.html"
    form_class = MemberModelForm

    def get_form_kwargs(self, **kwargs):
        kwargs = super().get_form_kwargs(**kwargs)
        kwargs.update({
            "request": self.request
        })
        return kwargs

    def get_success_url(self):
        return reverse("administration:member-list")

    def form_valid(self, form):
        # --- Create related User ---
        user = User(
            first_name=form.cleaned_data['first_name'],
            last_name=form.cleaned_data['last_name'],
            email=form.cleaned_data['email'],
            role=form.cleaned_data['role'],
            is_organizer=False,
        )

        # Auto-generate username (lowercased "name_surname")
        base_username = slugify(f"{user.first_name}_{user.last_name}").lower()
        username = base_username
        counter = 1
        while User.objects.filter(username=username).exists():
            username = f"{base_username}{counter}"
            counter += 1
        user.username = username

        # Random password
        user.set_password(f"{random.randint(100000, 999999)}")
        user.save()

        # --- Create Member ---
        member = form.save(commit=False)
        member.user = user
        member.organisation = self.request.user.account
        member.save()

        # --- Send email ---
        send_mail(
            subject="Tracer: You are invited to be a member",
            message=(
                "You were added as a member of a team. "
                "Please reset your password with your email and login to start your work."
            ),
            from_email="noreply@mg.mytrac-api.xyz",
            recipient_list=[user.email],
        )

        return super().form_valid(form)

class MemberDetailView(OrganizerAndLoginRequiredMixin, generic.DetailView):
    template_name = "administration/member_detail.html"
    context_object_name = "member"

    def get_queryset(self):
        user = self.request.user
        user = User.objects.filter(member__organisation=user.account)
        return user

class MemberUpdateView(OrganizerAndLoginRequiredMixin, generic.UpdateView):
    template_name = "administration/member_update.html"
    form_class = MemberModelForm
    context_object_name = "member"

    def get_form_kwargs(self, **kwargs):
        kwargs = super().get_form_kwargs(**kwargs)
        kwargs.update({"request": self.request})
        return kwargs

    def get_context_data(self, **kwargs):
        user = User.objects.get(pk=self.kwargs["pk"])
        context = super().get_context_data(**kwargs)
        context["user"] = user
        return context

    def get_initial(self):
        initial = super().get_initial()
        user = User.objects.get(pk=self.kwargs["pk"])
        member = getattr(user, "member", None)
        if member:
            initial.update({
                "primary_skill": member.primary_skill,
                "secondary_skill": member.secondary_skill,
                "target_role": member.target_role,
            })
        return initial

    def form_valid(self, form):
        usr = User.objects.get(pk=self.kwargs["pk"])
        member = getattr(usr, "member", None)

        # Update User role if changed
        role = form.cleaned_data.get("role")
        if role and role != usr.role:
            usr.role = role
            usr.save()

    # ✅ Update Member fields
        if member:
            member.primary_skill = form.cleaned_data.get("primary_skill")
            member.secondary_skill = form.cleaned_data.get("secondary_skill")
            member.target_role = form.cleaned_data.get("target_role")
            member.save()

        return super().form_valid(form)


    def get_queryset(self):
        user = self.request.user
        return User.objects.filter(member__organisation=user.account)

    def get_success_url(self):
        return reverse("administration:member-list")

class MemberDeleteView(OrganizerAndLoginRequiredMixin, generic.DeleteView):
    template_name = "administration/member_delete.html"
    context_object_name = "member"

    def get_success_url(self):
        return reverse("administration:member-list")

    def get_queryset(self):
        user = self.request.user
        user = User.objects.filter(member__organisation=user.account)
        return user