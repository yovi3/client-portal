"""What every document-reading AI looks like to the portal.

Each AI gets the same thing (the files and a template) and gives back the same thing
(a ReadResult). Nothing outside this package knows which AI it was, so the firm can
switch at any time.

To add one: write a module with a subclass of DocumentReader, list it in READERS
(__init__.py), and add its key to DOCUMENT_READERS_APPROVED once the firm has approved
it for client and medical documents. An AI that needs an API key sets needs_key: admins
then enter the key and choose a model in Admin settings (saved_setup.py keeps them), and
configured() hands the reader what they entered. gemini.py is one to copy.
"""
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from ..document_templates import DocumentTemplate


@dataclass(frozen=True)
class DocumentFile:
    id: int
    name: str
    path: str
    content_type: str


@dataclass
class FoundValue:
    """One field as the AI read it. value None: it isn't in the document."""
    value: Optional[str]
    file_id: Optional[int] = None
    page: Optional[int] = None
    quote: Optional[str] = None  # the words in the document it came from
    unclear: bool = False  # the AI isn't sure; staff should look twice


@dataclass
class ReadResult:
    model: str
    matches: bool = True
    readable: bool = True
    note: Optional[str] = None
    fields: Dict[str, FoundValue] = field(default_factory=dict)


class ReaderError(Exception):
    """The document couldn't be read. The message is shown to staff, so it must never
    contain anything from the document. retry: worth trying again by itself."""

    def __init__(self, message: str, retry: bool = False):
        super().__init__(message)
        self.message, self.retry = message, retry


@dataclass(frozen=True)
class ReaderSetup:
    """What an admin entered for one AI in Admin settings."""
    api_key: Optional[str] = None
    model: Optional[str] = None
    key_unreadable: bool = False  # a key is saved, but SECRET_KEY changed since


@dataclass(frozen=True)
class ModelOption:
    id: str
    name: str
    recommended: bool = False


class DocumentReader:
    key: str = ""
    name: str = ""
    description: str = ""
    made_up: bool = False  # the values aren't real; the screens say so
    needs_key: bool = False  # an admin enters an API key and chooses a model
    key_url: str = ""  # where an admin gets a key
    key_note: str = ""  # what the firm should know before entering one

    def configured(self, setup: ReaderSetup) -> "DocumentReader":
        """This AI with what the admin entered. Readers without settings are ready as they are."""
        return self

    def list_models(self, api_key: str) -> List[ModelOption]:
        """The models this key may use, best choice first. ReaderError: the key was refused."""
        return []

    def missing_setup(self) -> Optional[str]:
        """What still has to be set up on this server, or None when it is ready."""
        return None

    def read(self, files: List[DocumentFile], template: DocumentTemplate) -> ReadResult:
        """Runs in a worker thread, so it may take its time."""
        raise NotImplementedError
