"""A stand-in for AI: never opens the files, answers with each template's made-up examples.

For trying the screens without an account, a key or anyone's real documents. One field is
marked unclear and the last one is left empty, so both can be seen on screen.
"""
from typing import List

from ..document_templates import DocumentTemplate
from .base import DocumentFile, DocumentReader, FoundValue, ReadResult


class TestReader(DocumentReader):
    __test__ = False  # the name starts with Test, but it isn't one for pytest to run
    key = "test"
    name = "Test reader"
    description = "Doesn't open the document. Fills in made-up values, for trying things out."
    made_up = True

    def read(self, files: List[DocumentFile], template: DocumentTemplate) -> ReadResult:
        found = {}
        for position, f in enumerate(template.fields):
            if position == len(template.fields) - 1:
                found[f.key] = FoundValue(value=None)
                continue
            example = f.example or f"Sample {f.label.lower()}"
            found[f.key] = FoundValue(value=example, file_id=files[0].id, page=1, quote=example,
                                      unclear=position == 3)
        return ReadResult(model="made-up values", fields=found)
