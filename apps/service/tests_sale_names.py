import io
import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from PIL import Image
from rest_framework import serializers
from rest_framework.test import APIClient

from apps.service.api.v1.admin.serializers import SaleSerializer
from apps.service.models import Sale

MEDIA = tempfile.mkdtemp()


def image(name):
    buffer = io.BytesIO()
    Image.new("RGB", (2, 2)).save(buffer, "PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


def save(data, instance=None):
    base = {"image": image("i.png"), "bg_image": image("bg.png"), "discount_from": "2026-11-01",
            "discount_to": "2026-12-31", "is_main": True, "products": []}
    serializer = SaleSerializer(instance, data=data if instance else {**base, **data}, partial=bool(instance))
    serializer.is_valid(raise_exception=True)
    return serializer.save()


@override_settings(MEDIA_ROOT=MEDIA)
class SaleNameTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def client_names(self, language):
        client = APIClient()
        names = [row["name"] for row in client.get("/api/v1/sales/", HTTP_ACCEPT_LANGUAGE=language).json()["result"]]
        main = client.get("/api/v1/sales/main/", HTTP_ACCEPT_LANGUAGE=language).json()["result"]["name"]
        return names, main

    def test_each_language_gets_its_name(self):
        save({"name_ru": "Большие распродажи", "name_uz": "Katta chegirmalar"})
        self.assertEqual(self.client_names("ru"), (["Большие распродажи"], "Большие распродажи"))
        self.assertEqual(self.client_names("uz"), (["Katta chegirmalar"], "Katta chegirmalar"))

    def test_empty_uz_falls_back_to_ru(self):
        sale = save({"name_ru": "Большие распродажи", "name_uz": ""})
        self.assertIsNone(Sale.objects.get(pk=sale.pk).name_uz)
        self.assertEqual(self.client_names("uz"), (["Большие распродажи"], "Большие распродажи"))

    def test_saving_one_language_keeps_the_other(self):
        sale = save({"name_ru": "Большие распродажи", "name_uz": "Katta chegirmalar"})
        save({"name_uz": "Katta chegirmalar!"}, sale)
        sale.refresh_from_db()
        self.assertEqual((sale.name_ru, sale.name_uz), ("Большие распродажи", "Katta chegirmalar!"))
        save({"name_ru": "Распродажа"}, sale)
        sale.refresh_from_db()
        self.assertEqual((sale.name_ru, sale.name_uz), ("Распродажа", "Katta chegirmalar!"))

    def test_deprecated_plain_name_writes_ru(self):
        sale = save({"name": "Старое имя", "name_uz": "Eski nom"})
        sale.refresh_from_db()
        self.assertEqual((sale.name_ru, sale.name_uz), ("Старое имя", "Eski nom"))
        save({"name": "Новое имя"}, sale)
        sale.refresh_from_db()
        self.assertEqual((sale.name_ru, sale.name_uz), ("Новое имя", "Eski nom"))

    def test_ru_name_is_required(self):
        with self.assertRaises(serializers.ValidationError) as error:
            save({"name_uz": "Katta chegirmalar"})
        self.assertIn("name_ru", error.exception.detail)
        sale = save({"name_ru": "Большие распродажи"})
        with self.assertRaises(serializers.ValidationError):
            save({"name_ru": " "}, sale)

    def test_admin_response_has_both_names(self):
        sale = save({"name_ru": "Большие распродажи", "name_uz": "Katta chegirmalar"})
        data = SaleSerializer(sale).data
        self.assertEqual((data["name"], data["name_ru"], data["name_uz"]),
                         ("Большие распродажи", "Большие распродажи", "Katta chegirmalar"))

    def test_backfill_copies_old_name_to_ru(self):
        sale = save({"name_ru": "x"})
        Sale.objects.rewrite(False).filter(pk=sale.pk).update(name="Большие распродажи", name_ru=None, name_uz=None)
        call_command("backfill_sale_names", stdout=io.StringIO())
        sale.refresh_from_db()
        self.assertEqual((sale.name_ru, sale.name_uz), ("Большие распродажи", None))
        self.assertEqual(self.client_names("uz")[1], "Большие распродажи")
