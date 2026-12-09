from django.db import transaction

from . import store
from .serializers import RoomSerializer


def search_rooms(available: bool | None = None, guest: bool = True):
    rows = store.get_all_rooms(available, guest)
    serializer = RoomSerializer(rows, many=True)
    return serializer.data


def search_room_by_num(room_num: int):
    row = store.get_room_by_num(room_num)
    serializer = RoomSerializer(row)
    return serializer.data


@transaction.atomic
def create_room(room_details: dict):
    serializer = RoomSerializer(data=room_details)

    if serializer.is_valid():
        serializer.save()
        return serializer.data
    else:
        print(serializer.errors)