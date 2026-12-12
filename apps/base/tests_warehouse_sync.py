"""1C `warehouse_create` never overwrites a store's address / coordinates / phone once they are set (BLD-676).
Run: env/Scripts/python.exe manage.py test apps.base.tests_warehouse_sync"""
from unittest import mock

from django.test import TestCase
from rest_framework.test import APIClient

from apps.base.models import MarketBranch

URL = "/api/v1/integration/1c/warehouse/create/"


class WarehouseSyncTests(TestCase):
    def send(self, **fields):
        body = {"api_key": "key", "warehouse_code": "WH-1", "warehouse_name": "Склад", "type": 1, **fields}
        with mock.patch("apps.integration.one_c.INTEGRATION_API_KEY", "key"):
            response = APIClient().post(URL, body, format="json", HTTP_ACCEPT_LANGUAGE="uz")
        self.assertIn(response.status_code, (200, 201), response.content)
        return MarketBranch.objects.get(code="WH-1")

    def test_new_branch_takes_everything(self):
        branch = self.send(address="г. Ташкент", latitude=41.3, longitude=69.25, phone_number="+998711111111")
        self.assertEqual((branch.address_ru, branch.latitude, branch.longitude, branch.phone_number),
                         ("г. Ташкент", 41.3, 69.25, "+998711111111"))
        self.assertIsNone(branch.address_uz)

    def test_set_values_are_kept(self):
        self.send(address="г. Ташкент", latitude=41.3, longitude=69.25, phone_number="+998711111111")
        branch = MarketBranch.objects.get(code="WH-1")
        branch.address_ru, branch.address_uz = "ул. Арнасай, 1", "Arnasoy ko'chasi, 1"
        branch.latitude, branch.longitude, branch.phone_number = 41.2811904, 69.2288891, "+998772400909"
        branch.save()

        branch = self.send(warehouse_name="Склад 2", address="г. Ташкент", latitude=41.3, longitude=69.25,
                           phone_number="+998711111111", working_hours="9-18", is_active=False)
        self.assertEqual((branch.address_ru, branch.address_uz, branch.latitude, branch.longitude, branch.phone_number),
                         ("ул. Арнасай, 1", "Arnasoy ko'chasi, 1", 41.2811904, 69.2288891, "+998772400909"))
        # the rest still comes from 1C
        self.assertEqual((branch.name_ru, branch.working_hours, branch.is_active), ("Склад 2", "9-18", False))

    def test_empty_values_are_filled(self):
        branch = self.send()
        self.assertEqual((branch.address_ru, branch.latitude, branch.phone_number), (None, None, None))
        branch = self.send(address="г. Ташкент", latitude=41.3, longitude=69.25, phone_number="+998711111111")
        self.assertEqual((branch.address_ru, branch.latitude, branch.longitude, branch.phone_number),
                         ("г. Ташкент", 41.3, 69.25, "+998711111111"))
