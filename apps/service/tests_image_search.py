"""Image search (BLD-580): picture cleaning, the endpoint, the pipeline (Gemini mocked).

Run: env/Scripts/python.exe manage.py test apps.service.tests_image_search
"""
import io
import json
import os
from decimal import Decimal
from unittest import mock

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, override_settings
from google.genai import types
from PIL import Image
from rest_framework.test import APIClient

from apps.service.assistant import image, image_search
from apps.service.assistant import budget
from apps.service.assistant.gemini import AssistantError, AssistantTimeout
from apps.service.models import AssistantConversation, AssistantImageSearch, AssistantMessage, Brand
from apps.service.tests import ApiTestCase, make_item_category, make_product
from apps.service.tests_assistant import CHAT, LOCMEM, Script, response, text

URL = "/api/v1/assistant/image-search/"
GPS_IFD = 0x8825
ORIENTATION = 0x0112


def picture(size=(1600, 1200), fmt="JPEG", mode="RGB", exif=None, **params):
    img = Image.new(mode, size, {"RGBA": (200, 30, 30, 128), "1": 0}.get(mode, (200, 30, 30)))
    buf = io.BytesIO()
    if exif is not None:
        params["exif"] = exif
    img.save(buf, fmt, **params)
    return buf.getvalue()


def gps_exif(orientation=None):
    exif = Image.Exif()
    exif[0x010F] = "PhoneMaker"  # Make
    exif[0x0110] = "Phone 15"    # Model
    if orientation:
        exif[ORIENTATION] = orientation
    gps = exif.get_ifd(GPS_IFD)
    gps[1], gps[2] = "N", (41.0, 18.0, 0.0)
    gps[3], gps[4] = "E", (69.0, 16.0, 0.0)
    return exif


class CleanImageTests(SimpleTestCase):
    def test_gps_and_every_metadata_is_dropped(self):
        source = picture(exif=gps_exif(), icc_profile=b"fake-icc", comment=b"secret")
        self.assertIn(b"PhoneMaker", source)
        result = image.clean(source)
        out = Image.open(io.BytesIO(result.data))
        self.assertEqual(out.format, "JPEG")
        self.assertEqual(dict(out.getexif()), {})
        self.assertFalse({"exif", "icc_profile", "comment", "xmp"} & set(out.info))
        self.assertNotIn(b"PhoneMaker", result.data)
        self.assertNotIn(b"Exif", result.data)

    def test_shrunk_to_1024_on_the_long_side(self):
        result = image.clean(picture(size=(4000, 3000)))
        self.assertEqual((result.width, result.height), (1024, 768))
        self.assertEqual(Image.open(io.BytesIO(result.data)).size, (1024, 768))

    def test_a_small_picture_is_not_enlarged(self):
        result = image.clean(picture(size=(640, 480)))
        self.assertEqual((result.width, result.height), (640, 480))

    def test_exif_orientation_is_applied_before_it_is_dropped(self):
        # orientation 6 = the camera was turned: the stored 1600x1200 is shown 1200x1600
        result = image.clean(picture(exif=gps_exif(orientation=6)))
        self.assertEqual((result.width, result.height), (768, 1024))

    def test_png_with_transparency_becomes_jpeg_on_white(self):
        result = image.clean(picture(size=(400, 300), fmt="PNG", mode="RGBA"))
        out = Image.open(io.BytesIO(result.data))
        self.assertEqual((out.format, out.mode), ("JPEG", "RGB"))
        self.assertEqual(result.source_type, "png")

    def test_webp_and_heic(self):
        self.assertEqual(image.clean(picture(fmt="WEBP")).source_type, "webp")
        self.assertTrue(image.HEIF_SUPPORTED)
        result = image.clean(picture(fmt="HEIF", exif=gps_exif()))
        self.assertEqual(result.source_type, "heif")
        self.assertEqual(dict(Image.open(io.BytesIO(result.data)).getexif()), {})

    def test_sha256_is_of_the_cleaned_copy(self):
        result = image.clean(picture())
        self.assertEqual(len(result.sha256), 64)
        self.assertEqual(result.sha256, image.clean(picture()).sha256)

    def test_type_is_told_by_bytes_not_by_name(self):
        for data, code in [
            (b"just some text, not a picture" * 20, image.INVALID),
            (b"\xff\xd8\xff\xe0" + os.urandom(2000), image.INVALID),      # JPEG start, broken body
            (picture(fmt="GIF"), image.UNSUPPORTED),
            (picture(fmt="BMP"), image.UNSUPPORTED),
            (picture(fmt="TIFF"), image.UNSUPPORTED),
            (picture(size=(150, 600)), image.INVALID),                    # shorter side < 200 px
            (b"\xff\xd8\xff" + b"\0" * image.MAX_BYTES, image.TOO_LARGE),
        ]:
            with self.subTest(code=code, head=data[:4]):
                with self.assertRaises(image.ImageError) as raised:
                    image.clean(data)
                self.assertEqual(raised.exception.code, code)

    def test_too_many_pixels_is_refused_before_decoding(self):
        bomb = picture(size=(10000, 5000), fmt="PNG", mode="1")  # 50 MP, a few KB
        self.assertLess(len(bomb), 100_000)
        with mock.patch.object(Image.Image, "load", side_effect=AssertionError("decoded")):
            with self.assertRaises(image.ImageError) as raised:
                image.clean(bomb)
        self.assertEqual(raised.exception.code, image.TOO_LARGE)


@override_settings(ASSISTANT_ENABLED=1, ASSISTANT_IMAGE_SEARCH_ENABLED=1)
@mock.patch("apps.service.assistant.budget.exhausted", return_value=False)
class ImageSearchEndpointTests(TestCase):
    def post(self, data=None, **fields):
        body = {"ui_language": "uz-latn", "channel": "web", **fields}
        if data is not None:
            body["image"] = SimpleUploadedFile("photo.png", data, content_type="image/png")
        return self.client.post(URL, body)

    def test_switched_off(self, _):
        with override_settings(ASSISTANT_IMAGE_SEARCH_ENABLED=0):
            response = self.post(picture())
        self.assertEqual((response.status_code, response.json()["error_code"]), (503, 41))

    def test_errors(self, _):
        for data, http, code in [
            (b"%PDF-1.7 not a picture" * 50, 400, 48),
            (picture(fmt="GIF"), 415, 50),
            (picture(size=(120, 120)), 400, 48),
        ]:
            with self.subTest(code=code):
                response = self.post(data)
                self.assertEqual((response.status_code, response.json()["error_code"]), (http, code))
        response = self.post(None)
        self.assertEqual((response.status_code, response.json()["error_code"]), (400, 5))
        response = self.post(picture(), ui_language="en", channel="ios", note="x" * 201, limit=13)
        self.assertEqual(set(response.json()["detail"]), {"ui_language", "channel", "note", "limit"})

    def test_too_large_request(self, _):
        with mock.patch.object(image, "MAX_BYTES", 50_000):
            with mock.patch.object(image, "FORM_OVERHEAD", 0):  # Content-Length itself is over the limit
                response = self.post(os.urandom(60_000))
            self.assertEqual((response.status_code, response.json()["error_code"]), (413, 49))
            response = self.post(os.urandom(60_000))  # passes the Content-Length check, cut while streaming
            self.assertEqual((response.status_code, response.json()["error_code"]), (413, 49))

    def test_cleaned_picture_goes_on_and_nothing_touches_the_disk(self, _):
        big = Image.frombytes("RGB", (1500, 1500), os.urandom(1500 * 1500 * 3))
        buf = io.BytesIO()
        big.save(buf, "JPEG", quality=95, exif=gps_exif())
        data = buf.getvalue()
        self.assertGreater(len(data), 2_621_440)  # over FILE_UPLOAD_MAX_MEMORY_SIZE: Django would use a temp file
        with mock.patch("django.core.files.uploadedfile.tempfile.NamedTemporaryFile",
                        side_effect=AssertionError("temp file")), \
                mock.patch("apps.service.assistant.image_search.search", return_value={"status": "ok"}) as search:
            response = self.post(data, ui_language="ru", note="shunga o'xshash", limit=12)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["result"], {"status": "ok", "conversation_id": None, "message_id": None})
        cleaned, params, _request, _trace = search.call_args.args
        self.assertEqual((cleaned.width, cleaned.height, params["ui_language"]), (1024, 1024, "ru"))
        self.assertEqual(dict(Image.open(io.BytesIO(cleaned.data)).getexif()), {})
        self.assertEqual((params["note"], params["limit"], params["channel"]), ("shunga o'xshash", 12, "web"))
        self.assertNotIn("image", params)

    def test_model_failure(self, _):
        with mock.patch("apps.service.assistant.image_search.search", side_effect=AssistantError("timeout")):
            response = self.post(picture())
        self.assertEqual((response.status_code, response.json()["error_code"]), (503, 43))


GENERATE = "apps.service.assistant.gemini.generate"


def json_response(value):
    return response(text(value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)))


def vision(**fields):
    value = {"is_product": True, "image_quality": "good", "product_type_ru": "гипсокартон влагостойкий",
             "product_type_uz": "nam bardoshli gipsokarton", "title_ru": "Гипсокартон влагостойкий Knauf 12,5 мм",
             "title_uz": "Nam bardoshli gipsokarton Knauf 12,5 mm", "brand": "Knauf", "article_or_model": "ГКЛВ",
             "visible_text": ["KNAUF", "ГКЛВ", "12,5"], "attributes": [{"name": "qalinlik", "value": "12.5 mm"}],
             "search_queries": ["гипсокартон Knauf влагостойкий", "гипсокартон 12.5", "nam bardoshli gipsokarton"],
             "confidence": "high"}
    value.update(fields)
    return json_response(value)


REPLY = {"reply": "Rasmdagi tovar — Knauf nam bardoshli gipsokarton [[p:1]]. Katalogda bor.",
         "suggestions": ["9,5 mm", "Oddiy gipsokarton"], "handoff": False}


@override_settings(CACHES=LOCMEM, ASSISTANT_ENABLED=1, ASSISTANT_IMAGE_SEARCH_ENABLED=1,
                   ASSISTANT_IMAGE_PROMPT_VERSION="v1", ASSISTANT_MONTHLY_BUDGET_USD=60, ASSISTANT_DAILY_BUDGET_USD=2,
                   ASSISTANT_IMAGE_DAILY_LIMIT=20, ASSISTANT_IMAGE_IP_DAILY_LIMIT=20, ASSISTANT_IMAGE_TIMEOUT_SECONDS=30,
                   GEMINI_MODEL="gemini-test", GEMINI_INPUT_PRICE_USD=0.10, GEMINI_OUTPUT_PRICE_USD=0.40,
                   ASSISTANT_BUDGET_WARNING_USD=50)
class ImageSearchPipelineTests(ApiTestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()  # the daily limit counters, the budget sums
        _, category = make_item_category("Gipsokarton")
        knauf = Brand.objects.create(name="Knauf", name_ru="Knauf", name_uz="Knauf")
        volma = Brand.objects.create(name="Volma", name_ru="Volma", name_uz="Volma")
        self.knauf = self.product("K1", category, "Гипсокартон влагостойкий Knauf ГКЛВ 12,5 мм",
                                  "Nam bardoshli gipsokarton Knauf GKLV 12,5 mm", 95_000, 89_000, brand=knauf)
        self.volma = self.product("V1", category, "Гипсокартон Volma 12,5 мм", "Gipsokarton Volma 12,5 mm",
                                  70_000, brand=volma)
        self.drill = self.product("D1", category, "Перфоратор", "Perforator", 1_500_000, articul_code="GBH 2-26")
        self.client = APIClient()

    @staticmethod
    def product(code, category, name_ru, name_uz, price, discount_price=None, **fields):
        product = make_product(code, category, price, discount_price)
        product.name_ru, product.name_uz = name_ru, name_uz
        for name, value in fields.items():
            setattr(product, name, value)
        product.save()
        return product

    def post(self, ui_language="uz-latn", **fields):
        headers = {key: fields.pop(key) for key in list(fields) if key.startswith("HTTP_")}
        return self.client.post(URL, {"image": SimpleUploadedFile("p.jpg", picture(), content_type="image/jpeg"),
                                      "ui_language": ui_language, "channel": "app", **fields}, format="multipart",
                                **headers)

    def run_search(self, *responses, **fields):
        script = Script(*responses)
        with mock.patch(GENERATE, side_effect=script):
            result = self.post(**fields)
        self.assertEqual(result.status_code, 200, result.content)
        return result.json()["result"], script

    def test_ok_exact_by_brand_and_model_then_similar(self):
        data, script = self.run_search(vision(), json_response(REPLY))
        self.assertEqual(data["status"], "ok")
        self.assertTrue(data["request_id"].startswith("img_"))
        self.assertEqual([(card["id"], card["match"]) for card in data["products"]],
                         [(self.knauf.pk, "exact"), (self.volma.pk, "similar")])
        self.assertEqual(data["products"][0]["name"], "Nam bardoshli gipsokarton Knauf GKLV 12,5 mm")
        self.assertEqual(data["recognized"]["title"], "Nam bardoshli gipsokarton Knauf 12,5 mm")
        self.assertEqual(data["recognized"]["attributes"], {"qalinlik": "12.5 mm"})
        self.assertEqual(data["reply"], "Rasmdagi tovar — Knauf nam bardoshli gipsokarton. Katalogda bor.")
        self.assertEqual((data["suggestions"], data["handoff"]), (["9,5 mm", "Oddiy gipsokarton"], False))

        vision_contents, vision_config = script.sent[0]
        image_part = vision_contents[0].parts[0]
        self.assertEqual(image_part.inline_data.mime_type, "image/jpeg")
        self.assertEqual(dict(Image.open(io.BytesIO(image_part.inline_data.data)).getexif()), {})
        self.assertEqual(vision_config.response_mime_type, "application/json")
        self.assertIn("Never read or write a price", vision_config.system_instruction)
        # the answer text is written from the catalog price (the one the cart charges), not the picture
        reply_prompt = script.sent[1][0][0].parts[0].text
        self.assertIn('"price": 89000', reply_prompt)
        self.assertIn('"match": "exact"', reply_prompt)
        self.assertIn("Latin script", reply_prompt)

    def test_low_confidence_is_never_exact(self):
        data, _ = self.run_search(vision(confidence="low"), json_response(REPLY))
        self.assertEqual({card["match"] for card in data["products"]}, {"similar"})

    def test_brand_alone_is_not_exact(self):
        data, _ = self.run_search(vision(article_or_model=None), json_response(REPLY))
        self.assertEqual((data["products"][0]["id"], data["products"][0]["match"]), (self.knauf.pk, "similar"))

    def test_articul_is_exact_without_a_brand(self):
        data, _ = self.run_search(vision(brand=None, article_or_model="GBH2-26", search_queries=["перфоратор"]),
                                  json_response(REPLY))
        self.assertEqual([(card["id"], card["match"]) for card in data["products"]], [(self.drill.pk, "exact")])

    def test_limit(self):
        data, _ = self.run_search(vision(), json_response(REPLY), limit=1)
        self.assertEqual(len(data["products"]), 1)

    def test_no_match(self):
        data, script = self.run_search(vision(brand="Ceresit", article_or_model="CT 17",
                                              search_queries=["грунтовка Ceresit", "Ceresit gruntovka"]))
        self.assertEqual((data["status"], data["products"], data["handoff"]), ("no_match", [], True))
        self.assertIn("Nam bardoshli gipsokarton Knauf 12,5 mm", data["reply"])
        self.assertEqual(len(script.sent), 1)  # no answer call

    def test_not_product_and_low_quality_do_not_search(self):
        for raw, status_, text_start in [
            ({"is_product": False, "visible_text": []}, "not_product", "На фото не найден товар"),
            ({"image_quality": "poor"}, "low_quality", "Фото нечёткое"),
        ]:
            with self.subTest(status=status_), mock.patch("apps.service.assistant.tools.search_products") as search:
                data, script = self.run_search(vision(**raw), ui_language="ru")
                search.assert_not_called()
            self.assertEqual((data["status"], data["recognized"], data["products"]), (status_, None, []))
            self.assertTrue(data["reply"].startswith(text_start))
            self.assertEqual(len(script.sent), 1)

    def test_blocked_by_the_safety_filter_is_not_a_product(self):
        blocked = types.GenerateContentResponse(candidates=[types.Candidate(finish_reason=types.FinishReason.SAFETY)])
        data, _ = self.run_search(blocked)
        self.assertEqual(data["status"], "not_product")

    def test_vision_failure_or_bad_json(self):
        for side_effect, error in ((AssistantError("timeout"), "model_error"),
                                   (Script(json_response("not json"), json_response("[1]")), "vision_invalid_json")):
            with self.subTest(error=error), mock.patch(GENERATE, side_effect=side_effect):
                result = self.post()
            self.assertEqual((result.status_code, result.json()["error_code"]), (503, 43))
            self.assertEqual(AssistantImageSearch.objects.latest("id").error, error)
        # two vision calls were made (and priced) for the bad JSON
        self.assertEqual([call["name"] for call in AssistantImageSearch.objects.latest("id").calls], ["vision"] * 2)

    def test_bad_json_is_asked_for_once_more(self):
        data, script = self.run_search(json_response("{broken"), vision(), json_response(REPLY))
        self.assertEqual(data["status"], "ok")
        self.assertEqual(len(script.sent), 3)
        self.assertEqual(AssistantImageSearch.objects.get().error, "")

    def test_vision_request(self):
        _, script = self.run_search(vision(), json_response(REPLY))
        contents, config = script.sent[0]
        self.assertEqual(contents[0].parts[1].text, "Customer note: none")
        self.assertEqual(config.temperature, 0.2)
        self.assertEqual(config.thinking_config.thinking_level, types.ThinkingLevel.MINIMAL)
        _, script = self.run_search(vision(), json_response(REPLY), note="shunaqasi kerak")
        self.assertEqual(script.sent[0][0][0].parts[1].text, "Customer note: shunaqasi kerak")

    def test_no_queries_searches_by_the_product_type_and_brand(self):
        data, _ = self.run_search(vision(article_or_model=None, product_type_ru="гипсокартон", search_queries=[]),
                                  json_response(REPLY))
        self.assertEqual(AssistantImageSearch.objects.get().queries[0]["queries"], ["гипсокартон Knauf"])
        self.assertEqual(data["products"][0]["id"], self.knauf.pk)

    def test_answer_failure_keeps_the_cards(self):
        steps = iter([vision(), AssistantError("timeout")])

        def generate(contents, config):
            step = next(steps)
            if isinstance(step, Exception):
                raise step
            return step

        with mock.patch(GENERATE, side_effect=generate):
            result = self.post(ui_language="uz-cyrl")
        data = result.json()["result"]
        self.assertEqual((data["status"], data["reply"]), ("ok", "Расмдаги товарга мос маҳсулотлар:"))
        self.assertEqual(len(data["products"]), 2)

    def test_personal_data_is_masked(self):
        data, script = self.run_search(vision(visible_text=["KNAUF", "+998 90 123 45 67"]), json_response(REPLY),
                                       note="karta 8600 1234 5678 9012 ga o'xshash")
        self.assertEqual(data["recognized"]["visible_text"], ["KNAUF", "[TELEFON]"])
        self.assertNotIn("8600", script.sent[0][0][0].parts[1].text)
        self.assertNotIn("8600", script.sent[1][0][0].parts[0].text)
        self.assertNotIn("+998", script.sent[1][0][0].parts[0].text)

    def test_uz_cyrillic_answer(self):
        _, script = self.run_search(vision(), json_response(REPLY), ui_language="uz-cyrl")
        self.assertIn("Cyrillic script", script.sent[1][0][0].parts[0].text)

    def test_log_row(self):
        data, _ = self.run_search(vision(), json_response(REPLY), HTTP_X_DEVICE_ID="device-7")
        row = AssistantImageSearch.objects.get()
        self.assertEqual(row.request_id, data["request_id"])
        self.assertEqual((row.customer_id, row.session_id, row.channel, row.ui_language),
                         (None, "d:device-7", "app", "uz-latn"))
        self.assertEqual(len(row.image_sha256), 64)
        self.assertEqual((row.image_width, row.image_height, row.source_type), (1024, 768, "jpeg"))
        self.assertEqual((row.model, row.prompt_version), ("gemini-test", "v1"))
        self.assertEqual([call["name"] for call in row.calls], ["vision", "reply"])
        # 2 calls x (100 in, 20 out) tokens (tests_assistant.response) at $0.10 / $0.40 per 1M
        self.assertEqual((row.input_tokens, row.output_tokens), (200, 40))
        self.assertEqual(row.cost_usd, Decimal("0.00003600"))
        self.assertEqual((row.status, row.confidence, row.brand, row.product_type),
                         ("ok", "high", "Knauf", "nam bardoshli gipsokarton"))
        self.assertEqual(row.products, [{"id": self.knauf.pk, "match": "exact"}, {"id": self.volma.pk, "match": "similar"}])
        self.assertEqual(row.queries[0], {"queries": ["ГКЛВ"], "count": 1})
        self.assertEqual(set(row.stages_ms), {"vision", "search", "reply"})
        self.assertEqual(row.error, "")
        # the spend is in the assistant budget, the share of the image search apart
        spent = budget.compute_spent()
        self.assertAlmostEqual(spent["month"], 0.000036)
        self.assertAlmostEqual(spent["image_today"], 0.000036)

    def test_errors_are_logged(self):
        self.client.post(URL, {"image": SimpleUploadedFile("x.gif", picture(fmt="GIF")), "ui_language": "ru",
                               "channel": "web"}, format="multipart")
        with mock.patch(GENERATE, side_effect=AssistantTimeout("read timeout")):
            result = self.post()
        self.assertEqual((result.status_code, result.json()["error_code"]), (504, 52))
        rows = list(AssistantImageSearch.objects.order_by("id").values_list("error", "status", "channel", "cost_usd"))
        self.assertEqual(rows, [("unsupported_type", "", "web", 0), ("model_timeout", "", "app", 0)])

    def test_daily_limit_is_its_own_and_counts_only_pictures_that_reach_the_model(self):
        with override_settings(ASSISTANT_IMAGE_DAILY_LIMIT=2):
            for _ in range(3):  # bad pictures do not count
                self.client.post(URL, {"image": SimpleUploadedFile("x.gif", picture(fmt="GIF")),
                                       "ui_language": "ru", "channel": "web"}, format="multipart")
            for _ in range(2):
                self.run_search(vision(), json_response(REPLY))
            with mock.patch(GENERATE) as generate:
                result = self.post()
            generate.assert_not_called()
        self.assertEqual((result.status_code, result.json()["error_code"]), (429, 51))
        self.assertEqual(AssistantImageSearch.objects.filter(error="rate_limited").count(), 1)
        # the chat's own daily counter was not touched
        from django.core.cache import cache
        self.assertFalse([key for key in cache._cache if "assistant:limit:" in str(key)])

    def test_guest_ip_limit(self):
        with override_settings(ASSISTANT_IMAGE_IP_DAILY_LIMIT=1):
            self.run_search(vision(), json_response(REPLY), HTTP_X_DEVICE_ID="a")
            with mock.patch(GENERATE):
                result = self.post(HTTP_X_DEVICE_ID="b")  # a new device id, the same IP
        self.assertEqual(result.json()["error_code"], 51)

    def test_timeout_of_the_whole_answer(self):
        with override_settings(ASSISTANT_IMAGE_TIMEOUT_SECONDS=10):
            script = Script(vision(), json_response(REPLY))
            with mock.patch(GENERATE, side_effect=script):
                self.post()
            self.assertLessEqual(script.sent[0][1].http_options.timeout, 10_000)
            self.assertGreater(script.sent[0][1].http_options.timeout, 9_000)
            # no time left for the answer text (500 ms < MIN_CALL_MS): the cards still come, with the fixed text
            with mock.patch(GENERATE, side_effect=Script(vision())), \
                    mock.patch.object(image_search.Trace, "remaining_ms", side_effect=[9_000, 500]):
                data = self.post().json()["result"]
        self.assertEqual((data["status"], data["reply"]), ("ok", "Rasmdagi tovarga mos mahsulotlar:"))

    def test_timeout_is_told_apart_from_other_errors(self):
        import httpx
        from google.genai import errors
        self.assertTrue(image_search.gemini.is_timeout(httpx.ReadTimeout("slow")))
        self.assertTrue(image_search.gemini.is_timeout(errors.APIError(504, {"error": {"status": "DEADLINE_EXCEEDED"}})))
        self.assertFalse(image_search.gemini.is_timeout(errors.APIError(503, {"error": {"status": "UNAVAILABLE"}})))

    def test_chat_source_writes_the_conversation_and_the_next_question_sees_it(self):
        data, _ = self.run_search(vision(), json_response(REPLY), source="chat", note="shunga o'xshash",
                                  HTTP_X_DEVICE_ID="device-9")
        self.assertIsNotNone(data["conversation_id"])
        question, answer = AssistantMessage.objects.filter(conversation_id=data["conversation_id"]).order_by("id")
        self.assertEqual(answer.pk, data["message_id"])
        self.assertEqual(question.text, "Rasm: Nam bardoshli gipsokarton Knauf 12,5 mm (Knauf, ГКЛВ). shunga o'xshash")
        self.assertTrue(question.from_image and answer.from_image)
        self.assertEqual(answer.text, data["reply"])
        self.assertEqual(answer.product_ids, [self.knauf.pk, self.volma.pk])
        self.assertEqual(answer.cost_usd, 0)  # the price is on the log row only: the budget counts it once
        self.assertEqual(AssistantImageSearch.objects.get().conversation_id, data["conversation_id"])
        self.assertAlmostEqual(budget.compute_spent()["month"], 0.000036)
        conversation = AssistantConversation.objects.get()
        self.assertEqual((conversation.session_id, conversation.messages_count, conversation.platform),
                         ("d:device-9", 2, ""))

        # the next text question: the model gets the recognized product and the shown cards, not the picture
        script = Script(response(text("20 ta Knauf gipsokarton savatga qo'shing.")))
        with mock.patch(GENERATE, side_effect=script):
            result = self.client.post(CHAT, {"message": "shundan 20 ta kerak", "conversation_id": data["conversation_id"]},
                                      format="json", HTTP_X_DEVICE_ID="device-9")
        self.assertEqual(result.status_code, 200, result.content)
        self.assertEqual(result.json()["result"]["conversation_id"], data["conversation_id"])
        history = [(content.role, content.parts[0].text) for content in script.sent[0][0]]
        self.assertEqual(history[0], ("user", question.text))
        self.assertEqual(history[1][0], "model")
        self.assertIn(f"[shown products: {self.knauf.pk}: ", history[1][1])
        self.assertEqual(history[2], ("user", "shundan 20 ta kerak"))

        messages = self.client.get(f"/api/v1/assistant/conversations/{data['conversation_id']}/",
                                   HTTP_X_DEVICE_ID="device-9").json()["result"]["messages"]
        self.assertEqual([message["from_image"] for message in messages], [True, True, False, False])
        self.assertEqual([card["id"] for card in messages[1]["products"]], [self.knauf.pk, self.volma.pk])

    def test_chat_source_continues_the_callers_conversation_only(self):
        mine, _ = self.run_search(vision(), json_response(REPLY), source="chat", HTTP_X_DEVICE_ID="a")
        again, _ = self.run_search(vision(), json_response(REPLY), source="chat",
                                   conversation_id=mine["conversation_id"], HTTP_X_DEVICE_ID="a")
        self.assertEqual(again["conversation_id"], mine["conversation_id"])
        other, _ = self.run_search(vision(), json_response(REPLY), source="chat",
                                   conversation_id=mine["conversation_id"], HTTP_X_DEVICE_ID="b")
        self.assertNotEqual(other["conversation_id"], mine["conversation_id"])

    def test_search_source_writes_no_conversation(self):
        data, _ = self.run_search(vision(), json_response(REPLY))
        self.assertEqual((data["conversation_id"], data["message_id"]), (None, None))
        self.assertFalse(AssistantConversation.objects.exists())

    def test_not_product_from_the_chat_is_written_too(self):
        data, _ = self.run_search(vision(is_product=False), source="chat")
        question, answer = AssistantMessage.objects.order_by("id")
        self.assertEqual((question.text, answer.text, answer.product_ids),
                         ("Rasm", "Rasmda tovar topilmadi. Tovarni yaqindan suratga oling.", []))

    @mock.patch.object(image_search, "RETRY_PAUSE", 0)
    def test_overloaded_gemini_is_tried_once_more(self):
        from google.genai import errors

        def failure(code, status_):
            try:
                raise errors.APIError(code, {"error": {"code": code, "status": status_}})
            except errors.APIError as cause:
                try:
                    raise AssistantError(status_) from cause
                except AssistantError as error:
                    return error

        steps = [failure(503, "UNAVAILABLE"), vision(), json_response(REPLY)]
        with mock.patch(GENERATE, side_effect=steps):
            result = self.post()
        self.assertEqual(result.json()["result"]["status"], "ok")
        self.assertEqual([call["name"] for call in AssistantImageSearch.objects.get().calls], ["vision", "reply"])
        # twice overloaded / another error: no more tries
        for steps in ([failure(503, "UNAVAILABLE"), failure(503, "UNAVAILABLE"), vision()],
                      [failure(400, "INVALID_ARGUMENT"), vision()]):
            with self.subTest(steps=steps), mock.patch(GENERATE, side_effect=steps) as generate:
                result = self.post()
            self.assertEqual(result.json()["error_code"], 43)
            self.assertEqual(generate.call_count, len(steps) - 1)


class ImageSearchStatsTests(TestCase):
    """Admin `analytics/image-search/` and the log cleanup."""

    def setUp(self):
        from django.contrib.auth import get_user_model
        self.client = APIClient()
        self.client.force_authenticate(get_user_model().objects.create_user("img-admin", password="x", is_staff=True))

    @staticmethod
    def row(created_at, status="", error="", latency_ms=0, cost="0", channel="app"):
        row = AssistantImageSearch.objects.create(request_id="img_x", status=status, error=error, channel=channel,
                                                  latency_ms=latency_ms, cost_usd=Decimal(cost))
        AssistantImageSearch.objects.filter(pk=row.pk).update(created_at=created_at)

    def test_daily_rows(self):
        from datetime import date, datetime
        day1, day3 = datetime(2026, 11, 28, 10), datetime(2026, 11, 30, 23, 59)
        for latency in (1000, 2000, 3000):
            self.row(day1, "ok", latency_ms=latency, cost="0.0001")
        self.row(day1, "no_match", latency_ms=4000, cost="0.00005")
        self.row(day1, error="model_timeout", latency_ms=30000)
        self.row(day1, error="invalid_image", latency_ms=5)  # refused before the model: no time measured
        self.row(day3, "ok", latency_ms=2500, cost="0.0001", channel="web")
        self.row(datetime(2026, 12, 1), "ok", latency_ms=1)  # outside the range

        result = self.client.get("/api/v1/admin/analytics/image-search/", {"date_from": "2026-11-28",
                                                                           "date_to": "2026-11-30"})
        self.assertEqual(result.status_code, 200, result.content)
        data = result.json()
        self.assertEqual([row["date"] for row in data["days"]], ["2026-11-28", "2026-11-29", "2026-11-30"])
        first = data["days"][0]
        self.assertEqual(first["requests"], 6)
        shares = {item["key"]: (item["count"], item["percent"]) for item in first["statuses"] + first["errors"]}
        self.assertEqual((shares["ok"], shares["no_match"], shares["low_quality"]), ((3, 50.0), (1, 16.7), (0, 0.0)))
        self.assertEqual((shares["model_timeout"], shares["invalid_image"], shares["vision_invalid_json"]),
                         ((1, 16.7), (1, 16.7), (0, 0.0)))
        # time of 1000 / 2000 / 3000 / 4000 / 30000 ms: nearest rank p50 = 3rd, p95 = 5th
        self.assertEqual((first["p50_ms"], first["p95_ms"]), (3000, 30000))
        self.assertEqual(first["cost_usd"], 0.00035)
        self.assertEqual((data["days"][1]["requests"], data["days"][1]["p50_ms"]), (0, None))
        self.assertEqual((data["total"]["date"], data["total"]["requests"], data["total"]["cost_usd"]), (None, 7, 0.00045))

        web = self.client.get("/api/v1/admin/analytics/image-search/", {"date_from": "2026-11-28",
                                                                        "date_to": "2026-11-30", "channel": "web"}).json()
        self.assertEqual((web["total"]["requests"], web["total"]["p50_ms"]), (1, 2500))

    def test_admin_only(self):
        self.assertEqual(APIClient().get("/api/v1/admin/analytics/image-search/").status_code, 401)

    def test_cleanup_keeps_180_days(self):
        from datetime import timedelta
        from django.core.management import call_command
        from django.utils import timezone
        now = timezone.now()
        self.row(now - timedelta(days=181), "ok")
        self.row(now - timedelta(days=179), "ok")
        call_command("clean_image_search_log", "--dry-run", stdout=io.StringIO())
        self.assertEqual(AssistantImageSearch.objects.count(), 2)
        call_command("clean_image_search_log", stdout=io.StringIO())
        self.assertEqual(AssistantImageSearch.objects.count(), 1)
