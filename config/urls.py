from django.urls import path

from learn import views

urlpatterns = [
    path("", views.index),
    path("health/", views.health),
    path("api/session/", views.session),
    path("api/signup/", views.signup),
    path("api/login/", views.signin),
    path("api/logout/", views.signout),
    path("api/profile/", views.profile),
    path("api/runs/", views.start),
    path("api/runs/<uuid:pk>/answer/", views.answer),
    path("api/runs/<uuid:pk>/explain/", views.explain),
    path("api/coach/", views.coach),
]
