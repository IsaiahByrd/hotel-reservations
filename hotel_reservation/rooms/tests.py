from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db.models import ProtectedError
from rest_framework.test import APITestCase

from .models import Amenity, Room, RoomType, RoomTypeAmenity, RoomTypePrice


class RoomsApiTests(APITestCase):
    def setUp(self):
        user_model = get_user_model()
        self.manager = user_model.objects.create_user(
            username="manager",
            password="test-password",
            email="manager@example.com",
            first_name="Hotel",
            last_name="Manager",
        )
        self.guest = user_model.objects.create_user(
            username="guest",
            password="test-password",
            email="guest@example.com",
            first_name="Hotel",
            last_name="Guest",
        )
        manager_group, _ = Group.objects.get_or_create(name="Manager")
        guest_group, _ = Group.objects.get_or_create(name="Guest")
        self.manager.groups.add(manager_group)
        self.guest.groups.add(guest_group)

        self.room_type = RoomType.objects.create(
            name="Standard",
            description="Standard room",
            max_guests=2,
            base_price="100.00",
        )
        self.other_room_type = RoomType.objects.create(
            name="Suite",
            description="Suite room",
            max_guests=4,
            base_price="250.00",
        )
        self.amenity = Amenity.objects.create(
            name="Wi-Fi",
            description="Wireless internet",
        )
        self.other_amenity = Amenity.objects.create(
            name="Pool",
            description="Pool access",
        )
        self.room = Room.objects.create(
            room_type=self.room_type,
            room_number="101",
            available=True,
        )
        self.occupied_room = Room.objects.create(
            room_type=self.other_room_type,
            room_number="201",
            available=False,
        )
        self.client.force_authenticate(self.manager)

    def room_type_payload(self, **overrides):
        return {
            "name": "Deluxe",
            "description": "A deluxe room",
            "max_guests": 3,
            "base_price": "175.00",
            **overrides,
        }

    def test_room_collection_and_detail_crud(self):
        response = self.client.get("/api/v1/rooms/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 2)

        response = self.client.post(
            "/api/v1/rooms/",
            {
                "room_number": "302",
                "room_type_id": self.room_type.id,
                "available": True,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        room_id = response.data["id"]

        detail_url = f"/api/v1/rooms/{room_id}/"
        response = self.client.get(detail_url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["room_number"], "302")

        response = self.client.patch(
            detail_url,
            {"available": False},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data["available"])

        response = self.client.put(
            detail_url,
            {
                "room_number": "302",
                "room_type_id": self.other_room_type.id,
                "available": True,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["room_type"], self.other_room_type.id)

        response = self.client.delete(detail_url)
        self.assertEqual(response.status_code, 204)
        self.assertEqual(self.client.get(detail_url).status_code, 404)

    def test_add_rooms_uses_the_floors_lowest_free_numbers(self):
        Room.objects.create(room_type=self.room_type, room_number="103", available=True)

        response = self.client.post(
            "/api/v1/rooms/bulk/",
            {"room_type_id": self.other_room_type.id, "floor": 1, "count": 3},
            format="json",
        )

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual([room["room_number"] for room in response.data], ["102", "104", "105"])
        self.assertTrue(all(room["room_type"] == self.other_room_type.id for room in response.data))
        self.assertTrue(all(room["available"] for room in response.data))

    def test_add_rooms_rejects_bad_input_and_a_full_floor(self):
        for payload, field in [
            ({"floor": 0, "count": 1}, "floor"),
            ({"floor": 1, "count": 0}, "count"),
            ({"floor": 1, "count": 1, "room_type_id": 999}, "room_type_id"),
        ]:
            with self.subTest(payload=payload):
                response = self.client.post(
                    "/api/v1/rooms/bulk/", {"room_type_id": self.room_type.id, **payload}, format="json"
                )
                self.assertEqual(response.status_code, 400)
                self.assertIn(field, response.data)

        # 101 is taken, so floor 1 has 98 numbers left
        response = self.client.post(
            "/api/v1/rooms/bulk/", {"room_type_id": self.room_type.id, "floor": 1, "count": 99}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["count"], ["Floor 1 only has 98 free room numbers."])
        self.assertEqual(Room.objects.count(), 2)

    def test_add_rooms_asks_to_retry_when_a_number_was_just_taken(self):
        with patch("rooms.services._free_room_numbers", return_value=["101"]):
            response = self.client.post(
                "/api/v1/rooms/bulk/", {"room_type_id": self.room_type.id, "floor": 1, "count": 1}, format="json"
            )

        self.assertEqual(response.status_code, 400)
        self.assertIn("try again", str(response.data["detail"]))

    def test_guest_cannot_add_rooms(self):
        self.client.force_authenticate(self.guest)
        response = self.client.post(
            "/api/v1/rooms/bulk/", {"room_type_id": self.room_type.id, "floor": 1, "count": 1}, format="json"
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(Room.objects.count(), 2)

    def test_room_number_can_change_but_not_to_one_in_use(self):
        response = self.client.patch(f"/api/v1/rooms/{self.room.id}/", {"room_number": "201"}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["room_number"], ["Another room already has this number."])

        response = self.client.patch(f"/api/v1/rooms/{self.room.id}/", {"room_number": "150"}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["room_number"], "150")

    def test_room_endpoints_filter_guest_visibility_and_protect_writes(self):
        self.client.force_authenticate(self.guest)
        response = self.client.get("/api/v1/rooms/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([room["room_number"] for room in response.data], ["101"])

        response = self.client.get("/api/v1/rooms/201/")
        self.assertEqual(response.status_code, 404)
        response = self.client.get("/api/v1/rooms/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [room["room_number"] for room in response.data],
            ["101"],
        )
        response = self.client.post(
            "/api/v1/rooms/",
            {
                "room_number": "303",
                "room_type_id": self.room_type.id,
                "available": True,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 403)
        response = self.client.patch(
            "/api/v1/rooms/101/",
            {"available": False},
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_manager_in_guest_group_still_sees_unavailable_rooms(self):
        # promoted users usually keep the Guest group they got at registration
        self.manager.groups.add(Group.objects.get(name="Guest"))

        response = self.client.get("/api/v1/rooms/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([room["room_number"] for room in response.data], ["101", "201"])

        response = self.client.get(f"/api/v1/rooms/{self.occupied_room.id}/")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data["available"])

    def test_not_found_responses_use_consistent_json(self):
        response = self.client.get("/api/v1/rooms/9999/")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json(), {"detail": "Not found."})

        response = self.client.get("/api/v1/rooms/not-a-valid-route/")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json(), {"detail": "Not found."})

    def test_room_dashboard_supports_manager_availability_filter(self):
        response = self.client.get("/api/v1/rooms/?available=false")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [room["room_number"] for room in response.data],
            ["201"],
        )

    def test_room_dashboard_supports_manager_room_num_filter(self):
        response = self.client.post(
            "/api/v1/rooms/",
            {
                "room_number": "303",
                "room_type_id": self.room_type.id,
                "available": True,
            },
            format="json",
        )
        response = self.client.get("/api/v1/rooms/?num=303")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [room["room_number"] for room in response.data],
            ["303"],
        )

    def test_room_type_crud(self):
        response = self.client.post(
            "/api/v1/rooms/types/",
            self.room_type_payload(),
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["base_price"], "175.00")
        room_type_id = response.data["id"]

        response = self.client.get("/api/v1/rooms/types/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 3)
        self.assertEqual(response.data[0]["base_price"], "100.00")
        detail_url = f"/api/v1/rooms/types/{room_type_id}/"
        detail_response = self.client.get(detail_url)
        self.assertEqual(detail_response.status_code, 200)
        self.assertEqual(detail_response.data["base_price"], "175.00")

        response = self.client.patch(
            detail_url,
            {"description": "Updated description"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["description"], "Updated description")

        response = self.client.put(
            detail_url,
            self.room_type_payload(name="Updated Deluxe"),
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["name"], "Updated Deluxe")

        response = self.client.delete(detail_url)
        self.assertEqual(response.status_code, 204)
        self.assertEqual(self.client.get(detail_url).status_code, 404)

        with self.assertRaises(ProtectedError):
            response = self.client.delete(
                f"/api/v1/rooms/types/{self.room_type.id}/"
            )

    def test_guest_room_type_responses_hide_base_price(self):
        self.client.force_authenticate(self.guest)

        response = self.client.get("/api/v1/rooms/types/")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data)
        self.assertTrue(all("base_price" not in room_type for room_type in response.data))

        response = self.client.get(
            f"/api/v1/rooms/types/{self.room_type.id}/"
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("base_price", response.data)

    def test_room_type_rejects_invalid_capacity_and_price(self):
        response = self.client.post(
            "/api/v1/rooms/types/",
            self.room_type_payload(max_guests=0),
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        response = self.client.post(
            "/api/v1/rooms/types/",
            self.room_type_payload(base_price="-1.00"),
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_amenity_crud(self):
        response = self.client.post(
            "/api/v1/rooms/amenities/",
            {"name": "Breakfast", "description": "Breakfast included"},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        amenity_id = response.data["id"]

        response = self.client.get("/api/v1/rooms/amenities/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 3)
        detail_url = f"/api/v1/rooms/amenities/{amenity_id}/"
        self.assertEqual(self.client.get(detail_url).status_code, 200)

        response = self.client.patch(
            detail_url,
            {"description": "Updated breakfast"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["description"], "Updated breakfast")

        response = self.client.put(
            detail_url,
            {"name": "Breakfast buffet", "description": "Buffet breakfast"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["name"], "Breakfast buffet")

        response = self.client.delete(detail_url)
        self.assertEqual(response.status_code, 204)
        self.assertEqual(self.client.get(detail_url).status_code, 404)

    def test_room_type_amenity_crud(self):
        response = self.client.post(
            "/api/v1/rooms/types/amenities/",
            {
                "room_type_id": self.room_type.id,
                "amenity_id": self.amenity.id,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        association_id = response.data["id"]
        detail_url = f"/api/v1/rooms/types/amenities/{association_id}/"

        response = self.client.get("/api/v1/rooms/types/amenities/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        response = self.client.get(detail_url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["amenity"], self.amenity.id)

        response = self.client.patch(
            detail_url,
            {"amenity_id": self.other_amenity.id},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["amenity"], self.other_amenity.id)

        response = self.client.put(
            detail_url,
            {
                "room_type_id": self.other_room_type.id,
                "amenity_id": self.amenity.id,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["room_type"], self.other_room_type.id)

        response = self.client.delete(detail_url)
        self.assertEqual(response.status_code, 204)
        self.assertEqual(self.client.get(detail_url).status_code, 404)

    def test_room_type_amenity_service_rejects_duplicate_assignments(self):
        endpoint = "/api/v1/rooms/types/amenities/"
        first = {
            "room_type_id": self.room_type.id,
            "amenity_id": self.amenity.id,
        }
        response = self.client.post(endpoint, first, format="json")
        self.assertEqual(response.status_code, 201)
        first_id = response.data["id"]

        response = self.client.post(endpoint, first, format="json")
        self.assertEqual(response.status_code, 400)

        second = {
            "room_type_id": self.other_room_type.id,
            "amenity_id": self.amenity.id,
        }
        response = self.client.post(endpoint, second, format="json")
        self.assertEqual(response.status_code, 201)

        response = self.client.patch(
            f"{endpoint}{first_id}/",
            {"room_type_id": self.other_room_type.id},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_integrity_errors_are_translated_by_middleware(self):
        RoomTypeAmenity.objects.create(
            room_type=self.room_type,
            amenity=self.amenity,
        )
        with patch("rooms.services._validate_room_type_amenity_is_unique"):
            response = self.client.post(
                "/api/v1/rooms/types/amenities/",
                {
                    "room_type_id": self.room_type.id,
                    "amenity_id": self.amenity.id,
                },
                format="json",
            )
        self.assertEqual(response.status_code, 400)

        RoomTypePrice.objects.create(
            room_type=self.room_type,
            price_per_night="120.00",
            start_date="2027-01-01",
            end_date="2027-02-01",
        )
        with patch("rooms.services._validate_room_type_price_period"):
            response = self.client.post(
                "/api/v1/rooms/types/prices/",
                {
                    "room_type_id": self.room_type.id,
                    "price_per_night": "130.00",
                    "start_date": "2027-01-15",
                    "end_date": "2027-02-15",
                },
                format="json",
            )
        self.assertEqual(response.status_code, 400)

    def test_room_type_price_crud_and_validation(self):
        payload = {
            "room_type_id": self.room_type.id,
            "price_per_night": "125.00",
            "start_date": "2027-01-01",
            "end_date": "2027-02-01",
        }
        response = self.client.post(
            "/api/v1/rooms/types/prices/",
            payload,
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        price_id = response.data["id"]
        detail_url = f"/api/v1/rooms/types/prices/{price_id}/"

        response = self.client.get("/api/v1/rooms/types/prices/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        response = self.client.get(detail_url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["price_per_night"], "125.00")

        boundary_price = {
            **payload,
            "start_date": "2027-02-01",
            "end_date": "2027-03-01",
        }
        response = self.client.post(
            "/api/v1/rooms/types/prices/",
            boundary_price,
            format="json",
        )
        self.assertEqual(response.status_code, 201)

        overlap = {
            **payload,
            "start_date": "2027-01-15",
            "end_date": "2027-02-15",
        }
        response = self.client.post(
            "/api/v1/rooms/types/prices/",
            overlap,
            format="json",
        )
        self.assertEqual(response.status_code, 400)

        response = self.client.patch(
            detail_url,
            {"price_per_night": "135.00"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["price_per_night"], "135.00")

        response = self.client.patch(
            detail_url,
            {
                "start_date": "2027-02-15",
                "end_date": "2027-03-15",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)

        updated_payload = {
            "room_type_id": self.other_room_type.id,
            "price_per_night": "200.00",
            "start_date": "2027-02-01",
            "end_date": "2027-03-01",
        }
        response = self.client.put(detail_url, updated_payload, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["room_type"], self.other_room_type.id)

        response = self.client.delete(detail_url)
        self.assertEqual(response.status_code, 204)
        self.assertEqual(self.client.get(detail_url).status_code, 404)

        response = self.client.post(
            "/api/v1/rooms/types/prices/",
            {
                **payload,
                "price_per_night": "-1.00",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        response = self.client.post(
            "/api/v1/rooms/types/prices/",
            {
                **payload,
                "end_date": "2027-01-01",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_metadata_collections_are_guest_readable_and_read_only(self):
        self.client.force_authenticate(self.guest)
        endpoints_and_payloads = [
            (
                "/api/v1/rooms/types/",
                self.room_type_payload(),
            ),
            (
                "/api/v1/rooms/amenities/",
                {"name": "Gym", "description": "Gym access"},
            ),
            (
                "/api/v1/rooms/types/amenities/",
                {
                    "room_type_id": self.room_type.id,
                    "amenity_id": self.amenity.id,
                },
            ),
            (
                "/api/v1/rooms/types/prices/",
                {
                    "room_type_id": self.room_type.id,
                    "price_per_night": "125.00",
                    "start_date": "2027-01-01",
                    "end_date": "2027-02-01",
                },
            ),
        ]
        for endpoint, payload in endpoints_and_payloads:
            with self.subTest(endpoint=endpoint):
                self.assertEqual(self.client.get(endpoint).status_code, 200)
                response = self.client.post(endpoint, payload, format="json")
                self.assertEqual(response.status_code, 403)
