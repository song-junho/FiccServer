from typing import Any, Optional
from pydantic import BaseModel



class User(BaseModel):
    id: Optional[Any] = None
    name: Optional[Any] = None
    age: Optional[Any] = None
    email: Optional[Any] = None
    is_active: Optional[Any] = None


def check_keys_only(data: dict, model: type[BaseModel], strict: bool = True):
    model_keys = set(model.__fields__.keys())
    data_keys = set(data.keys())

    missing = model_keys - data_keys
    extra = data_keys - model_keys if strict else set()

    if missing or extra:
        print(f"❌ Key mismatch! Missing={missing or None}, Extra={extra or None}")
        return False
    print("✅ Keys match exactly.")
    return True


# 테스트
ok_data = {"id": None, "name": "Alice", "age": None, "email": "a@a.com", "is_active": True}
bad_data = {"id": 1, "username": "Alice", "email": "a@a.com", "is_active": True}

check_keys_only(ok_data, User)
check_keys_only(bad_data, User)
