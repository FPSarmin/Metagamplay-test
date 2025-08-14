from motor.motor_asyncio import AsyncIOMotorClient
from config import MONGO_URL

db_client = AsyncIOMotorClient(MONGO_URL)
db = db_client.metagameplay
accounts_collection = db.accounts
items_collection = db.items