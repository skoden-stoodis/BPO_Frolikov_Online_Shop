from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.database import init_db
from app.routers import auth, users, addresses, categories, products, cart, orders, reviews, coupons


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(
    title="Online Shop API",
    description="Курсовая работа: бэкенд интернет-магазина (REST API, аутентификация + авторизация)",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(addresses.router)
app.include_router(categories.router)
app.include_router(products.router)
app.include_router(cart.router)
app.include_router(orders.router)
app.include_router(reviews.router)
app.include_router(coupons.router)


@app.get("/api/health", tags=["health"])
async def health_check():
    return {"status": "ok"}
