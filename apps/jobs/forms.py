from django import forms

from .models import CoverLetter, Job


class _Styled:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for f in self.fields.values():
            f.widget.attrs.setdefault("class", "input")


class JobForm(_Styled, forms.ModelForm):
    class Meta:
        model = Job
        fields = ["role", "company", "url", "status", "follow_up", "document", "description", "notes"]
        labels = {"role": "Job title", "url": "Link to the job post", "follow_up": "Follow up on",
                  "document": "Resume version sent", "description": "Job description"}
        help_texts = {"description": "Paste the post so you can tailor a version for it later.",
                      "follow_up": "We show it on the card so you don't forget."}
        widgets = {"follow_up": forms.DateInput(attrs={"type": "date"}),
                   "description": forms.Textarea(attrs={"rows": 6}), "notes": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        from apps.documents.models import Document

        self.fields["document"].queryset = Document.objects.filter(owner=user)
        self.fields["document"].required = False
        self.fields["description"].max_length = 20000


class CoverLetterForm(_Styled, forms.ModelForm):
    class Meta:
        model = CoverLetter
        fields = ["title", "recipient", "greeting", "body", "closing"]
        labels = {"title": "Name (only you see this)", "recipient": "To", "body": "Letter"}
        widgets = {"recipient": forms.Textarea(attrs={"rows": 3}), "body": forms.Textarea(attrs={"rows": 16})}
        help_texts = {"recipient": "Name, team and company, one per line.",
                      "body": "Square brackets mark things only you know. Replace every one before you send it."}
