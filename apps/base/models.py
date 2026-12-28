import uuid
from datetime import time, timedelta
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from abstract_model.base_model import BaseModel
from apps.base.app_version import VERSION_VALIDATOR
from apps.authorization.models import Customer, FcmToken
from ckeditor_uploader.fields import RichTextUploadingField
from django.contrib.contenttypes.models import ContentType
from django.contrib.contenttypes.fields import GenericForeignKey
from utils import platform as platforms
from utils.slug import slug_with_id

BRANCH_TYPE_CHOICES = (
    (0, "Showroom"),
    (1, "Market"),
    (2, "Warehouse"),
)
PICKUP_BRANCH_TYPES = (0, 1)


def default_schedule():
    return [{"day": day, "is_open": True, "open_time": "09:00", "close_time": "18:00"} for day in range(7)]


class MarketBranch(BaseModel):
    name = models.CharField(max_length=255, verbose_name="Название")
    code = models.CharField(max_length=100, unique=True, null=True, blank=True, verbose_name="Код склада из 1С")
    location_name = models.CharField(max_length=255, blank=True, null=True, verbose_name="Название локации")
    address = models.CharField(max_length=500, blank=True, null=True, verbose_name="Адрес")
    branch_type = models.IntegerField(choices=BRANCH_TYPE_CHOICES, default=1, verbose_name="Тип филиала")
    latitude = models.FloatField(blank=True, null=True, verbose_name="Широта")
    longitude = models.FloatField(blank=True, null=True, verbose_name="Долгота")
    working_hours = models.CharField(max_length=255, blank=True, null=True, verbose_name="Рабочее время")
    schedule = models.JSONField(default=default_schedule, verbose_name="График работы")
    landmark = models.CharField(max_length=255, blank=True, default="", verbose_name="Ориентир")
    description = RichTextUploadingField(blank=True, null=True, verbose_name="Описание")
    phone_number = models.CharField(max_length=20, blank=True, null=True, verbose_name="Номер телефона")
    email = models.EmailField(blank=True, default="", verbose_name="Электронная почта")
    image = models.ImageField(upload_to="branch/image/", blank=True, null=True, verbose_name="Изображение")
    is_active = models.BooleanField(default=True, verbose_name="Активен")
    position = models.IntegerField(default=0, verbose_name="Позиция")

    def __str__(self):
        return self.name

    def clean(self):
        from .stores import check_coordinates, clean_schedule
        errors = check_coordinates(self.latitude, self.longitude)
        try:
            self.schedule = clean_schedule(self.schedule)
        except ValidationError as e:
            errors["schedule"] = e.messages
        if errors:
            raise ValidationError(errors)

    class Meta:
        verbose_name = "Филиал"
        verbose_name_plural = "Филиалы"
        ordering = ("position",)


class Banner(BaseModel):
    # home_top = slider at the top of the home page, one list for the site and the app (the channels
    # `show_on_*` say where a banner is shown); a client gets it when it asks for banners without a placement
    HOME_TOP, HOME_BOTTOM, CATALOG = "home_top", "home_bottom", "catalog"
    PLACEMENT_CHOICES = (
        (HOME_TOP, "Главная · верхний слайдер"),
        (HOME_BOTTOM, "Главная · внизу страницы"),
        (CATALOG, "Внутри каталога"),
    )
    # the top slider used to be two placements: clients may still ask for it by the old names
    PLACEMENT_ALIASES = {"site_home": HOME_TOP, "app_home": HOME_TOP}
    # where a tap leads: category / product / badge / brand -> `content_object`, page -> `page`, url -> `link`
    CATEGORY, PRODUCT, BADGE, BRAND, PAGE, URL = "category", "product", "badge", "brand", "page", "url"
    LINK_TYPE_CHOICES = (
        (CATEGORY, "Категория"),
        (PRODUCT, "Товар"),
        (BADGE, "Тег"),
        (BRAND, "Бренд"),
        (PAGE, "Страница"),
        (URL, "Внешний URL"),
    )
    # not stored: derived from `is_visible` + `starts_at` / `ends_at` (see `status`, `status_q`)
    ACTIVE, SCHEDULED, EXPIRED, ARCHIVED = "active", "scheduled", "expired", "archived"
    STATUS_CHOICES = (
        (ACTIVE, "Активен"),
        (SCHEDULED, "Запланирован"),
        (EXPIRED, "Срок истёк"),
        (ARCHIVED, "Архив"),
    )

    title = models.CharField(max_length=255, verbose_name="Заголовок")
    # translated (`*_uz` / `*_ru`, see translation.py): the plain attribute = the image of the active language,
    # an empty uz one falls back to ru of the same format; the old plain columns are read only by
    # `backfill_banner_images`
    desktop_image = models.ImageField(upload_to="banner/desktop/", verbose_name="Компютерное изображение")
    mobile_image = models.ImageField(upload_to="banner/mobile/", blank=True, null=True,
                                     verbose_name="Телефонное изображение")
    # False = archived
    is_visible = models.BooleanField(default=True, verbose_name="Виден")
    placement = models.CharField(max_length=20, choices=PLACEMENT_CHOICES, default=HOME_TOP,
                                 verbose_name="Расположение")
    show_on_site = models.BooleanField(default=True, verbose_name="Показывать на сайте")
    show_on_ios = models.BooleanField(default=True, verbose_name="Показывать в iOS")
    show_on_android = models.BooleanField(default=True, verbose_name="Показывать в Android")
    starts_at = models.DateTimeField(default=timezone.now, verbose_name="Начало показа")
    ends_at = models.DateTimeField(blank=True, null=True, verbose_name="Конец показа")
    position = models.PositiveIntegerField(default=0, verbose_name="Позиция")

    link_type = models.CharField(max_length=10, choices=LINK_TYPE_CHOICES, default=URL, verbose_name="Тип ссылки")
    link = models.URLField(blank=True, default="", verbose_name="Линк")
    page = models.CharField(max_length=255, blank=True, default="", verbose_name="Страница",
                            help_text="Внутренний путь, например /pro")
    content_type = models.ForeignKey(ContentType, blank=True, null=True, on_delete=models.CASCADE)
    object_id = models.PositiveIntegerField(blank=True, null=True)
    content_object = GenericForeignKey("content_type", "object_id")
    # empty = everybody; else only customers of these professions, before the common ones
    professions = models.ManyToManyField("authorization.Profession", blank=True, related_name="banners",
                                         verbose_name="Для каких профессий")

    def __str__(self):
        return self.title

    @property
    def code(self):
        return f"BNR-{self.pk:04d}"

    @property
    def status(self):
        now = timezone.now()
        if not self.is_visible:
            return self.ARCHIVED
        if self.starts_at > now:
            return self.SCHEDULED
        if self.ends_at and self.ends_at < now:
            return self.EXPIRED
        return self.ACTIVE

    @classmethod
    def status_q(cls, status):
        """`status` as a queryset filter."""
        now = timezone.now()
        if status == cls.ARCHIVED:
            return models.Q(is_visible=False)
        if status == cls.SCHEDULED:
            return models.Q(is_visible=True, starts_at__gt=now)
        if status == cls.EXPIRED:
            return models.Q(is_visible=True, starts_at__lte=now, ends_at__lt=now)
        return models.Q(is_visible=True, starts_at__lte=now) & (
            models.Q(ends_at__isnull=True) | models.Q(ends_at__gte=now))

    class Meta:
        verbose_name = "Баннер"
        verbose_name_plural = "Баннеры"
        ordering = ("position", "id")


class Chat(BaseModel):
    customer = models.ForeignKey(Customer, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Клиент")
    chat_token = models.CharField(max_length=64, unique=True, blank=True, null=True, verbose_name="Токен чата")

    def __str__(self):
        return str(self.id)

    class Meta:
        verbose_name = "Чат"
        verbose_name_plural = "Чаты"


class Messages(BaseModel):
    chat = models.ForeignKey(Chat, on_delete=models.CASCADE, related_name="chat_messages", verbose_name="Чат")
    message = models.TextField(blank=True, null=True, verbose_name="Сообщение")
    image = models.ImageField(upload_to="chat/", blank=True, null=True, verbose_name="Изображение")
    is_answer = models.BooleanField(default=False, verbose_name="Ответ")
    # read by the other side: a customer's message by the operator, an answer by the customer (apps/base/chat.py)
    is_read = models.BooleanField(default=False, verbose_name="Прочитано")
    read_at = models.DateTimeField(null=True, blank=True, verbose_name="Время прочтения")
    # who answered (admin API only); null = a customer's message or an answer older than the field
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                               related_name="chat_answers", verbose_name="Автор ответа")
    # in the staff group: the bot's post of a customer's message / the employee's reply an answer came from
    telegram_message_id = models.BigIntegerField(null=True, blank=True, db_index=True,
                                                 verbose_name="ID сообщения в Telegram")
    # where a customer's message was written: site / ios / android (`utils.platform`), "" = unknown / an answer /
    # a message older than the field
    platform = models.CharField(max_length=10, choices=platforms.CHOICES, blank=True, default="",
                                verbose_name="Платформа")

    def __str__(self):
        return str(self.id)

    class Meta:
        verbose_name = "Сообщение"
        verbose_name_plural = "Сообщения"


class LoyaltyCard(BaseModel):
    customer = models.ForeignKey(Customer, on_delete=models.SET_NULL, null=True, verbose_name="Клиент")
    full_name = models.CharField(max_length=250, verbose_name="Полное имя")
    card_number = models.IntegerField(default=0, verbose_name="Номер карты")
    is_active = models.BooleanField(default=True, verbose_name="Активен")

    def __str__(self):
        return self.full_name

    class Meta:
        verbose_name = "Карта лояльности"
        verbose_name_plural = "Карты лояльности"


class Notification(BaseModel):
    """Notification of the in-app list + its FCM push. Without an audience (`segment` / `platform` =
    all) every customer sees it; a targeted one is seen by the customers it was sent to
    (`NotificationRecipient`). The read state is per customer (`NotificationRead`)."""
    # not stored: derived from `is_active` + `publish_at` (see `status`, `status_q`)
    PUBLISHED, SCHEDULED, DRAFT = "published", "scheduled", "draft"
    STATUS_CHOICES = (
        (PUBLISHED, "Опубликовано"),
        (SCHEDULED, "Запланировано"),
        (DRAFT, "Черновик"),
    )
    # where a tap leads: category / product / badge / banner -> `content_object`, page -> `page`;
    # "" = nowhere, or the free `deeplink`
    CATEGORY, PRODUCT, BADGE, PAGE, BANNER = "category", "product", "badge", "page", "banner"
    ARTICLE, VIDEO = "article", "video"
    LINK_TYPE_CHOICES = (
        (CATEGORY, "Категория"),
        (PRODUCT, "Товар"),
        (BADGE, "Тег"),
        (PAGE, "Страница"),
        (BANNER, "Баннер"),
        (ARTICLE, "Статья"),
        (VIDEO, "Видео"),
    )
    # the one static FCM topic of the new articles / videos: the app subscribes every device to it
    CONTENT_TOPIC = "buildex_content"
    # who gets it (see `apps/base/audience.py`)
    SEGMENT_ALL, PRO, TASHKENT, BUYERS_30D, ABANDONED_CART = "all", "pro", "tashkent", "buyers_30d", "abandoned_cart"
    # customers of `profession` who agreed to advertising
    PROFESSION = "profession"
    SEGMENT_CHOICES = (
        (SEGMENT_ALL, "Все пользователи"),
        (PRO, "PRO клиенты"),
        (TASHKENT, "Город Ташкент"),
        (BUYERS_30D, "Покупали за последние 30 дней"),
        (ABANDONED_CART, "Бросили корзину"),
        (PROFESSION, "По профессии"),
    )
    PLATFORM_ALL = "all"
    PLATFORM_CHOICES = ((PLATFORM_ALL, "iOS и Android"), *FcmToken.PLATFORM_CHOICES)
    # `quiet_hours`: nothing goes out between these, the publication moves to QUIET_TO
    QUIET_FROM, QUIET_TO = time(22, 0), time(9, 0)
    DEEPLINK_SCHEME = "buildex://"
    # the three category levels have slugs of their own, so each has its own path
    DEEPLINK_CATEGORY_PATHS = {
        "productcategory": "category",
        "productsubcategory": "sub-category",
        "productitemcategory": "item-category",
    }

    title = models.CharField(max_length=150, verbose_name="Заголовок")
    description = models.TextField(verbose_name="Описание")
    image = models.ImageField(upload_to="notification/", blank=True, null=True, verbose_name="Изображение")
    link_type = models.CharField(max_length=10, choices=LINK_TYPE_CHOICES, blank=True, default="",
                                 verbose_name="Тип ссылки")
    page = models.CharField(max_length=255, blank=True, default="", verbose_name="Страница",
                            help_text="Внутренний путь, например /pro")
    content_type = models.ForeignKey(ContentType, blank=True, null=True, on_delete=models.SET_NULL)
    object_id = models.PositiveIntegerField(blank=True, null=True)
    content_object = GenericForeignKey("content_type", "object_id")
    # built from `link_type` when it is set (see `deeplink_of`), otherwise free text
    deeplink = models.CharField(max_length=255, blank=True, default="", verbose_name="Диплинк",
                                help_text="Экран приложения, например buildex://category/sement")
    segment = models.CharField(max_length=20, choices=SEGMENT_CHOICES, default=SEGMENT_ALL,
                               verbose_name="Сегмент аудитории")
    profession = models.ForeignKey("authorization.Profession", on_delete=models.PROTECT, blank=True, null=True,
                                   related_name="notifications", verbose_name="Профессия (сегмент)")
    platform = models.CharField(max_length=10, choices=PLATFORM_CHOICES, default=PLATFORM_ALL,
                                verbose_name="Платформа")
    quiet_hours = models.BooleanField(default=False, verbose_name="Тихие часы (22:00–09:00 не отправлять)")
    # False = draft
    is_active = models.BooleanField(default=True, verbose_name="Активен")
    publish_at = models.DateTimeField(default=timezone.now, db_index=True, verbose_name="Время публикации")
    # the FCM push goes out once, when the notification becomes published (see `notification_push`)
    push_sent_at = models.DateTimeField(null=True, blank=True, editable=False, verbose_name="Пуш отправлен")
    push_devices = models.PositiveIntegerField(default=0, editable=False,
                                               verbose_name="Устройств, получивших пуш")
    # True = the push goes to CONTENT_TOPIC in one request (new article / video, see `content_push`),
    # False = to the devices of the audience one by one
    push_to_topic = models.BooleanField(default=False, editable=False, verbose_name="Пуш в FCM топик")

    def __str__(self):
        return self.title

    @property
    def status(self):
        if not self.is_active:
            return self.DRAFT
        if self.publish_at > timezone.now():
            return self.SCHEDULED
        return self.PUBLISHED

    @classmethod
    def status_q(cls, status):
        """`status` as a queryset filter."""
        now = timezone.now()
        if status == cls.DRAFT:
            return models.Q(is_active=False)
        if status == cls.SCHEDULED:
            return models.Q(is_active=True, publish_at__gt=now)
        return models.Q(is_active=True, publish_at__lte=now)

    @property
    def is_targeted(self):
        return self.segment != self.SEGMENT_ALL or self.platform != self.PLATFORM_ALL

    @classmethod
    def visible_to(cls, customer):
        """Published notifications of the customer's list: those published before the registration are
        not shown, so a new customer does not start with a pile of old unread ones; a targeted one
        only when the customer was in its audience at the moment it was sent."""
        return cls.objects.filter(
            cls.status_q(cls.PUBLISHED), publish_at__gte=customer.created_at,
        ).filter(
            models.Q(segment=cls.SEGMENT_ALL, platform=cls.PLATFORM_ALL) | models.Q(recipients__customer=customer),
        )

    @classmethod
    def deeplink_of(cls, link_type, target=None, page=""):
        """`buildex://category/sement`, `buildex://product/15`, `buildex://page/pro`; "" without a link."""
        if link_type == cls.PAGE:
            return f"{cls.DEEPLINK_SCHEME}page/{page.lstrip('/')}"
        if not link_type or target is None:
            return ""
        if link_type == cls.CATEGORY:
            return f"{cls.DEEPLINK_SCHEME}{cls.DEEPLINK_CATEGORY_PATHS[target._meta.model_name]}/{target.slug}"
        return f"{cls.DEEPLINK_SCHEME}{link_type}/{target.pk}"

    @classmethod
    def after_quiet_hours(cls, moment):
        """A moment between 22:00 and 09:00 -> the nearest 09:00 after it."""
        if moment.time() >= cls.QUIET_FROM:
            moment += timedelta(days=1)
        elif moment.time() >= cls.QUIET_TO:
            return moment
        return moment.replace(hour=cls.QUIET_TO.hour, minute=cls.QUIET_TO.minute, second=0, microsecond=0)

    class Meta:
        verbose_name = "Уведомление"
        verbose_name_plural = "Уведомления"
        ordering = ("-publish_at", "-id")


class NotificationRecipient(BaseModel):
    """The audience of a targeted notification as it was when the push went out: these customers see
    it in their list (a segment like "bought in the last 30 days" changes every day)."""
    notification = models.ForeignKey(Notification, on_delete=models.CASCADE, related_name="recipients",
                                     verbose_name="Уведомление")
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="notifications_received",
                                 verbose_name="Клиент")

    def __str__(self):
        return f"{self.customer_id} - {self.notification_id}"

    class Meta:
        verbose_name = "Получатель уведомления"
        verbose_name_plural = "Получатели уведомлений"
        constraints = [
            models.UniqueConstraint(fields=("notification", "customer"), name="unique_notification_recipient"),
        ]


class NotificationRead(BaseModel):
    """The customer has opened the notification (a row = read)."""
    notification = models.ForeignKey(Notification, on_delete=models.CASCADE, related_name="reads",
                                     verbose_name="Уведомление")
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="notification_reads",
                                 verbose_name="Клиент")

    def __str__(self):
        return f"{self.customer_id} - {self.notification_id}"

    class Meta:
        verbose_name = "Прочитанное уведомление"
        verbose_name_plural = "Прочитанные уведомления"
        constraints = [
            models.UniqueConstraint(fields=("notification", "customer"), name="unique_notification_read"),
        ]


class AboutUs(BaseModel):
    description = RichTextUploadingField(verbose_name="Описание")
    meta_title = models.CharField(max_length=255, blank=True, null=True, verbose_name="Meta title")
    meta_description = models.TextField(blank=True, null=True, verbose_name="Meta description")

    @classmethod
    def load(cls):
        return cls.objects.order_by("-id").first() or cls.objects.create()

    def __str__(self):
        return str(self.id)

    class Meta:
        verbose_name = "О нас"
        verbose_name_plural = "О нас"


class News(BaseModel):
    # the slug ends with `-<id>`: an old `/blogs/<id>` URL and a hand-changed slug are still found by the id
    SLUG_WITH_ID = True

    title = models.CharField(max_length=450, verbose_name="Заголовок")
    description = RichTextUploadingField(verbose_name="Описание")
    image = models.ImageField(upload_to="news/", verbose_name="Изображение")
    # translated (`slug_uz` / `slug_ru`); an empty one is generated from the title on save
    slug = models.SlugField(max_length=500, unique=True, null=True, blank=True, verbose_name="Slug")
    author_name = models.CharField(max_length=255, blank=True, default="", verbose_name="Автор")
    author_position = models.CharField(max_length=255, blank=True, default="", verbose_name="Должность автора")

    def __str__(self):
        return str(self.id)

    def fill_slugs(self):
        """Generate the empty `slug_<lang>` columns (`<title>-<id>`); returns the fields it filled."""
        filled = []
        for language in settings.MODELTRANSLATION_LANGUAGES:
            field = f"slug_{language}"
            if getattr(self, field, None):
                continue
            title = getattr(self, f"title_{language}", None) or getattr(self, "title_ru", None) or self.title
            setattr(self, field, slug_with_id(News, title, self.pk, field=field, fallback="news"))
            filled.append(field)
        return filled

    def save(self, *args, **kwargs):
        creating = self.pk is None
        if not creating:
            filled = self.fill_slugs()
            if filled and kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = list(kwargs["update_fields"]) + filled
        super().save(*args, **kwargs)
        if creating:
            # the slug needs the id
            filled = self.fill_slugs()
            if filled:
                super().save(update_fields=filled)

    class Meta:
        verbose_name = "Новость"
        verbose_name_plural = "Новости"


class Articles(BaseModel):
    title = models.CharField(max_length=450, verbose_name="Заголовок")
    short_description = models.TextField(verbose_name="Краткое описание")
    description = RichTextUploadingField(verbose_name="Описание")

    def __str__(self):
        return str(self.id)

    class Meta:
        verbose_name = "Статья"
        verbose_name_plural = "Статьи"


class Reviews(BaseModel):
    title = models.CharField(max_length=450, verbose_name="Заголовок")
    short_description = models.TextField(verbose_name="Краткое описание")
    description = RichTextUploadingField(verbose_name="Описание")

    def __str__(self):
        return str(self.id)

    class Meta:
        verbose_name = "Обзор"
        verbose_name_plural = "Обзоры"


class Video(BaseModel):
    url = models.URLField(verbose_name="Cсылка")
    name = models.CharField(max_length=150, verbose_name="Название")

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = "Видео"
        verbose_name_plural = "Видео"


class Promocodes(BaseModel):
    """Conditions are checked by `apps/base/promocodes.py`."""
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, blank=True, null=True, verbose_name="Клиент",
                                 help_text="Пусто = промокод для всех клиентов")
    name = models.CharField(max_length=150, verbose_name="Название")
    code = models.CharField(max_length=15, unique=True, verbose_name="Код")
    discount_precent = models.IntegerField(blank=True, null=True, verbose_name="Процент скидки")
    discount_price = models.FloatField(blank=True, null=True, verbose_name="Сумма скидки")
    free_delivery = models.BooleanField(default=False, verbose_name="Бесплатная доставка")
    min_order_sum = models.DecimalField(max_digits=14, decimal_places=2, blank=True, null=True,
                                        verbose_name="Минимальная сумма товаров", help_text="Пусто = без минимума")
    first_order_only = models.BooleanField(default=False, verbose_name="Только на первый заказ")
    tashkent_only = models.BooleanField(default=False, verbose_name="Только доставка по Ташкенту")
    expires_at = models.DateField(verbose_name="Истекает в", help_text="Последний день действия")

    def goods_after(self, goods_sum):
        """What the goods cost with the code: a percent or a fixed sum off, never below 0. A code with neither
        of them (free delivery) or with both leaves the sum as it is."""
        if self.discount_price and not self.discount_precent:
            return max(goods_sum - self.discount_price, 0)
        if self.discount_precent and not self.discount_price:
            return max(goods_sum * (1 - self.discount_precent / 100), 0)
        return goods_sum

    def clean(self):
        if self.discount_price and self.discount_precent:
            raise ValidationError("Укажите либо процент, либо сумму скидки")
        if not (self.discount_price or self.discount_precent or self.free_delivery):
            raise ValidationError("Укажите процент, сумму скидки или бесплатную доставку")

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = "Промокод"
        verbose_name_plural = "Промокоды"

class DeleteButton(BaseModel):
    is_deleted = models.BooleanField(default=True, verbose_name="Удалено")

    def __str__(self):
        return str(self.id)


class BaseInformation(BaseModel):
    """The company's contacts (the site's NAP) and the checkout settings: one row, `load()`."""
    FREE_DELIVERY_FROM = Decimal("5000000")

    phone_number = models.CharField(max_length=20, blank=True, verbose_name="Номер телефона")
    additional_phone_number = models.CharField(max_length=20, blank=True, null=True,
                                               verbose_name="Дополнительный номер телефона")
    email = models.EmailField(blank=True, verbose_name="Электронная почта")
    address = models.CharField(max_length=500, blank=True, null=True, verbose_name="Адрес")
    working_hours = models.CharField(max_length=255, blank=True, null=True, verbose_name="Рабочее время")
    legal_name = models.CharField(max_length=255, blank=True, null=True, verbose_name="Юридическое лицо")
    inn = models.CharField(max_length=20, blank=True, default="", verbose_name="ИНН")
    free_delivery_from = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True, default=FREE_DELIVERY_FROM,
        verbose_name="Бесплатная доставка от (сум)", help_text="Пусто = бесплатной доставки нет")
    pickup_enabled = models.BooleanField(default=False, verbose_name="Самовывоз включён")
    telegram = models.URLField(blank=True, null=True, verbose_name="Telegram")
    instagram = models.URLField(blank=True, null=True, verbose_name="Instagram")
    facebook = models.URLField(blank=True, null=True, verbose_name="Facebook")
    youtube = models.URLField(blank=True, null=True, verbose_name="YouTube")
    telegram_support = models.URLField(blank=True, null=True, verbose_name="Telegram поддержка")
    google_play_url = models.URLField(blank=True, null=True, verbose_name="Google Play ссылка")
    app_store_url = models.URLField(blank=True, null=True, verbose_name="App Store ссылка")

    def __str__(self):
        return f"Base Information #{self.id}"

    @classmethod
    def load(cls):
        return cls.objects.order_by("-id").first() or cls.objects.create()

    def free_delivery(self, goods_sum):
        """Delivery is free for goods worth `free_delivery_from` or more (null = never)."""
        return self.free_delivery_from is not None and Decimal(str(goods_sum)) >= self.free_delivery_from

    class Meta:
        verbose_name = "Базовая информация"
        verbose_name_plural = "Базовая информация"


class AppVersion(BaseModel):
    """Update rule of the mobile app: one row per platform, `load()`. The store link is `BaseInformation`'s."""
    IOS, ANDROID = "ios", "android"
    PLATFORM_CHOICES = ((IOS, "iOS"), (ANDROID, "Android"))

    platform = models.CharField(max_length=10, choices=PLATFORM_CHOICES, unique=True, verbose_name="Платформа")
    latest_version = models.CharField(
        max_length=40, blank=True, default="", validators=[VERSION_VALIDATOR], verbose_name="Последняя версия",
        help_text="Старее = предложение обновиться; пусто = не предлагать")
    min_version = models.CharField(
        max_length=40, blank=True, default="", validators=[VERSION_VALIDATOR], verbose_name="Минимальная версия",
        help_text="Старее = обязательное обновление; пусто = никогда")
    message = models.TextField(max_length=1000, blank=True, null=True, verbose_name="Текст об обновлении")

    @classmethod
    def load(cls, platform):
        return cls.objects.get_or_create(platform=platform)[0]

    @property
    def store_url(self):
        info = BaseInformation.load()
        return (info.app_store_url if self.platform == self.IOS else info.google_play_url) or None

    def __str__(self):
        return f"{self.platform} {self.latest_version}"

    class Meta:
        ordering = ("platform",)
        verbose_name = "Версия приложения"
        verbose_name_plural = "Версии приложения"


def default_faq_page_keys():
    return ["faq"]


class FaqItem(BaseModel):
    # where a question is shown (one text, several pages); keys are agreed with the site and the app
    PAGE_KEYS = ("faq", "courier-delivery", "payment-methods", "returns", "pickup", "legal-entities", "pro")

    # fixed list (tabs of the FAQ page), not editable from the admin panel
    CATEGORIES = (
        ("general", "Umumiy savollar", "Общие вопросы"),
        ("technical", "Texnik", "Технические"),
        ("payment", "Buyurtma va to‘lov", "Заказ и оплата"),
        ("orders", "Qaytarish va bekor qilish", "Возврат и отмена"),
        ("delivery", "Yetkazib berish", "Доставка"),
        ("pickup", "Olib ketish va do'konlar", "Самовывоз и магазины"),
        ("legal", "Yuridik shaxslar uchun", "Для юридических лиц"),
        ("pro", "PRO loyihalari", "PRO-проекты"),
    )
    CATEGORY_CHOICES = [(slug, name_ru) for slug, _, name_ru in CATEGORIES]

    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default="general",
                                verbose_name="Категория")
    question = models.CharField(max_length=500, verbose_name="Вопрос")
    # limited HTML (links, bold, lists), cleaned by apps/base/faq.clean_answer on every save
    answer = models.TextField(verbose_name="Ответ")
    page_keys = models.JSONField(default=default_faq_page_keys, blank=True, verbose_name="Страницы")
    position = models.PositiveIntegerField(default=0, verbose_name="Позиция")
    is_active = models.BooleanField(default=True, verbose_name="Активен")

    def save(self, *args, **kwargs):
        from apps.base.faq import clean_answer
        for field in ("answer_uz", "answer_ru"):
            value = getattr(self, field, None)
            if value:
                setattr(self, field, clean_answer(value))
        super().save(*args, **kwargs)

    def __str__(self):
        return self.question

    class Meta:
        ordering = ("position", "id")
        verbose_name = "Вопрос FAQ"
        verbose_name_plural = "Вопросы FAQ"
