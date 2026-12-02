# FAQ kategoriyalari o'zgardi — admin panel uchun

Kategoriyalar hali ham **statik ro'yxat** (alohida endpoint yo'q), panelda qattiq yozilgan select / tablarni yangilash kerak. To'liq doc: `docs/admin/faq.md`.

## Yangi ro'yxat (shu tartibda)

| `category` | O'zbekcha | Ruscha | O'zgarish |
| --- | --- | --- | --- |
| `general` | Umumiy savollar | Общие вопросы | nomi o'zgardi (oldin Umumiy / Общие) |
| `technical` | Texnik | Технические | — |
| `payment` | Buyurtma va to‘lov | Заказ и оплата | nomi o'zgardi (oldin To'lov / Оплата) |
| `orders` | Qaytarish va bekor qilish | Возврат и отмена | nomi o'zgardi (oldin Buyurtmalar / Заказы) |
| `delivery` | Yetkazib berish | Доставка | — |
| `pickup` | Olib ketish va do'konlar | Самовывоз и магазины | **yangi** |
| `legal` | Yuridik shaxslar uchun | Для юридических лиц | **yangi** |
| `pro` | PRO loyihalari | PRO-проекты | **yangi** |

| Endpoint | Oldin | Hozir | Eski front buziladimi |
| --- | --- | --- | --- |
| `POST / PATCH faq-items/` `category` | 5 ta qiymat | + `pickup`, `legal`, `pro` | yo'q — eski qiymatlar o'z joyida |
| `GET faq-items/` `category_name` | Общие / Оплата / Заказы | Общие вопросы / Заказ и оплата / Возврат и отмена | yo'q — faqat matn |
| `GET faq-items/?category=` filtri | 5 ta qiymat | + `pickup`, `legal`, `pro` | yo'q |

Kalitlar (`general`, `payment`, `orders`) o'zgarmadi — mavjud savollar o'z kategoriyasida qoladi, hech narsa ko'chmaydi.

`legal` kategoriyasi bilan `page_keys` dagi `legal-entities` sahifa kaliti — boshqa-boshqa narsa: kategoriya = FAQ sahifasidagi tab, `page_keys` = savol qaysi sahifalarda chiqishi.

## Frontda qilinadigan ishlar

1. Kategoriya select / tablariga `pickup`, `legal`, `pro` ni qo'shing (yuqoridagi tartibda).
2. `general`, `payment`, `orders` nomlarini yangilang (panel nomni o'zi yozsa).
3. `?category=` filtriga ham yangi 3 tasini qo'shing.
