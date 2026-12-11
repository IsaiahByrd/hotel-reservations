from django.urls import path

from . import views

urlpatterns = [
    path("", views.create_payment_intent, name="payment-intent"),
    path("webhook/", views.stripe_webhook, name="stripe-webhook"),
]
