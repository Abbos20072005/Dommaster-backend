from django.db import models

from abstract_model.base_model import BaseModel
from apps.authorization.models import Customer
from .choices import ORDER_CHANNEL


class AssistantConversation(BaseModel):
    # One conversation of the AI shopping assistant (Gemini). Logic: apps/service/assistant/
    customer = models.ForeignKey(Customer, on_delete=models.SET_NULL, null=True, blank=True,
                                 related_name="assistant_conversations", verbose_name="Клиент")
    # a visitor who is not logged in: the `X-Device-Id` header, else the `cart_token` cookie, else the IP
    session_id = models.CharField(max_length=300, blank=True, default="", verbose_name="ID сессии")
    language = models.CharField(max_length=2, default="ru", verbose_name="Язык")
    platform = models.CharField(max_length=10, choices=ORDER_CHANNEL, blank=True, default="",
                                verbose_name="Платформа")
    messages_count = models.PositiveIntegerField(default=0, verbose_name="Сообщений")
    input_tokens = models.PositiveIntegerField(default=0, verbose_name="Входные токены")
    output_tokens = models.PositiveIntegerField(default=0, verbose_name="Выходные токены")

    def __str__(self):
        return f"Диалог #{self.pk}"

    class Meta:
        verbose_name = "Диалог AI ассистента"
        verbose_name_plural = "Диалоги AI ассистента"
        indexes = [
            models.Index(fields=["created_at"], name="idx_assistconv_created"),
        ]


class AssistantMessage(BaseModel):
    USER, ASSISTANT = "user", "assistant"
    ROLE_CHOICES = ((USER, "Клиент"), (ASSISTANT, "Ассистент"))

    conversation = models.ForeignKey(AssistantConversation, on_delete=models.CASCADE, related_name="messages",
                                     verbose_name="Диалог")
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, verbose_name="Роль")
    text = models.TextField(blank=True, default="", verbose_name="Текст")
    # the products shown as cards with this answer, in order (always ones a tool returned)
    product_ids = models.JSONField(default=list, blank=True, verbose_name="Товары")
    # the tools the model called for this answer: [{"name", "args", "count"}]
    tool_calls = models.JSONField(default=list, blank=True, verbose_name="Вызовы инструментов")
    input_tokens = models.PositiveIntegerField(default=0, verbose_name="Входные токены")
    output_tokens = models.PositiveIntegerField(default=0, verbose_name="Выходные токены")
    latency_ms = models.PositiveIntegerField(default=0, verbose_name="Время ответа, мс")
    # the answer: GEMINI_MODEL it was asked of and its price in USD (tokens × GEMINI_*_PRICE_USD at that time)
    model = models.CharField(max_length=100, blank=True, default="", verbose_name="Модель")
    cost_usd = models.DecimalField(max_digits=12, decimal_places=8, default=0, verbose_name="Стоимость, USD")
    # the customer's message: a phone / card number in it was masked before saving and sending to Gemini
    pii_masked = models.BooleanField(default=False, verbose_name="Личные данные скрыты")
    # the answer: the client shows the "contact the operator" button under it
    show_operator = models.BooleanField(default=False, verbose_name="Кнопка оператора")
    # a search by a picture sent from the chat: the customer's row is the recognized product, the answer its result
    from_image = models.BooleanField(default=False, verbose_name="Поиск по фото")
    # "" = answered; otherwise why the model gave no answer
    error = models.CharField(max_length=500, blank=True, default="", verbose_name="Ошибка")

    def __str__(self):
        return f"{self.role} #{self.pk}"

    class Meta:
        verbose_name = "Сообщение AI ассистента"
        verbose_name_plural = "Сообщения AI ассистента"
        ordering = ("id",)
        indexes = [
            models.Index(fields=["created_at"], name="idx_assistmsg_created"),
        ]


class AssistantImageSearch(BaseModel):
    # One request of the search by a picture (BLD-589 log). The picture itself is never stored, only its hash.
    # Logic: apps/service/assistant/image_search.py, the view writes the row.
    request_id = models.CharField(max_length=40, db_index=True, verbose_name="ID запроса")
    customer = models.ForeignKey(Customer, on_delete=models.SET_NULL, null=True, blank=True,
                                 related_name="assistant_image_searches", verbose_name="Клиент")
    # a guest: the `X-Device-Id` header, else the `cart_token` cookie, else the IP (`service.identity`)
    session_id = models.CharField(max_length=300, blank=True, default="", verbose_name="ID сессии")
    # sent from the chat: the conversation the result was written into
    conversation = models.ForeignKey(AssistantConversation, on_delete=models.SET_NULL, null=True, blank=True,
                                     related_name="image_searches", verbose_name="Диалог")
    channel = models.CharField(max_length=10, blank=True, default="", verbose_name="Канал")
    ui_language = models.CharField(max_length=10, blank=True, default="", verbose_name="Язык")
    # the re-encoded picture (what went to Gemini)
    image_sha256 = models.CharField(max_length=64, blank=True, default="", verbose_name="SHA-256 картинки")
    image_width = models.PositiveIntegerField(default=0, verbose_name="Ширина, px")
    image_height = models.PositiveIntegerField(default=0, verbose_name="Высота, px")
    image_kb = models.DecimalField(max_digits=8, decimal_places=1, default=0, verbose_name="Размер, КБ")
    source_type = models.CharField(max_length=10, blank=True, default="", verbose_name="Формат загрузки")
    model = models.CharField(max_length=100, blank=True, default="", verbose_name="Модель")
    prompt_version = models.CharField(max_length=40, blank=True, default="", verbose_name="Версия промпта")
    # every Gemini call: [{"name": vision / reply, "input_tokens", "output_tokens", "cost_usd", "ms"}]
    calls = models.JSONField(default=list, blank=True, verbose_name="Вызовы модели")
    input_tokens = models.PositiveIntegerField(default=0, verbose_name="Входные токены")
    output_tokens = models.PositiveIntegerField(default=0, verbose_name="Выходные токены")
    cost_usd = models.DecimalField(max_digits=12, decimal_places=8, default=0, verbose_name="Стоимость, USD")
    # ok / no_match / not_product / low_quality; "" = no answer (see `error`)
    status = models.CharField(max_length=20, blank=True, default="", verbose_name="Статус")
    confidence = models.CharField(max_length=10, blank=True, default="", verbose_name="Уверенность")
    product_type = models.CharField(max_length=200, blank=True, default="", verbose_name="Тип товара")
    brand = models.CharField(max_length=100, blank=True, default="", verbose_name="Бренд")
    # the catalog searches: [{"queries": [...], "count"}]
    queries = models.JSONField(default=list, blank=True, verbose_name="Поисковые запросы")
    # the returned products: [{"id", "match"}]
    products = models.JSONField(default=list, blank=True, verbose_name="Товары")
    latency_ms = models.PositiveIntegerField(default=0, verbose_name="Время ответа, мс")
    stages_ms = models.JSONField(default=dict, blank=True, verbose_name="Этапы, мс")
    # "" = answered; else the error code of the response (invalid_image, rate_limited, model_timeout ...)
    error = models.CharField(max_length=40, blank=True, default="", verbose_name="Ошибка")

    def __str__(self):
        return self.request_id

    class Meta:
        verbose_name = "Поиск по фото"
        verbose_name_plural = "Поиски по фото"
        indexes = [
            models.Index(fields=["created_at"], name="idx_assistimg_created"),
        ]
