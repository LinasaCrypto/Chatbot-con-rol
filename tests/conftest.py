"""Las pruebas nunca llaman a la IA real ni gastan saldo."""

import json
import os

os.environ["ANTHROPIC_API_KEY"] = ""
os.environ["LIMITE_POR_MINUTO"] = "1000"

import anthropic
import httpx2
import pytest

from app import config, ia


def evento(tipo, **datos):
    return f"event: {tipo}\ndata: {json.dumps({'type': tipo, **datos})}\n\n"


def flujo(texto, motivo):
    """Respuesta en streaming con el mismo formato que usa la API real."""
    mensaje = {
        "id": "msg_1", "type": "message", "role": "assistant", "model": "m", "content": [],
        "stop_reason": None, "stop_sequence": None,
        "usage": {"input_tokens": 1, "output_tokens": 1},
    }
    return "".join([
        evento("message_start", message=mensaje),
        evento("content_block_start", index=0, content_block={"type": "text", "text": ""}),
        evento("content_block_delta", index=0, delta={"type": "text_delta", "text": texto}),
        evento("content_block_stop", index=0),
        evento("message_delta", delta={"stop_reason": motivo, "stop_sequence": None},
               usage={"output_tokens": 5}),
        evento("message_stop"),
    ])


@pytest.fixture
def ia_simulada(monkeypatch):
    """Usa el SDK real contra un servidor falso. Devuelve las peticiones recibidas."""

    def preparar(texto="", estado=200, motivo="end_turn"):
        recibidas = []

        def servidor(peticion):
            recibidas.append(json.loads(peticion.content))
            if estado != 200:
                return httpx2.Response(estado, json={"type": "error", "error": {
                    "type": "api_error", "message": "x"}})
            return httpx2.Response(
                200, text=flujo(texto, motivo), headers={"content-type": "text/event-stream"}
            )

        falso = anthropic.Anthropic(
            api_key="prueba",
            max_retries=0,
            http_client=anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(servidor)),
        )
        monkeypatch.setattr(config, "MODO_DEMO", False)
        monkeypatch.setattr(ia, "crear_cliente", lambda: falso)
        return recibidas

    return preparar
