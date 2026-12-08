from django.http import HttpResponse
from django.template import TemplateDoesNotExist
from django.template.loader import render_to_string
from django.views.decorators.http import require_safe


@require_safe
def frontend(request, path=""):
    try:
        return HttpResponse(render_to_string("index.html", request=request))
    except TemplateDoesNotExist:
        return HttpResponse("Service Unavailable.", status=503, content_type="text/plain")
