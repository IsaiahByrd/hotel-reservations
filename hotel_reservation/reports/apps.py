from django.apps import AppConfig


class ReportsConfig(AppConfig):
    """ Occupancy and revenue reports for administrators; reads other apps' data, has no models. """

    name = 'reports'
