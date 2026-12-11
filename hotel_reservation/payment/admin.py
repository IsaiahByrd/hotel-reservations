from django.contrib import admin

from .models import Payment, PaymentMethod, Receipt, Refund, StripeCustomer

admin.site.register([Payment, PaymentMethod, Receipt, Refund, StripeCustomer])
