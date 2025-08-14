from pydantic import BaseModel
from typing import List, Optional

class Item(BaseModel):
    name: str
    price: int

class Account(BaseModel):
    nickname: str
    credits: int
    items: List[str] = []