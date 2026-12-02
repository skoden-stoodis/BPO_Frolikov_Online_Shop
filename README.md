# Online Shop API - курсовая работа
Бэкенд интернет-магазина: REST API на FastAPI + PostgreSQL (SQLAlchemy async).
Аутентификация по JWT (access + refresh), авторизация по ролям (customer/admin) и владению ресурсом.

## Структура
```
app/
  main.py          точка входа
  config.py        настройки из .env
  database.py      подключение к БД
  security.py      пароли (bcrypt), JWT
  dependencies.py  get_current_user, require_admin
  models.py        таблицы
  schemas.py       схемы запросов/ответов
  routers/         auth, users, addresses, categories, products,
                   cart, orders, reviews, coupons
scripts/           create_admin.py, manual_check.py
```

## Эндпоинты
- **Auth:** POST `/api/auth/register`, `/login`, `/refresh`, `/logout`
- **Users:** GET/PUT `/api/users/me`, GET `/api/users/{id}` (admin)
- **Addresses:** GET, POST `/api/addresses`; PUT, DELETE `/api/addresses/{id}`
- **Categories:** GET `/api/categories`; POST, PUT, DELETE (admin)
- **Products:** GET `/api/products`, `/api/products/{id}`; POST, PUT, DELETE (admin)
- **Cart:** GET `/api/cart`; POST `/api/cart/items`; PUT, DELETE `/api/cart/items/{id}`
- **Orders:** POST, GET `/api/orders`; GET `/api/orders/{id}`; PATCH `/{id}/cancel`; PATCH `/{id}/status` (admin)
- **Reviews:** GET, POST `/api/products/{id}/reviews`; DELETE `/api/reviews/{id}`
- **Coupons (admin):** GET, POST `/api/coupons`; PATCH `/{id}/deactivate`; GET `/validate/{code}` (любой пользователь)
- GET `/api/health`

Документация: `/docs` (Swagger), `/redoc`.

## Бизнес-логика
- Оформление заказа проверяет адрес, купон и остатки, списывает товар со склада, фиксирует цену на момент покупки и очищает корзину.
- Отменить можно только заказ в статусе `pending`, остатки возвращаются.
- Статусы заказа (`paid → shipped → delivered`) меняет только админ.
- Отзыв можно оставить только на купленный товар, один раз.

## Запуск
```bash
cp .env.example .env
docker compose up -d db
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Создать админа:
```bash
python -m scripts.create_admin admin@shop.com StrongPass123 "Admin"
```

Быстрая проверка запущенного сервера: `python -m scripts.manual_check`
