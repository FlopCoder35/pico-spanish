"""Download pinned inference assets at build time, never during an HTTP request."""

import hashlib

import requests
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

REV = "751bff37182d3f1213fa05d7196b954e230abad9"
ROOT = f"https://huggingface.co/Xenova/all-MiniLM-L6-v2/resolve/{REV}/"
FILES = {
    "tokenizer.json": "da0e79933b9ed51798a3ae27893d3c5fa4a201126cef75586296df9b4d2c62a0",
    "onnx/model_quantized.onnx": "afdb6f1a0e45b715d0bb9b11772f032c399babd23bfc31fed1c170afc848bdb1",
}


class Command(BaseCommand):
    help = "Install the quantized MiniLM encoder and tokenizer for the phrase coach."

    def handle(self, *args, **options):
        base = settings.BASE_DIR / "weights"
        base.mkdir(exist_ok=True)
        for name, digest in FILES.items():
            file = base / name.split("/")[-1]
            if (
                file.exists()
                and hashlib.sha256(file.read_bytes()).hexdigest() == digest
            ):
                continue
            response = requests.get(ROOT + name, timeout=(10, 100))
            response.raise_for_status()
            if hashlib.sha256(response.content).hexdigest() != digest:
                raise CommandError(f"Unexpected checksum for {name}")
            tmp = file.with_suffix(".part")
            tmp.write_bytes(response.content)
            tmp.replace(file)
        self.stdout.write(self.style.SUCCESS("MiniLM files verified."))
