"""The AIs that can read documents, and which one the firm has chosen.

Two steps stand between an AI and the firm's documents: it must be approved on the server
(DOCUMENT_READERS_APPROVED), and an admin must choose it in Admin settings. An AI that needs
an API key (needs_key) also waits for an admin to enter the key and choose a model. Until all
of that is done, nothing is read.
"""
from typing import List, Optional

from sqlalchemy.orm import Session

from ... import models
from ...config import get_settings
from . import saved_setup
from .base import DocumentFile, DocumentReader, FoundValue, ModelOption, ReaderError, ReaderSetup, ReadResult
from .gemini import GeminiReader
from .test_reader import TestReader

READERS = {r.key: r for r in (TestReader(), GeminiReader())}
SETTING_KEY = "document_reader"

settings = get_settings()


def approved_readers() -> List[DocumentReader]:
    return [READERS[k] for k in settings.document_readers_approved if k in READERS]


def approved_reader(key: Optional[str]) -> Optional[DocumentReader]:
    return next((r for r in approved_readers() if r.key == key), None)


def configured(db: Session, reader: DocumentReader) -> DocumentReader:
    """The reader with the key and model an admin entered, if it takes any."""
    return reader.configured(saved_setup.load(db, reader.key)) if reader.needs_key else reader


def get_reader(db: Session, key: Optional[str]) -> Optional[DocumentReader]:
    """The reader with this key, if it is approved and set up."""
    reader = approved_reader(key)
    if reader is None:
        return None
    reader = configured(db, reader)
    return reader if reader.missing_setup() is None else None


def active_reader(db: Session) -> Optional[DocumentReader]:
    """The AI chosen in Admin settings. None: documents aren't read."""
    chosen = db.get(models.AppSetting, SETTING_KEY)
    return get_reader(db, chosen.value) if chosen else None


__all__ = ["DocumentFile", "DocumentReader", "FoundValue", "ModelOption", "ReaderError", "ReaderSetup", "ReadResult",
           "READERS", "SETTING_KEY", "active_reader", "approved_reader", "approved_readers", "configured",
           "get_reader", "saved_setup"]
