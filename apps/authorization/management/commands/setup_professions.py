"""Fills the professions after migrate authorization 0023: the agreed 8 (CEO 28.12) with their categories, then profession
`prorab` for the customers who are PRO already, so they are not asked "Siz kimsiz?".

A profession that exists is left as it is (the panel may have changed it), a customer with a profession or with a
profession history too - safe to run again."""
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.authorization.models import Customer, CustomerProfessionChange, Profession, ProfessionCategory
from apps.service.models import ProductCategory

# key -> the category's names (uz as in the task, ru), any of them matches
CATEGORIES = {
    "building": ("Qurilish materiallari", "Строительный материал", "Строительные материалы"),
    "fasteners": ("Mahkamlagichlar", "Крепеж"),
    "tools": ("Asbob-uskunalar", "Инструмент", "Инструменты"),
    "finishing": ("Pardozlash materiallari", "Финишная отделка", "Отделочные материалы"),
    "electrics": ("Elektr jihozlari", "Электрика"),
    "engineering": ("Muhandislik tizimlari", "Инженерные системы"),
    "plumbing": ("Santexnika", "Сантехника"),
    "garden": ("Bog' va dam olish", "Сад и досуг"),
}
# code, uz, ru, categories
PROFESSIONS = (
    ("prorab", "Prorab", "Прораб", ("building", "fasteners")),
    ("finisher", "Pardozchi", "Отделочник", ("finishing", "building")),
    ("electrician", "Elektrik", "Электрик", ("electrics", "tools")),
    ("plumber", "Santexnik", "Сантехник", ("plumbing", "engineering")),
    ("builder", "Quruvchi", "Строитель", ("building", "fasteners", "tools")),
    ("handyman", "Universal usta", "Мастер-универсал", ("tools", "fasteners", "plumbing", "electrics")),
    ("diy", "O‘zim uchun ta’mirlayapman", "Делаю ремонт для себя", ("finishing", "tools", "garden")),
    ("company", "Kompaniya uchun olaman", "Закупаю для компании", ("building",)),
)


def plain(name):
    name = (name or "").lower().replace("ё", "е")
    for quote in "‘’ʻʼ`":
        name = name.replace(quote, "'")
    return " ".join(name.split())


class Command(BaseCommand):
    help = "Create the agreed professions with their categories and give `prorab` to the PRO customers."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Only show, write nothing.")

    @transaction.atomic
    def handle(self, *args, dry_run=False, **options):
        self.create_professions(dry_run)
        self.fill_pro_customers(dry_run)
        if dry_run:
            self.stdout.write("dry run, nothing written")

    def create_professions(self, dry_run):
        by_name = {}
        for category in ProductCategory.objects.order_by("-is_active", "id"):
            for name in (category.name_uz, category.name_ru):
                by_name.setdefault(plain(name), category)
        found = {}
        for key, names in CATEGORIES.items():
            found[key] = next((by_name[plain(name)] for name in names if plain(name) in by_name), None)
            if found[key] is None:
                self.stderr.write(f"category not found, add it in the panel: {names[0]}")

        existing = set(Profession.objects.values_list("code", flat=True))
        for position, (code, name_uz, name_ru, keys) in enumerate(PROFESSIONS, start=1):
            if code in existing:
                self.stdout.write(f"{code}: exists, left as it is")
                continue
            categories = [found[key] for key in keys if found[key]]
            self.stdout.write(f"{code}: created, categories {[category.pk for category in categories]}")
            if dry_run:
                continue
            profession = Profession.objects.create(code=code, name_uz=name_uz, name_ru=name_ru, position=position)
            ProfessionCategory.objects.bulk_create([
                ProfessionCategory(profession=profession, category=category, position=index)
                for index, category in enumerate(categories, start=1)])

    def fill_pro_customers(self, dry_run):
        customers = Customer.objects.filter(role=Customer.Role.PRORAB, is_deleted=False, profession__isnull=True,
                                            profession_changes__isnull=True)
        ids = list(customers.values_list("id", flat=True))
        self.stdout.write(f"PRO customers without a profession: {len(ids)}")
        if dry_run or not ids:
            return
        prorab = Profession.objects.get(code=Profession.PRORAB)
        Customer.objects.filter(id__in=ids).update(profession=prorab, profession_set_at=timezone.now())
        CustomerProfessionChange.objects.bulk_create([
            CustomerProfessionChange(customer_id=pk, new_profession=prorab) for pk in ids])
