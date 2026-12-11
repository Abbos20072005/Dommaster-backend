"""Product detail `gtin` / `mpn` for the site's Product JSON-LD (BLD-692).

Run: env/Scripts/python.exe manage.py test apps.service.tests_product_codes
"""
from django.test import TestCase
from rest_framework.test import APIClient

from apps.service.tests import make_item_category, make_product


class ProductCodesTests(TestCase):
    def setUp(self):
        self.product = make_product("P-1", make_item_category("Cat")[1], 10000)

    def detail(self):
        response = APIClient().get(f"/api/v1/products/{self.product.pk}/")
        self.assertEqual(response.status_code, 200)
        return response.data["result"]

    def set_codes(self, barcode, articul):
        self.product.barcode = barcode
        self.product.articul_code = articul
        self.product.save()

    def test_real_gtin_and_articul(self):
        self.set_codes(" 4006381333931 ", " EPH0100171 ")
        result = self.detail()
        self.assertEqual((result["gtin"], result["mpn"]), ("4006381333931", "EPH0100171"))

    def test_internal_barcode_is_not_a_gtin(self):
        # 13 digits, wrong check digit: an internal 1C code
        self.set_codes("9989434223132", "")
        result = self.detail()
        self.assertEqual((result["gtin"], result["mpn"]), (None, None))

    def test_empty(self):
        self.set_codes(None, None)
        result = self.detail()
        self.assertEqual((result["gtin"], result["mpn"]), (None, None))
