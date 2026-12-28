"""Gemini, Google's AI, through the Gemini API (keys from Google AI Studio).

An admin enters the API key and chooses the model in Admin settings. The files travel
inside the request: nothing is left in Google's file storage. Gemini answers in a fixed
JSON shape built from the template, so it can only fill in the fields the template has.

Only use a key from a Google Cloud project with billing turned on. On the free tier Google
uses what it is sent to improve its products, and people at Google may read it.

The key goes in a header, never in the address, so it can't end up in a log. Google's own
error messages aren't passed on: they could repeat part of the request.
"""
import base64
import json
import logging
import os
import re
from typing import Dict, List, Optional, Tuple

import requests

from .. import preview
from ..document_templates import DocumentTemplate
from .base import DocumentFile, DocumentReader, FoundValue, ModelOption, ReaderError, ReaderSetup, ReadResult

logger = logging.getLogger(__name__)

API = "https://generativelanguage.googleapis.com/v1beta"
TIMEOUT = (10, 300)  # seconds to connect, seconds to answer: a long scan takes a while
SENT_AS_IS = {"application/pdf", "image/jpeg", "image/png", "image/webp", "image/heic", "image/heif"}
MAX_PHOTO = 4 * 1024 * 1024  # bigger photos are sent as a smaller JPEG, which reads just as well
MAX_REQUEST = 40 * 1024 * 1024  # Gemini takes about 50 MB of PDF in one request; this leaves room
SAFETY = ("HARM_CATEGORY_HARASSMENT", "HARM_CATEGORY_HATE_SPEECH", "HARM_CATEGORY_SEXUALLY_EXPLICIT",
          "HARM_CATEGORY_DANGEROUS_CONTENT")  # a police report describes injuries; it must still be read
# Models that make pictures, sound or embeddings, or that drive a computer: not for reading.
NOT_FOR_READING = ("embedding", "tts", "image", "audio", "live", "aqa", "computer-use", "robotics", "research",
                   "customtools")

INSTRUCTIONS = """You read documents that clients of a personal injury law firm upload, and copy \
values from them for the firm's staff to check.
Copy only what is printed or written in the files. Never guess, never fill in a value from \
general knowledge, and never make one up. If a value isn't in the files, give null.
If you can read a value only in part, or you aren't sure of it, give your best reading and \
set unclear to true."""


def _version(model_id: str) -> Tuple[float, int, int]:
    """For sorting: newer first, then Pro, Flash, Flash-Lite; finished models before previews."""
    found = re.match(r"gemini-(\d+(?:\.\d+)?)-(pro|flash)(-lite)?", model_id)
    if not found:
        return (0.0, 9, 1)
    kind = 2 if found.group(3) else (0 if found.group(2) == "pro" else 1)
    early = 1 if re.search(r"preview|exp", model_id) else 0
    return (float(found.group(1)), kind, early)


def _recommended(ids: List[str]) -> Optional[str]:
    """The newest finished Flash: reads cards and forms well, quickly and cheaply."""
    finished = [i for i in ids if re.fullmatch(r"gemini-\d+(\.\d+)?-flash", i)]
    return max(finished, key=_version) if finished else None


class GeminiReader(DocumentReader):
    key = "gemini"
    name = "Gemini (Google)"
    description = "Google's Gemini reads the photos and PDFs and fills in the fields for staff to check."
    needs_key = True
    key_url = "https://aistudio.google.com/apikey"
    key_note = ("Use a key from a Google Cloud project with billing turned on. On the free tier Google "
                "uses what it is sent to improve its products, and people at Google may read it.")

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None, key_unreadable: bool = False):
        self.api_key, self.model, self.key_unreadable = api_key, model, key_unreadable

    def configured(self, setup: ReaderSetup) -> "GeminiReader":
        return GeminiReader(setup.api_key, setup.model, setup.key_unreadable)

    def missing_setup(self) -> Optional[str]:
        if self.key_unreadable:
            return "The saved Gemini key can't be opened on this server any more. Enter it again."
        if not self.api_key:
            return "Enter a Gemini API key."
        if not self.model:
            return "Choose a Gemini model."
        return None

    # ------------------------------------------------------------ talking to Google

    def _call(self, method: str, path: str, api_key: str, **kwargs) -> dict:
        try:
            response = requests.request(method, API + path, headers={"x-goog-api-key": api_key},
                                        timeout=TIMEOUT, **kwargs)
        except requests.Timeout:
            raise ReaderError("Gemini took too long to answer. It will be tried again.", retry=True)
        except requests.RequestException:
            raise ReaderError("Gemini couldn't be reached. It will be tried again.", retry=True)
        if response.ok:
            try:
                return response.json()
            except ValueError:
                raise ReaderError("Gemini's answer couldn't be understood. It will be tried again.", retry=True)
        raise self._problem(response)

    @staticmethod
    def _problem(response: requests.Response) -> ReaderError:
        try:
            error = response.json().get("error") or {}
        except ValueError:
            error = {}
        reasons = {d.get("reason") for d in error.get("details") or [] if isinstance(d, dict)}
        status = error.get("status") or ""
        logger.warning("Gemini answered %s %s %s", response.status_code, status, ",".join(sorted(r for r in reasons if r)))
        code = response.status_code
        if "API_KEY_INVALID" in reasons or code == 401:
            return ReaderError("Google refused the Gemini API key. An admin can enter it again in Admin settings.")
        if code == 403:
            return ReaderError("This Gemini API key isn't allowed to use Gemini. Check its project in Google AI Studio.")
        if code == 404:
            return ReaderError("The chosen Gemini model isn't available any more. An admin can choose another in Admin settings.")
        if code == 413:
            return ReaderError("This document is too big for Gemini to read. Look at it yourself.")
        if code == 429:
            return ReaderError("The firm's Gemini limit was reached for now. It will be tried again.", retry=True)
        if code >= 500:
            return ReaderError("Gemini didn't answer. It will be tried again.", retry=True)
        return ReaderError("Gemini couldn't read this document.")

    # ------------------------------------------------------------ models

    def list_models(self, api_key: str) -> List[ModelOption]:
        found: Dict[str, str] = {}
        page = None
        for _ in range(10):
            params = {"pageSize": 1000, **({"pageToken": page} if page else {})}
            answer = self._call("GET", "/models", api_key, params=params)
            for m in answer.get("models") or []:
                model_id = (m.get("name") or "").removeprefix("models/")
                if (model_id.startswith("gemini-") and "generateContent" in (m.get("supportedGenerationMethods") or [])
                        and not any(word in model_id for word in NOT_FOR_READING)):
                    found[model_id] = m.get("displayName") or model_id
            page = answer.get("nextPageToken")
            if not page:
                break
        best = _recommended(list(found))

        def order(model_id: str):
            version, kind, early = _version(model_id)
            return (model_id != best, -version, kind, early, model_id)

        return [ModelOption(id=i, name=found[i], recommended=i == best) for i in sorted(found, key=order)]

    # ------------------------------------------------------------ reading

    @staticmethod
    def _file(f: DocumentFile) -> Tuple[bytes, str]:
        """The file as Gemini takes it: PDFs and most photos as they are, the rest as a JPEG."""
        if f.content_type in SENT_AS_IS and (f.content_type == "application/pdf" or os.path.getsize(f.path) <= MAX_PHOTO):
            with open(f.path, "rb") as handle:
                return handle.read(), f.content_type
        picture = preview.as_jpeg(f.path)
        if picture is None:
            raise ReaderError("One of the files can't be opened as a picture. Look at it yourself.")
        return picture, "image/jpeg"

    @staticmethod
    def _schema(template: DocumentTemplate) -> dict:
        found = {
            "type": "OBJECT",
            "properties": {
                "key": {"type": "STRING", "enum": [f.key for f in template.fields]},
                "value": {"type": "STRING", "nullable": True},
                "file": {"type": "INTEGER", "nullable": True},
                "page": {"type": "INTEGER", "nullable": True},
                "quote": {"type": "STRING", "nullable": True},
                "unclear": {"type": "BOOLEAN"},
            },
            "required": ["key", "value", "unclear"],
            "propertyOrdering": ["key", "value", "file", "page", "quote", "unclear"],
        }
        return {
            "type": "OBJECT",
            "properties": {
                "matches": {"type": "BOOLEAN"},
                "readable": {"type": "BOOLEAN"},
                "note": {"type": "STRING", "nullable": True},
                "fields": {"type": "ARRAY", "items": found},
            },
            "required": ["matches", "readable", "fields"],
            "propertyOrdering": ["matches", "readable", "note", "fields"],
        }

    @staticmethod
    def _ask(template: DocumentTemplate, count: int) -> str:
        kinds = {"date": "a date; write it as MM/DD/YYYY",
                 "vin": "a 17-character vehicle identification number; copy every character exactly",
                 "long_text": "may run to several sentences"}
        lines = []
        for f in template.fields:
            about = "; ".join(x for x in (f.hint, kinds.get(f.type, "")) if x)
            lines.append(f"- {f.key} ({f.label})" + (f": {about}" if about else ""))
        files = "this file" if count == 1 else f"these {count} files"
        return "\n".join([
            f"{files.capitalize()} should be: {template.name}. {template.description}".strip(),
            "",
            "Find these values:",
            *lines,
            "",
            "Give one entry in fields for every value above, with:",
            "- value: as written in the document (dates as MM/DD/YYYY), or null if it isn't there",
            "- file: the number of the file it is in",
            "- page: the page of that file (1 for a photo)",
            "- quote: the exact words in the document it comes from, as few as possible",
            "- unclear: true if it is hard to read, partly hidden, or you aren't sure of it",
            "Also give:",
            f"- matches: false if {files} are not {template.name} at all",
            "- readable: false if they are too blurry, dark or cut off to read",
            "- note: one short sentence for staff when something is wrong (for example, the back of a "
            "card is missing), otherwise null. Don't repeat personal details in the note.",
        ])

    def read(self, files: List[DocumentFile], template: DocumentTemplate) -> ReadResult:
        parts, total = [], 0
        for number, f in enumerate(files, start=1):
            data, mime_type = self._file(f)
            total += len(data)
            if total > MAX_REQUEST:
                raise ReaderError("These files are too big for Gemini to read together. Look at them yourself.")
            parts.append({"text": f"File {number}:"})
            parts.append({"inlineData": {"mimeType": mime_type, "data": base64.b64encode(data).decode()}})
        parts.append({"text": self._ask(template, len(files))})
        body = {
            "systemInstruction": {"parts": [{"text": INSTRUCTIONS}]},
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": {"responseMimeType": "application/json", "responseSchema": self._schema(template)},
            "safetySettings": [{"category": c, "threshold": "BLOCK_NONE"} for c in SAFETY],
        }
        answer = self._call("POST", f"/models/{self.model}:generateContent", self.api_key, json=body)
        return self._result(answer, files)

    def _result(self, answer: dict, files: List[DocumentFile]) -> ReadResult:
        candidates = answer.get("candidates") or []
        if not candidates:
            raise ReaderError("Gemini wouldn't read this document. Look at it yourself.")
        finish = candidates[0].get("finishReason")
        if finish == "MAX_TOKENS":
            raise ReaderError("Gemini's answer was cut off. Try reading the document again.")
        if finish not in (None, "STOP"):
            raise ReaderError("Gemini wouldn't read this document. Look at it yourself.")
        text = "".join(p.get("text", "") for p in (candidates[0].get("content") or {}).get("parts") or []
                       if not p.get("thought"))
        try:
            data = json.loads(text)
            if not isinstance(data, dict):
                raise ValueError
        except ValueError:
            raise ReaderError("Gemini's answer couldn't be understood. It will be tried again.", retry=True)

        found: Dict[str, FoundValue] = {}
        for row in data.get("fields") or []:
            if not isinstance(row, dict) or not isinstance(row.get("key"), str) or row["key"] in found:
                continue
            value = row.get("value")
            value = str(value).strip() if value is not None else None
            number = row.get("file")
            page = row.get("page")
            found[row["key"]] = FoundValue(
                value=value or None,
                file_id=files[number - 1].id if isinstance(number, int) and 1 <= number <= len(files) else None,
                page=page if isinstance(page, int) and page > 0 else None,
                quote=row.get("quote") if isinstance(row.get("quote"), str) else None,
                unclear=row.get("unclear") is True,
            )
        return ReadResult(
            model=answer.get("modelVersion") or self.model or "Gemini",
            matches=data.get("matches") is not False,
            readable=data.get("readable") is not False,
            note=data.get("note") if isinstance(data.get("note"), str) else None,
            fields=found,
        )
