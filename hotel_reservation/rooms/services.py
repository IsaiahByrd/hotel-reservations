from . import store
from .serializers import RoomSerializer


def search_rooms(available: bool | None = None):
    rows = store.get_all_rooms(available)
    serializer = RoomSerializer(rows, many=True)
    return serializer.data


def search_room_by_num(room_num: int):
    return store.get_room_by_num(room_num)