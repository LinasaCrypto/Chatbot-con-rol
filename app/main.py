"""Rutas del chatbot con personajes."""

import json
from collections.abc import Iterator
from typing import Literal

from fastapi import Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, field_validator

from app import ia
from app.errores_ia import ErrorIA
from app.limite import limitar_consultas
from app.personajes import PERSONAJES, Personaje
from app.servidor import EntradaInvalida, crear_app

MAX_MENSAJES = 30  # solo se envían los últimos, para controlar el costo
MAX_PREGUNTA = 4000

app = crear_app("Chatbot con personalidad", "Personajes definidos con prompts CRISPE.")


class Eleccion(BaseModel):
    """Un personaje incluido (`personaje`) o uno inventado por el usuario (`propio`)."""

    personaje: str = "reclutadora"
    propio: Personaje | None = None

    def resolver(self) -> Personaje:
        if self.propio:
            return self.propio
        if self.personaje not in PERSONAJES:
            raise EntradaInvalida("Ese personaje no existe.")
        return PERSONAJES[self.personaje]


class Mensaje(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=60_000)


class PeticionChat(Eleccion):
    mensajes: list[Mensaje] = Field(min_length=1, max_length=200)

    @field_validator("mensajes")
    @classmethod
    def ultimo_es_del_usuario(cls, mensajes: list[Mensaje]) -> list[Mensaje]:
        ultimo = mensajes[-1]
        if ultimo.role != "user" or not ultimo.content.strip():
            raise ValueError("El último mensaje debe ser del usuario.")
        if len(ultimo.content) > MAX_PREGUNTA:
            raise ValueError(f"El mensaje supera los {MAX_PREGUNTA} caracteres.")
        return mensajes


def recortar_historial(mensajes: list[dict]) -> list[dict]:
    """Conserva los últimos mensajes. La API exige empezar por el usuario."""
    recientes = mensajes[-MAX_MENSAJES:]
    while recientes[0]["role"] != "user":
        recientes = recientes[1:]
    return recientes


@app.get("/api/personajes")
def listar_personajes() -> list[dict]:
    return [{"id": i, "nombre": p.nombre, "rol": p.rol} for i, p in PERSONAJES.items()]


@app.post("/api/prompt")
def ver_prompt(eleccion: Eleccion) -> dict:
    return eleccion.resolver().prompt().como_json()


@app.post("/api/chat", dependencies=[Depends(limitar_consultas)])
def chat(peticion: PeticionChat) -> StreamingResponse:
    """Responde con una línea JSON por evento: `texto`, `error` o `fin`."""
    personaje = peticion.resolver()
    historial = recortar_historial([m.model_dump() for m in peticion.mensajes])

    def eventos() -> Iterator[str]:
        try:
            for trozo in ia.responder(historial, personaje):
                yield _linea("texto", trozo)
        except ErrorIA as error:
            yield _linea("error", str(error))
        else:
            yield _linea("fin", "")

    return StreamingResponse(eventos(), media_type="application/x-ndjson")


def _linea(tipo: str, contenido: str) -> str:
    return json.dumps({"tipo": tipo, "contenido": contenido}, ensure_ascii=False) + "\n"
