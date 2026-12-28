"""Each AI's API key and model, as an admin entered them in Admin settings.

They live in app_settings. A key is encrypted with the server's SECRET_KEY, never goes back
to the browser (only its last four characters do) and is never logged. If SECRET_KEY
changes, a saved key can't be opened any more and an admin enters it again.
"""
import base64
import datetime
import hashlib
from typing import Optional

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy.orm import Session

from ... import models
from ...config import get_settings
from .base import ReaderSetup

settings = get_settings()


def _fernet() -> Fernet:
    digest = hashlib.sha256(("document-ai-keys:" + settings.secret_key).encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def key_name(reader_key: str) -> str:
    return f"reader.{reader_key}.api_key"


def model_name(reader_key: str) -> str:
    return f"reader.{reader_key}.model"


def load(db: Session, reader_key: str) -> ReaderSetup:
    key_row = db.get(models.AppSetting, key_name(reader_key))
    model_row = db.get(models.AppSetting, model_name(reader_key))
    api_key, unreadable = None, False
    if key_row and key_row.value:
        try:
            api_key = _fernet().decrypt(key_row.value.encode()).decode()
        except InvalidToken:
            unreadable = True
    return ReaderSetup(api_key=api_key, model=model_row.value if model_row else None, key_unreadable=unreadable)


def key_row(db: Session, reader_key: str) -> Optional[models.AppSetting]:
    row = db.get(models.AppSetting, key_name(reader_key))
    return row if row and row.value else None


def key_hint(setup: ReaderSetup) -> Optional[str]:
    """Enough of the key to recognise it: its last four characters."""
    return f"…{setup.api_key[-4:]}" if setup.api_key else None


def _put(db: Session, name: str, value: Optional[str], user: models.User) -> None:
    row = db.get(models.AppSetting, name)
    if row is None:
        row = models.AppSetting(key=name)
        db.add(row)
    row.value = value
    row.updated_at = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    row.updated_by_user_id = user.id


def save_key(db: Session, reader_key: str, api_key: Optional[str], user: models.User) -> None:
    """None removes the key. The caller commits."""
    _put(db, key_name(reader_key), _fernet().encrypt(api_key.encode()).decode() if api_key else None, user)


def save_model(db: Session, reader_key: str, model: Optional[str], user: models.User) -> None:
    """The caller commits."""
    _put(db, model_name(reader_key), model, user)
