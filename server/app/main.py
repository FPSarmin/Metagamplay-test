from typing import AsyncGenerator, List

from fastapi import FastAPI, HTTPException
from models import Account, Item
from contextlib import asynccontextmanager
from database import accounts_collection, items_collection, db_client
from config import CREDITS_RANGE, ITEMS
import random

async def load_initial_items():
    if await items_collection.count_documents({}) == 0:
        await items_collection.insert_many(ITEMS)

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    print("Загрузка начальных данных...")
    await load_initial_items()
    yield
    print("Сервер завершает работу...")
    await db_client.close()

app = FastAPI(lifespan=lifespan)


# Логин (создание или получение аккаунта)
@app.post("/login/{nickname}", response_model=Account)
async def login(nickname: str):
    account = await accounts_collection.find_one({"nickname": nickname})
    new_credits = random.randint(*CREDITS_RANGE)
    if not account:
        account = Account(nickname=nickname, credits=new_credits)
        await accounts_collection.insert_one(account.model_dump())
    else:
        account = Account.model_validate(account)
        account.credits += new_credits
        await accounts_collection.update_one(
            {"nickname": nickname},
            {"$inc": {"credits": new_credits}}
        )
    return account

# Получить все предметы
@app.get("/items", response_model=List[Item])
async def get_all_items():
    items = await items_collection.find().to_list(100)
    return items

# Получить аккаунт
@app.get("/account/{nickname}", response_model=Account)
async def get_account(nickname: str):
    account = await accounts_collection.find_one({"nickname": nickname})
    if not account:
        raise HTTPException(status_code=404, detail="Аккаунт не найден")
    return account

# Купить предмет
@app.post("/buy/{nickname}/{item_name}", response_model=Account)
async def buy_item(nickname: str, item_name: str):
    account = await accounts_collection.find_one({"nickname": nickname})
    item = await items_collection.find_one({"name": item_name})

    if not account or not item:
        raise HTTPException(status_code=404, detail="Аккаунт или предмет не найден")

    if item_name in account["items"]:
        raise HTTPException(status_code=404, detail="Предмет уже куплен")

    if account["credits"] < item["price"]:
        raise HTTPException(status_code=404, detail="Недостаточно средств")

    await accounts_collection.update_one(
        {"nickname": nickname},
        {"$push": {"items": item_name}, "$inc": {"credits": -item["price"]}}
    )

    updated_account = await accounts_collection.find_one({"nickname": nickname})
    return updated_account

# Продать предмет
@app.post("/sell/{nickname}/{item_name}", response_model=Account)
async def sell_item(nickname: str, item_name: str):
    account = await accounts_collection.find_one({"nickname": nickname})
    item = await items_collection.find_one({"name": item_name})

    if not account or not item:
        raise HTTPException(status_code=404, detail="Аккаунт или предмет не найден")

    if item_name not in account["items"]:
        raise HTTPException(status_code=404, detail="Предмета нет в инвентаре")

    await accounts_collection.update_one(
        {"nickname": nickname},
        {"$pull": {"items": item_name}, "$inc": {"credits": item["price"]}}
    )

    updated_account = await accounts_collection.find_one({"nickname": nickname})
    return updated_account