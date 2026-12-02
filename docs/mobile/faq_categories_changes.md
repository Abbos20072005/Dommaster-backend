# FAQ kategoriyalari o'zgardi — mobile / sayt uchun

`GET /api/v1/faq/` javobining shakli o'zgarmadi. O'zgargani — kategoriyalar ro'yxati: 3 ta yangi kategoriya qo'shildi va 3 tasining nomi o'zgardi. To'liq doc: `docs/mobile/faq.md`.

## Yangi ro'yxat (`result[]` har doim shu tartibda keladi)

| `slug` | `name` (uz) | `name` (ru) | O'zgarish |
| --- | --- | --- | --- |
| `general` | Umumiy savollar | Общие вопросы | nomi o'zgardi |
| `technical` | Texnik | Технические | — |
| `payment` | Buyurtma va to‘lov | Заказ и оплата | nomi o'zgardi |
| `orders` | Qaytarish va bekor qilish | Возврат и отмена | nomi o'zgardi |
| `delivery` | Yetkazib berish | Доставка | — |
| `pickup` | Olib ketish va do'konlar | Самовывоз и магазины | **yangi** |
| `legal` | Yuridik shaxslar uchun | Для юридических лиц | **yangi** |
| `pro` | PRO loyihalari | PRO-проекты | **yangi** |

`name` so'rovning tilida keladi (`Accept-Language: uz` / `ru`). Faqat faol savoli bor kategoriyalar keladi — yangi kategoriyalarga admin savol qo'shmaguncha ular javobda ko'rinmaydi.

| Endpoint | Oldin | Hozir | Eski front buziladimi |
| --- | --- | --- | --- |
| `GET /api/v1/faq/` | 5 ta kategoriya | 8 ta kategoriya, `general` / `payment` / `orders` nomi yangi | yo'q, agar tablar javobdagi `result[]` dan chizilsa. Front `slug` ro'yxatini o'zi qattiq yozgan bo'lsa — yangi `slug` lar ko'rinmay qoladi |

`?page=` qiymatlari o'zgarmadi (`faq`, `courier-delivery`, `payment-methods`, `returns`, `pickup`, `legal-entities`, `pro`).

## Frontda qilinadigan ishlar

1. Tablarni javobdagi `result[]` dan, kelgan tartibda va kelgan `name` bilan chizing — nomni frontda yozmang.
2. Agar `slug` bo'yicha ikonka / stil bo'lsa, `pickup`, `legal`, `pro` uchun ham qo'shing; noma'lum `slug` ni ham ko'rsating (yashirmang).
