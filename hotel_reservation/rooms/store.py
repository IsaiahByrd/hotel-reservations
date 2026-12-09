from .models import Room


def get_all_rooms(available: bool | None = None, guest: bool = True):
    queryset = Room.objects.order_by("id")

    if available is True or available is False: # explicitly covers True or False but not None
        queryset = queryset.filter(available=available)
    elif guest:
        queryset = queryset.filter(available=True) # if None, display only open rooms

    return queryset


def get_room_by_num(room_num: int):
    return Room.objects.filter(room_number=room_num).first()