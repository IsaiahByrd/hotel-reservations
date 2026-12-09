from django.core.management.base import BaseCommand
from django.contrib.auth.models import Group, Permission


GROUPS_AND_PERMISSIONS = {
    "Guest": [
        # user preferences
        "accounts.add_userpreferences",
        "accounts.change_userpreferences",
        "accounts.delete_userpreferences",
        "accounts.view_userpreferences",
        # user profiles
        "accounts.add_userprofile",
        "accounts.change_userprofile",
        "accounts.delete_userprofile",
        "accounts.view_userprofile",
        # bookings
        "booking.add_booking",
        "booking.change_booking",
        "booking.delete_booking",
        "booking.view_booking",
        # view-only rooms
        "rooms.view_room",
        "rooms.view_roomtype",
        "rooms.view_amenity",
    ],
    "Manager": [
        # user preferences
        "accounts.add_userpreferences",
        "accounts.change_userpreferences",
        "accounts.delete_userpreferences",
        "accounts.view_userpreferences",
        # user profiles
        "accounts.add_userprofile",
        "accounts.change_userprofile",
        "accounts.delete_userprofile",
        "accounts.view_userprofile",
        # bookings
        "booking.add_booking",
        "booking.change_booking",
        "booking.delete_booking",
        "booking.view_booking",
        # all room permissions
        "rooms.add_room",
        "rooms.change_room",
        "rooms.delete_room",
        "rooms.view_room",
        "rooms.add_roomtype",
        "rooms.change_roomtype",
        "rooms.delete_roomtype",
        "rooms.view_roomtype",
        "rooms.add_amenity",
        "rooms.change_amenity",
        "rooms.delete_amenity",
        "rooms.view_amenity",
        "rooms.add_roomtypeamenity",
        "rooms.change_roomtypeamenity",
        "rooms.delete_roomtypeamenity",
        "rooms.view_roomtypeamenity",
        "rooms.add_roomtypeprice",
        "rooms.change_roomtypeprice",
        "rooms.delete_roomtypeprice",
        "rooms.view_roomtypeprice",
    ],
    "Administrator": [
        # accounts
        "accounts.add_user",
        "accounts.change_user",
        "accounts.delete_user",
        "accounts.view_user",
        "accounts.add_userpreferences",
        "accounts.change_userpreferences",
        "accounts.delete_userpreferences",
        "accounts.view_userpreferences",
        "accounts.add_userprofile",
        "accounts.change_userprofile",
        "accounts.delete_userprofile",
        "accounts.view_userprofile",
        # admin
        "admin.add_logentry",
        "admin.change_logentry",
        "admin.delete_logentry",
        "admin.view_logentry",
        # authentication
        "auth.add_group",
        "auth.change_group",
        "auth.delete_group",
        "auth.view_group",
        "auth.add_permission",
        "auth.change_permission",
        "auth.delete_permission",
        "auth.view_permission",
        # bookings
        "booking.add_booking",
        "booking.change_booking",
        "booking.delete_booking",
        "booking.view_booking",
        # content types
        "contenttypes.add_contenttype",
        "contenttypes.change_contenttype",
        "contenttypes.delete_contenttype",
        "contenttypes.view_contenttype",
        # rooms
        "rooms.add_amenity",
        "rooms.change_amenity",
        "rooms.delete_amenity",
        "rooms.view_amenity",
        "rooms.add_room",
        "rooms.change_room",
        "rooms.delete_room",
        "rooms.view_room",
        "rooms.add_roomtype",
        "rooms.change_roomtype",
        "rooms.delete_roomtype",
        "rooms.view_roomtype",
        "rooms.add_roomtypeamenity",
        "rooms.change_roomtypeamenity",
        "rooms.delete_roomtypeamenity",
        "rooms.view_roomtypeamenity",
        "rooms.add_roomtypeprice",
        "rooms.change_roomtypeprice",
        "rooms.delete_roomtypeprice",
        "rooms.view_roomtypeprice",
        # sessions
        "sessions.add_session",
        "sessions.change_session",
        "sessions.delete_session",
        "sessions.view_session",
    ],
}


class Command(BaseCommand):
    help = "Creates default user groups and assigns permissions"

    def handle(self, *args, **options):
        for group_name, perm_codenames in GROUPS_AND_PERMISSIONS.items():
            # create or retrieve group
            group, created = Group.objects.get_or_create(name=group_name)

            if created:
                self.stdout.write(self.style.SUCCESS(f'Created group: "{group_name}"'))
            else:
                self.stdout.write(f'Group "{group_name}" already exists')

            # retrieve permissions using app_label and codename
            permissions = []

            for permission in perm_codenames:
                app_label, codename = permission.split(".", 1)

                try:
                    perm = Permission.objects.get(
                        codename=codename,
                        content_type__app_label=app_label
                    )

                    permissions.append(perm)
                except Permission.DoesNotExist:
                    self.stdout.write(self.style.WARNING(f"Permission not found: {permission}"))
                except Permission.MultipleObjectsReturned:
                    self.stdout.write(self.style.ERROR(f"Multiple permissions found: {permission}"))

            # assign permissions to the group
            group.permissions.set(permissions)

            self.stdout.write(self.style.SUCCESS(f"Assigned {len(permissions)} permissions to {group_name}"))

        self.stdout.write(self.style.SUCCESS("Finished initializing groups."))
