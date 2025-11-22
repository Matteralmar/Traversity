from django import forms
from django.utils import timezone
from authen.models import User, Member

class MemberModelForm(forms.ModelForm):
    # These fields belong to the related User model
    first_name = forms.CharField(max_length=50, required=True)
    last_name = forms.CharField(max_length=50, required=True)
    email = forms.EmailField(required=True)
    role = forms.CharField(max_length=50, required=False)

    class Meta:
        model = Member
        fields = (
            'first_name', 'last_name', 'email', 'role',
            'primary_skill', 'secondary_skill', 'target_role'
        )
        widgets = {
            'last_used': forms.DateInput(attrs={'type': 'date'}),
        }

    def __init__(self, *args, **kwargs):
        request = kwargs.pop("request", None)
        super().__init__(*args, **kwargs)

class MemberImportForm(forms.Form):
    file = forms.FileField(
        label="Select CSV or Excel file",
        help_text="File must contain columns: first_name, last_name, email, role, primary_skill, etc."
    )