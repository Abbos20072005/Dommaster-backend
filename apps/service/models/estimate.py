from django.core.validators import MinValueValidator
from django.db import models

from abstract_model.base_model import BaseModel
from utils import platform as platforms
from .pro import Project
from .product import Product

QUANTITY = {"max_digits": 14, "decimal_places": 3}


class Estimate(BaseModel):
    """Estimate ("smeta") of a project: what is planned to be bought for one part of the work. The purchases are the
    order items linked to it (`OrderItem.estimate`), the numbers are counted in `apps/service/estimates.py`."""
    ACTIVE, COMPLETED, ARCHIVED = "active", "completed", "archived"
    STATUS_CHOICES = (
        (ACTIVE, "Активная"),
        (COMPLETED, "Завершена"),
        (ARCHIVED, "В архиве"),
    )

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="estimates", verbose_name="Проект")
    name = models.CharField(max_length=100, verbose_name="Название")
    position = models.PositiveIntegerField(default=0, verbose_name="Позиция")
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=ACTIVE, verbose_name="Статус")
    completed_at = models.DateTimeField(blank=True, null=True, verbose_name="Завершена")
    archived_at = models.DateTimeField(blank=True, null=True, verbose_name="Архивирована")

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = "Смета проекта"
        verbose_name_plural = "Сметы проектов"
        ordering = ("position", "id")


class EstimateItem(BaseModel):
    """Planned product: one row per product. `price` = the price when it was added, the plan sum doesn't move with
    the catalog."""
    estimate = models.ForeignKey(Estimate, on_delete=models.CASCADE, related_name="items", verbose_name="Смета")
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="+", verbose_name="Товар")
    quantity = models.DecimalField(**QUANTITY, validators=[MinValueValidator(0)], verbose_name="План, количество")
    price = models.DecimalField(max_digits=18, decimal_places=2, verbose_name="Цена при добавлении")
    comment = models.CharField(max_length=255, blank=True, default="", verbose_name="Комментарий")
    position = models.PositiveIntegerField(default=0, verbose_name="Позиция")
    # taken out of the plan by the customer; "undo" brings the row back
    removed_at = models.DateTimeField(blank=True, null=True, verbose_name="Удалена из сметы")

    def __str__(self):
        return f"{self.estimate_id}: {self.product_id} x {self.quantity}"

    class Meta:
        verbose_name = "Позиция сметы"
        verbose_name_plural = "Позиции смет"
        ordering = ("position", "id")
        constraints = [models.UniqueConstraint(fields=["estimate", "product"], name="uniq_estimate_product")]


class EstimateUsage(BaseModel):
    """One "used" mark of the customer; a canceled one stays in the history and counts nothing."""
    PARTIAL, FINISHED = "partial", "finished"
    MODE_CHOICES = (
        (PARTIAL, "Использовано частично"),
        (FINISHED, "Закончилось"),
    )

    estimate = models.ForeignKey(Estimate, on_delete=models.CASCADE, related_name="usages", verbose_name="Смета")
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="+", verbose_name="Товар")
    mode = models.CharField(max_length=10, choices=MODE_CHOICES, verbose_name="Отметка")
    quantity = models.DecimalField(**QUANTITY, verbose_name="Количество")
    platform = models.CharField(max_length=10, choices=platforms.CHOICES, blank=True, default="",
                                verbose_name="Платформа")
    # made by the client for every tap: the same request sent twice is one mark
    request_id = models.CharField(max_length=64, verbose_name="ID запроса")
    canceled_at = models.DateTimeField(blank=True, null=True, verbose_name="Отменена")

    def __str__(self):
        return f"{self.estimate_id}: {self.product_id} -{self.quantity}"

    class Meta:
        verbose_name = "Расход по смете"
        verbose_name_plural = "Расходы по сметам"
        ordering = ("-created_at", "-id")
        constraints = [models.UniqueConstraint(fields=["estimate", "request_id"], name="uniq_estimate_usage_request")]
        indexes = [models.Index(fields=["estimate", "product"], name="idx_estimate_usage_product")]
