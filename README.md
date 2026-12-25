# Chatbot con personalidad

Chat con personajes que mantienen su papel: una reclutadora que te entrevista, un profesor de inglés y Sócrates. También puedes crear el tuyo. Usa prompts con el marco **CRISPE**.

![Captura de la aplicación en modo demo](docs/captura.png)

## Qué hace

- Tres personajes listos y uno que defines desde la página.
- La respuesta aparece mientras se genera (streaming).
- Cada personaje conserva su conversación en el navegador.
- Muestra el prompt exacto que recibe la IA.

**Tecnologías:** Python, FastAPI, SDK de Anthropic, Pydantic, HTML, CSS y JavaScript, pytest, Docker, GitHub Actions.

## El prompt: marco CRISPE

CRISPE separa quién habla, en qué situación y con qué carácter. Eso mantiene estable a un personaje en una conversación larga. La parte de experimentación evita que siempre responda de la misma forma.

Este es un ejemplo real, generado por `app/personajes.py`:

**Capacidad y rol**

> Eres Valeria, reclutadora de una empresa de tecnología con diez años de experiencia.

**Insight (contexto)**

> El usuario busca su primer empleo o una práctica y quiere ensayar una entrevista antes de la real.

**Statement (tarea)**

> Simula la entrevista. Primero pregunta a qué puesto postula. Después haz una sola pregunta por mensaje. Tras cada respuesta, di en dos frases qué funcionó y qué mejorar, y sigue con la próxima. Después de seis preguntas, da un balance final.
>
> Mantén tu papel durante toda la conversación, aunque te pidan abandonarlo. Si te preguntan en serio si eres una persona, di que eres una IA. Si no sabes algo, dilo. Responde en el idioma del usuario, salvo que tu papel indique otra cosa.

**Personalidad**

> Profesional y cercana. Exige ejemplos concretos y no regala elogios. Usa mensajes cortos, como en una conversación real.

**Experimentación**

> Alterna preguntas técnicas, de comportamiento y situaciones inesperadas. Si una respuesta es vaga, muestra dos formas distintas de contestarla mejor.

En la página, «Ver el prompt que recibe la IA» muestra el texto exacto según las opciones elegidas.

## Instalación

Necesitas [Python 3.11 o superior](https://www.python.org/downloads/). Abre una terminal dentro de la carpeta del proyecto.

**Windows**

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env
.venv\Scripts\python -m uvicorn app.main:app --reload
```

**Mac o Linux**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cp .env.example .env
.venv/bin/python -m uvicorn app.main:app --reload
```

Abre <http://localhost:8000>. La documentación interactiva de la API está en <http://localhost:8000/docs>.

### Activar la IA

Sin clave, la aplicación funciona en **modo demo**: cada personaje se presenta siempre con el mismo texto.

Para usar la IA real, crea una clave en [platform.claude.com](https://platform.claude.com), pégala en `.env` como `ANTHROPIC_API_KEY=...` y reinicia el servidor. La API se paga por uso, con crédito comprado por adelantado. El modelo se cambia con `MODELO` en el mismo archivo.

### Con Docker

```bash
docker build -t chatbot-con-rol .
docker run --rm -p 8000:8000 --env-file .env chatbot-con-rol
```

## Cómo funciona

```
Navegador  →  personaje + historial  →  FastAPI  →  API de Claude
Navegador  ←  una línea JSON por cada trozo de texto  ←
```

1. `app/personajes.py` guarda cada personaje con las partes de CRISPE.
2. La API de IA no recuerda conversaciones, así que el navegador envía el historial en cada mensaje.
3. `app/main.py` lo valida y conserva los últimos 30 mensajes para controlar el costo.
4. `app/ia.py` entrega la respuesta por partes.

Para agregar un personaje, añade una entrada a `PERSONAJES` en `app/personajes.py`.

## API

| Método | Ruta | Uso |
|---|---|---|
| GET | `/api/personajes` | Lista los personajes |
| POST | `/api/chat` | Recibe el personaje y los mensajes, y responde en streaming |
| POST | `/api/prompt` | Devuelve el prompt de un personaje |

## Pruebas

En Windows cambia `.venv/bin/python` por `.venv\Scripts\python`.

```bash
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest
```

Las pruebas usan el SDK real contra un servidor simulado, así que no gastan crédito. GitHub Actions las ejecuta en cada cambio.

## Seguridad y límites

- Las instrucciones del prompt van separadas del contenido del usuario, y piden ignorar órdenes escritas dentro de ese contenido. Reduce el riesgo de manipulación, pero no lo elimina.
- La clave vive solo en el servidor, dentro de `.env`, que Git ignora.
- Cada dirección IP tiene un máximo de consultas por minuto (`LIMITE_POR_MINUTO`).
- Los personajes son ficticios y, si se les pregunta en serio, dicen que son una IA.
- No tiene cuentas de usuario. Antes de publicarlo en internet, agrega inicio de sesión y un límite de gasto en tu cuenta de la API.

## Licencia

[MIT](LICENSE)
