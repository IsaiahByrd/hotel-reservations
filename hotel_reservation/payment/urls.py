from django.urls import path

from . import views

urlpatterns = [
    path("", views.create_payment_intent, name="payment-intent"),
    path("webhook/", views.stripe_webhook, name="stripe-webhook"),
    path("methods/", views.list_payment_methods, name="payment-methods"),
    path("methods/<int:pk>/", views.delete_payment_method, name="payment-method-detail"),
    path("transactions/", views.list_transactions, name="transactions"),
    path("transactions/export/", views.export_transactions, name="transactions-export"),
]
