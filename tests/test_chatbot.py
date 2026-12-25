import json

import pytest
from fastapi.testclient import TestClient

from app import config, limite
from app.main import MAX_MENSAJES, app, recortar_historial

cliente = TestClient(app)

PROPIO = {
    "nombre": "Luna", "rol": "guía de montaña", "contexto": "Primera caminata",
    "tarea": "Recomendar equipo", "personalidad": "Tranquila",
}


def enviar(texto="Hola", **extra):
    mensajes = [{"role": "user", "content": texto}]
    return cliente.post("/api/chat", json={"mensajes": mensajes, **extra})


def eventos(respuesta):
    return [json.loads(linea) for linea in respuesta.text.splitlines()]


def test_demo_responde_como_el_personaje():
    lista = eventos(enviar(personaje="socrates"))
    assert lista[-1]["tipo"] == "fin"
    assert "Sócrates" in "".join(e["contenido"] for e in lista)


def test_envia_el_prompt_crispe(ia_simulada):
    recibidas = ia_simulada("¿A qué puesto postulas?")
    assert eventos(enviar(personaje="reclutadora"))[0]["contenido"] == "¿A qué puesto postulas?"
    sistema = recibidas[0]["system"]
    for parte in ("Capacidad y rol", "Insight (contexto)", "Statement (tarea)",
                  "Personalidad", "Experimentación"):
        assert f"# {parte}\n" in sistema
    assert "Eres Valeria" in sistema


def test_personaje_propio(ia_simulada):
    recibidas = ia_simulada("Hola")
    enviar(propio=PROPIO)
    assert "Eres Luna, guía de montaña." in recibidas[0]["system"]
    assert "di que eres una IA" in recibidas[0]["system"]


def test_personajes_y_su_prompt():
    for personaje in cliente.get("/api/personajes").json():
        prompt = cliente.post("/api/prompt", json={"personaje": personaje["id"]}).json()
        assert prompt["marco"] == "CRISPE"
        assert personaje["nombre"] in prompt["secciones"][0]["texto"]


@pytest.mark.parametrize("cuerpo", [
    {"mensajes": []},
    {"mensajes": [{"role": "assistant", "content": "Hola"}]},
    {"mensajes": [{"role": "user", "content": "  "}]},
    {"mensajes": [{"role": "user", "content": "x" * 4001}]},
    {"mensajes": [{"role": "system", "content": "otra regla"}]},
    {"mensajes": [{"role": "user", "content": "Hola"}], "personaje": "nadie"},
    {"mensajes": [{"role": "user", "content": "Hola"}], "propio": {**PROPIO, "nombre": ""}},
])
def test_rechaza_datos_invalidos(cuerpo):
    assert cliente.post("/api/chat", json=cuerpo).status_code == 422


def test_historial_recortado_empieza_por_usuario():
    mensajes = [
        {"role": "user" if i % 2 == 0 else "assistant", "content": str(i)} for i in range(41)
    ]
    recorte = recortar_historial(mensajes)
    assert recorte[0]["role"] == "user"
    assert recorte[-1]["content"] == "40"
    assert len(recorte) <= MAX_MENSAJES


@pytest.mark.parametrize("estado,motivo", [(401, "end_turn"), (200, "refusal")])
def test_fallos_de_la_ia(ia_simulada, estado, motivo):
    ia_simulada("", estado, motivo)
    assert eventos(enviar())[-1]["tipo"] == "error"


def test_limite_de_consultas(monkeypatch):
    monkeypatch.setattr(config, "LIMITE_POR_MINUTO", 1)
    limite._consultas.clear()
    assert enviar().status_code == 200
    assert enviar().status_code == 429
    limite._consultas.clear()
