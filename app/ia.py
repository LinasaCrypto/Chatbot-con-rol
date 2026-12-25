"""Conversación con la IA, recibida por partes (streaming)."""

import time
from collections.abc import Iterator
from functools import lru_cache

import anthropic

from app import config
from app.errores_ia import ErrorIA, traducir_error
from app.personajes import Personaje


@lru_cache
def crear_cliente() -> anthropic.Anthropic:
    return anthropic.Anthropic(api_key=config.API_KEY)


def responder(mensajes: list[dict], personaje: Personaje) -> Iterator[str]:
    """Entrega la respuesta en trozos de texto, a medida que se genera."""
    if config.MODO_DEMO:
        yield from _responder_demo(personaje)
        return

    try:
        with crear_cliente().messages.stream(
            model=config.MODELO,
            max_tokens=8000,
            output_config={"effort": "low"},  # respuestas rápidas para un chat
            system=personaje.prompt().texto(),
            messages=mensajes,
        ) as flujo:
            yield from flujo.text_stream
            motivo = flujo.get_final_message().stop_reason
    except anthropic.APIError as error:
        raise traducir_error(error) from error

    if motivo == "refusal":
        raise ErrorIA("La IA no puede responder a esa consulta. Prueba con otra.")
    if motivo == "max_tokens":
        yield "\n\n(Respuesta cortada por ser muy larga. Pide que continúe.)"


def _responder_demo(personaje: Personaje) -> Iterator[str]:
    texto = (
        f"Hola, soy **{personaje.nombre}**, {personaje.rol}. Esta es una respuesta de "
        "demostración, siempre igual. Con tu clave en el archivo `.env` podré conversar contigo."
    )
    for palabra in texto.split(" "):
        yield palabra + " "
        time.sleep(0.02)
