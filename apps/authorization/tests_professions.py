"""Customer profession (BLD-787): choice, PRO sync, skips, the ordered home page, admin CRUD, push audience.
Run: manage.py test apps.authorization.tests_professions"""
from datetime import timedelta
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.authorization.models import Customer, CustomerProfessionChange, CustomerRoleChange, FcmToken, Profession, \
    ProfessionCategory
from apps.base import audience
from apps.base.models import Banner, Notification
from apps.service import home
from apps.service.models import AddsBrands, Estimate, HomeBlock, HomePage, Order, ProductCategory, Project
from apps.service.tests import ApiTestCase, make_customer, make_item_category, make_product

ME = "/api/v1/auth/auth/me/"
LIST = "/api/v1/auth/professions/"
OWN = "/api/v1/auth/customer/profession/"
SKIP = "/api/v1/auth/customer/profession/skip/"
ROLE = "/api/v1/auth/customer/role/"
ADMIN = "/api/v1/admin/professions/"
CUSTOMERS = "/api/v1/admin/customers/"


class ProfessionTestCase(ApiTestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.prorab, self.electrician, self.plumber = [
            Profession.objects.create(code=code, name_uz=f"{code} uz", name_ru=f"{code} ru", position=position)
            for position, code in enumerate(("prorab", "electrician", "plumber"), start=1)]
        self.customer = make_customer("+998900000101")
        self.client_ = self.client_for(self.customer)
        self.staff = get_user_model().objects.create_user("admin", password="x", is_staff=True)
        self.admin = APIClient()
        self.admin.force_authenticate(self.staff)

    def choose(self, code, source="profile", client=None, **headers):
        return (client or self.client_).post(OWN, {"profession": code, "source": source}, format="json", **headers)

    def me(self, client=None):
        return (client or self.client_).get(ME).json()["result"]


class ChooseTests(ProfessionTestCase):
    def test_list_is_public_active_ordered_and_localized(self):
        Profession.objects.filter(pk=self.electrician.pk).update(position=9)
        Profession.objects.create(code="old", name_uz="x", name_ru="x", is_active=False)
        rows = APIClient().get(LIST, HTTP_ACCEPT_LANGUAGE="uz").json()["result"]
        self.assertEqual([(r["code"], r["name"]) for r in rows],
                         [("prorab", "prorab uz"), ("plumber", "plumber uz"), ("electrician", "electrician uz")])

    def test_needs_token(self):
        for method, url in (("post", OWN), ("delete", OWN), ("post", SKIP)):
            self.assertEqual(getattr(APIClient(), method)(url).status_code, 401)

    def test_choose_stores_source_platform_and_history(self):
        response = self.choose("electrician", "login", HTTP_X_PLATFORM="ios")
        self.assertEqual(response.status_code, 200, response.content)
        result = response.json()["result"]
        self.assertEqual((result["profession"]["code"], result["ask_profession"], result["role"]),
                         ("electrician", False, "user"))
        self.customer.refresh_from_db()
        self.assertEqual((self.customer.profession_source, self.customer.profession_platform), ("login", "ios"))
        self.assertIsNotNone(self.customer.profession_set_at)
        self.choose("electrician")  # the same one again
        self.assertEqual(self.customer.profession_changes.count(), 1)

    def test_bad_values(self):
        Profession.objects.filter(pk=self.plumber.pk).update(is_active=False)
        self.assertEqual(self.choose("skipped").status_code, 400)
        self.assertEqual(self.choose("plumber").status_code, 400)
        self.assertEqual(self.choose("electrician", "admin").status_code, 400)

    def test_prorab_turns_pro_on_and_another_one_off(self):
        self.assertEqual(self.choose("prorab").json()["result"]["role"], "prorab")
        self.assertEqual(self.choose("electrician").json()["result"]["role"], "user")
        self.choose("prorab")
        result = self.client_.delete(OWN).json()["result"]
        self.assertEqual((result["profession"], result["role"], result["ask_profession"]), (None, "user", False))
        self.assertEqual(list(self.customer.role_changes.order_by("id").values_list("new_value", "counted")),
                         [("prorab", False), ("user", True), ("prorab", True), ("user", True)])

    def test_first_choice_is_outside_the_daily_limit(self):
        self.choose("prorab")
        for code in ("electrician", "prorab", "electrician"):
            self.assertEqual(self.choose(code).status_code, 200)
        response = self.choose("prorab")
        self.assertEqual((response.status_code, response.json()["error_code"]), (429, 53))
        self.assertEqual(self.me()["profession"]["code"], "electrician")
        # a change that doesn't touch PRO is free
        self.assertEqual(self.choose("plumber").status_code, 200)

    def test_first_choice_with_the_limit_used_up(self):
        for role in ("prorab", "user", "prorab"):
            CustomerRoleChange.objects.create(customer=self.customer, old_value="user", new_value=role, channel="ios")
        self.assertEqual(self.choose("prorab").status_code, 200)

    def test_role_switch_moves_the_profession(self):
        self.choose("electrician")
        result = self.client_.post(ROLE, {"role": "prorab"}, format="json").json()["result"]
        self.assertEqual(result["profession"]["code"], "prorab")
        result = self.client_.post(ROLE, {"role": "user"}, format="json").json()["result"]
        self.assertIsNone(result["profession"])

        self.admin.post(f"{CUSTOMERS}{self.customer.id}/role/", {"role": "prorab"}, format="json")
        self.assertEqual(self.me()["profession"]["code"], "prorab")
        history = self.admin.get(f"{CUSTOMERS}{self.customer.id}/profession-history/").json()["results"]
        self.assertEqual((history[0]["source"], history[0]["channel"], history[0]["by_customer"],
                          history[0]["changed_by"]["id"]), ("admin", "admin", False, self.staff.id))
        self.assertEqual(len(history), 4)

    def test_role_switch_without_the_prorab_row(self):
        CustomerProfessionChange.objects.all().delete()
        Profession.objects.filter(code="prorab").delete()
        self.assertEqual(self.client_.post(ROLE, {"role": "prorab"}, format="json").status_code, 200)

    def test_public_reviews_do_not_show_the_profession(self):
        from apps.authorization.api.v1.client.serializers import CustomerSerializer
        self.assertNotIn("profession", CustomerSerializer(self.customer).data)

    def test_delete_account_drops_profession_and_history(self):
        self.choose("electrician")
        self.customer.refresh_from_db()
        self.customer.soft_delete()
        self.customer.refresh_from_db()
        self.assertIsNone(self.customer.profession)
        self.assertIsNone(self.customer.profession_set_at)
        self.assertFalse(CustomerProfessionChange.objects.filter(customer=self.customer).exists())

    def test_both_delete_endpoints_and_no_way_back(self):
        """The customer's own delete and the panel's; PRO given to a deleted account doesn't bring the profession back."""
        other = make_customer("+998900000105")
        self.choose("prorab")
        self.choose("electrician", client=self.client_for(other))
        self.assertEqual(self.client_.delete("/api/v1/auth/delete/account/").status_code, 204)
        self.assertEqual(self.admin.delete(f"{CUSTOMERS}{other.pk}/").status_code, 204)
        self.admin.post(f"{CUSTOMERS}{other.pk}/role/", {"role": "prorab"}, format="json")
        for customer in (self.customer, other):
            customer.refresh_from_db()
            self.assertEqual((customer.is_deleted, customer.profession, customer.profession_source,
                              customer.profession_platform, customer.profession_set_at),
                             (True, None, None, None, None))
        self.assertFalse(CustomerProfessionChange.objects.exists())

    def test_projects_and_estimates_stay_without_pro(self):
        self.choose("prorab")
        project = Project.objects.create(customer=self.customer, name="Uy")
        estimate = Estimate.objects.create(project=project, name="Tom", position=1)
        self.assertEqual(self.choose("electrician").json()["result"]["role"], "user")
        response = self.client_.get(f"/api/v1/pro/projects/{project.pk}/estimates/")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual([row["id"] for row in response.json()["result"]["estimates"]], [estimate.pk])

    def test_marketing_consent(self):
        url = "/api/v1/auth/customer/update/"
        self.assertFalse(self.me()["marketing_consent"])
        self.client_.patch(url, {"marketing_consent": True}, format="json")
        self.customer.refresh_from_db()
        self.assertTrue(self.customer.marketing_consent)
        self.assertIsNotNone(self.customer.marketing_consent_at)
        self.client_.patch(url, {"marketing_consent": False}, format="json")
        self.customer.refresh_from_db()
        self.assertIsNone(self.customer.marketing_consent_at)


class SkipTests(ProfessionTestCase):
    def test_two_skips(self):
        self.assertTrue(self.me()["ask_profession"])
        self.assertFalse(self.client_.post(SKIP).json()["result"]["ask_profession"])
        self.client_.post(SKIP)  # a repeated request
        self.customer.refresh_from_db()
        self.assertEqual(self.customer.profession_skips, 1)

        Order.objects.create(customer=self.customer)
        self.assertTrue(self.me()["ask_profession"])
        self.assertFalse(self.client_.post(SKIP).json()["result"]["ask_profession"])
        Order.objects.create(customer=self.customer)
        self.assertFalse(self.me()["ask_profession"])
        self.customer.refresh_from_db()
        self.assertEqual(self.customer.profession_skips, 2)

    def test_order_before_the_skip_does_not_count(self):
        order = Order.objects.create(customer=self.customer)
        Order.objects.filter(pk=order.pk).update(created_at=timezone.now() - timedelta(days=1))
        self.client_.post(SKIP)
        self.assertFalse(self.me()["ask_profession"])


class SetupCommandTests(ProfessionTestCase):
    def test_setup(self):
        Profession.objects.all().delete()
        tools = ProductCategory.objects.create(name_uz="Asbob-uskunalar", name_ru="Инструменты")
        garden = ProductCategory.objects.create(name_uz="Bog‘ va dam olish", name_ru="Сад")
        pro = make_customer("+998900000102", role="prorab")
        out = lambda *args: call_command("setup_professions", *args, stdout=StringIO(), stderr=StringIO())
        out("--dry-run")
        self.assertEqual(Profession.objects.count(), 0)
        out()
        self.assertEqual(list(Profession.objects.values_list("code", flat=True)),
                         ["prorab", "finisher", "electrician", "plumber", "builder", "handyman", "diy", "company"])
        diy = Profession.objects.get(code="diy")
        self.assertEqual(list(diy.category_links.values_list("category", flat=True)), [tools.pk, garden.pk])
        me = self.me(self.client_for(pro))
        self.assertEqual((me["profession"]["code"], me["ask_profession"]), ("prorab", False))
        self.assertFalse(CustomerRoleChange.objects.exists())

        ProfessionCategory.objects.filter(profession=diy).delete()
        out()
        self.assertFalse(diy.category_links.exists())
        self.assertEqual(CustomerProfessionChange.objects.count(), 1)


class HomeTests(ProfessionTestCase):
    def setUp(self):
        super().setUp()
        self.tools, item = make_item_category("Tools")
        self.electrics, _ = make_item_category("Electrics")
        self.pipes, _ = make_item_category("Pipes")
        for position, category in enumerate((self.tools, self.electrics, self.pipes), start=1):
            ProductCategory.objects.filter(pk=category.pk).update(position=position)
        for position, category in enumerate((self.pipes, self.electrics), start=1):
            ProfessionCategory.objects.create(profession=self.electrician, category=category, position=position)
        self.product = make_product("p", item, 1000)
        self.electric = self.client_for(self.make("+998900000111", self.electrician))
        self.water = self.client_for(self.make("+998900000112", self.plumber))

    @staticmethod
    def make(phone, profession):
        customer = make_customer(phone)
        Customer.objects.filter(pk=customer.pk).update(profession=profession)
        return customer

    @staticmethod
    def banner(title, position, *professions, placement=Banner.HOME_TOP):
        banner = Banner.objects.create(title=title, title_ru=title, position=position, placement=placement,
                                       desktop_image="x.png", link="https://buildex.uz")
        banner.professions.set(professions)
        return banner

    def titles(self, client, url, **params):
        return [row.get("title") or row["name"] for row in client.get(url, params).json()["result"]]

    def test_banners(self):
        self.banner("common", 1)
        self.banner("electric", 2, self.electrician)
        self.banner("water", 3, self.plumber)
        url = "/api/v1/base/banner/"
        self.assertEqual(self.titles(APIClient(), url), ["common"])
        self.assertEqual(self.titles(self.client_, url), ["common"])
        self.assertEqual(self.titles(self.electric, url), ["electric", "common"])
        self.assertEqual(self.titles(self.water, url), ["water", "common"])

    def test_categories_only_when_asked(self):
        url = "/api/v1/categories/"
        ids = lambda client, **params: [row["id"] for row in client.get(url, {"is_main": "true", **params})
                                        .json()["result"]]
        common = [self.tools.pk, self.electrics.pk, self.pipes.pk]
        self.assertEqual(ids(self.electric), common)
        self.assertEqual(ids(self.electric, by_profession="true"), [self.pipes.pk, self.electrics.pk, self.tools.pk])
        self.assertEqual(ids(APIClient(), by_profession="true"), common)
        self.assertEqual(ids(self.water, by_profession="true"), common)

    def test_products_and_prices_are_the_same_for_everybody(self):
        _, item = make_item_category("Wires")
        for index in range(3):
            make_product(f"wire {index}", item, 2000 + index)
        rows = lambda client: [(row["id"], row["price"], row["discount_price"]) for row in
                               client.get("/api/v1/products/").json()["result"]["content"]]
        common = rows(APIClient())
        self.assertEqual(len(common), 4)
        for client in (self.client_, self.electric, self.water):
            self.assertEqual(rows(client), common)

    def test_main_and_ad_blocks(self):
        for name, professions in (("common", ()), ("electric", (self.electrician,))):
            block = AddsBrands.objects.create(name=name, name_ru=name, title=name, title_ru=name, description="x")
            block.products.set([self.product])
            block.professions.set(professions)
        self.assertEqual(self.titles(APIClient(), "/api/v1/adds/brands/"), ["common"])
        self.assertEqual(self.titles(self.electric, "/api/v1/adds/brands/"), ["electric", "common"])
        main = lambda client: [row["data"]["name"] for row in client.get("/api/v1/main/").json()["result"]]
        # each one twice: the second time from the cache
        for _ in range(2):
            self.assertEqual(main(APIClient()), ["common"])
            self.assertEqual(main(self.electric), ["electric", "common"])

    def test_home_blocks(self):
        HomeBlock.objects.all().delete()
        self.banner("common", 1)
        self.banner("electric", 2, self.electrician)
        blocks = [HomeBlock.objects.create(type=kind, title=title, title_ru=title, position=position, **fields)
                  for position, (title, kind, fields) in enumerate((
                      ("slider", HomeBlock.SLIDER, {"banner_placement": "site_home"}),
                      ("categories", HomeBlock.CATEGORIES, {}),
                      ("all", HomeBlock.ALL_PRODUCTS, {}),
                      ("best", HomeBlock.NEW_PRODUCTS, {"days": 30}),
                      ("water", HomeBlock.NEW_PRODUCTS, {"days": 30})), start=1)]
        blocks[3].professions.set([self.electrician])
        blocks[4].professions.set([self.plumber])
        page = HomePage.load()
        page.min_products = 1
        page.save()
        home.publish(page, self.staff)
        self.assertFalse(home.has_changes(page))
        load = lambda client: client.get("/api/v1/home/", {"platform": "site"}).json()["result"]

        self.assertEqual([b["title"] for b in load(APIClient())], ["slider", "categories", "all"])
        result = load(self.electric)
        self.assertEqual([b["title"] for b in result], ["slider", "categories", "best", "all"])
        self.assertEqual([b["title"] for b in result[0]["banners"]], ["electric", "common"])
        self.assertEqual([c["id"] for c in result[1]["categories"]], [self.pipes.pk, self.electrics.pk, self.tools.pk])
        self.assertEqual([b["title"] for b in load(APIClient())], ["slider", "categories", "all"])

        # the panel changes the categories: the cached page of the profession is not used any more
        response = self.admin.patch(f"{ADMIN}{self.electrician.pk}/", {"categories": [self.tools.pk]}, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(load(self.electric)[1]["categories"][0]["id"], self.tools.pk)

        # a deactivated profession = the common page
        self.admin.patch(f"{ADMIN}{self.electrician.pk}/", {"is_active": False}, format="json")
        self.assertEqual([b["title"] for b in load(self.electric)], ["slider", "categories", "all"])

    def test_old_published_version_has_no_changes(self):
        page = HomePage.load()
        home.publish(page, self.staff)
        self.assertTrue(all("professions" not in block for block in page.published_data["blocks"]))


class AdminTests(ProfessionTestCase):
    def test_crud(self):
        first, second = (make_item_category(name)[0] for name in ("A", "B"))
        response = self.admin.post(ADMIN, {"code": "welder", "name_uz": "Payvandchi", "name_ru": "Сварщик",
                                           "categories": [{"id": second.pk}, first.pk]}, format="json")
        self.assertEqual(response.status_code, 201, response.content)
        data = response.json()
        self.assertEqual([c["id"] for c in data["categories"]], [second.pk, first.pk])
        self.assertEqual(data["position"], 4)
        url = f"{ADMIN}{data['id']}/"
        data = self.admin.patch(url, {"code": "x", "name_ru": "Сварщик 2"}, format="json").json()
        self.assertEqual((data["code"], data["name_ru"], len(data["categories"])), ("welder", "Сварщик 2", 2))
        # a new profession works at once
        self.assertEqual(self.choose("welder").status_code, 200)
        self.assertEqual(self.admin.get(url).json()["customers_count"], 1)
        self.assertEqual(self.admin.delete(url).status_code, 400)
        self.client_.delete(OWN)
        self.assertEqual(self.admin.delete(url).status_code, 400)  # still in the history
        self.assertEqual(self.admin.patch(url, {"is_active": False}, format="json").status_code, 200)
        self.assertEqual(self.admin.delete(f"{ADMIN}{self.prorab.pk}/").status_code, 400)
        self.assertEqual(self.admin.delete(f"{ADMIN}{self.plumber.pk}/").status_code, 204)
        self.assertEqual(self.client_.get(ADMIN).status_code, 401)

    def test_reorder(self):
        ids = [self.plumber.pk, self.electrician.pk, self.prorab.pk]
        self.admin.post(f"{ADMIN}reorder/", {"ids": ids}, format="json")
        self.assertEqual([row["id"] for row in self.admin.get(ADMIN).json()["results"]], ids)

    def test_customers_filter_and_card(self):
        other = make_customer("+998900000103")
        self.choose("electrician", "after_order")
        ids = lambda value: {row["id"] for row in self.admin.get(CUSTOMERS, {"profession": value}).json()["results"]}
        self.assertEqual(ids("electrician"), {self.customer.pk})
        self.assertEqual(ids("none"), {other.pk})
        self.assertEqual(ids("electrician,none"), {self.customer.pk, other.pk})
        self.assertEqual(self.admin.get(CUSTOMERS, {"profession": "cook"}).status_code, 400)
        card = self.admin.get(f"{CUSTOMERS}{self.customer.pk}/").json()
        self.assertEqual((card["profession"]["code"], card["profession_source"]), ("electrician", "after_order"))

    def test_banner_form(self):
        image = SimpleUploadedFile("b.gif", b"GIF87a\x01\x00\x01\x00\x80\x01\x00\x00\x00\x00ccc,\x00\x00\x00\x00"
                                            b"\x01\x00\x01\x00\x00\x02\x02D\x01\x00;", content_type="image/gif")
        response = self.admin.post("/api/v1/admin/banners/", {
            "title_ru": "b", "desktop_image_ru": image, "link_type": "url", "link": "https://buildex.uz",
            "starts_at": "2026-12-01T00:00:00", "professions": [self.electrician.pk, self.plumber.pk]},
            format="multipart")
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual({p["code"] for p in response.json()["professions"]}, {"electrician", "plumber"})
        self.assertEqual(self.admin.delete(f"{ADMIN}{self.plumber.pk}/").status_code, 400)
        url = f"/api/v1/admin/banners/{response.json()['id']}/"
        self.assertEqual(len(self.admin.patch(url, {"title_ru": "c"}, format="multipart").json()["professions"]), 2)
        self.assertEqual(self.admin.patch(url, {"professions": ""}, format="multipart").json()["professions"], [])
        data = self.admin.patch(url, {"professions": [{"id": self.plumber.pk}]}, format="json").json()
        self.assertEqual([p["code"] for p in data["professions"]], ["plumber"])


class PushAudienceTests(ProfessionTestCase):
    def test_only_with_consent(self):
        agreed = make_customer("+998900000104")
        for customer in (self.customer, agreed):
            Customer.objects.filter(pk=customer.pk).update(profession=self.electrician)
            FcmToken.objects.create(customer=customer, device_id="d", fcm_token=f"t{customer.pk}", platform="ios")
        Customer.objects.filter(pk=agreed.pk).update(marketing_consent=True)
        segment = (Notification.PROFESSION, Notification.PLATFORM_ALL)
        self.assertEqual(list(audience.audience_customers(*segment, self.electrician)), [agreed])
        self.assertEqual(audience.audience_devices(*segment, self.electrician).count(), 1)
        self.assertEqual(audience.audience_customers(*segment, None).count(), 0)
        rows = self.admin.get("/api/v1/admin/notifications/audience/").json()
        counts = {row["profession"]["code"]: row["customers"] for row in rows if row["segment"] == "profession"}
        self.assertEqual(counts, {"prorab": 0, "electrician": 1, "plumber": 0})

    def test_notification_form(self):
        url = "/api/v1/admin/notifications/"
        body = {"title_ru": "t", "description_ru": "d", "is_active": False, "segment": "profession"}
        self.assertEqual(self.admin.post(url, body, format="json").status_code, 400)
        response = self.admin.post(url, {**body, "profession": self.electrician.pk}, format="json")
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["profession"]["code"], "electrician")
        data = self.admin.patch(f"{url}{response.json()['id']}/", {"segment": "pro"}, format="json").json()
        self.assertIsNone(data["profession"])
