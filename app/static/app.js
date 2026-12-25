import { $, conectarPrompt, crear, enviarJson, pedir } from "./comun.js";

const PROPIO = "propio";
const CLAVE = "chatbot-personajes";
const CONTROLES = ["enviar", "nuevo", "personaje"];
// Cada personaje conserva su propia conversación en este navegador.
const guardado = leerGuardado();
let personajes = [];
let ocupado = false;

function leerGuardado() {
  try {
    const datos = JSON.parse(localStorage.getItem(CLAVE));
    if (datos?.chats && datos?.propio) return datos;
  } catch {
    // Datos dañados o sin permiso: se empieza de cero.
  }
  return { chats: {}, propio: {}, actual: "" };
}

function guardar() {
  try {
    localStorage.setItem(CLAVE, JSON.stringify(guardado));
  } catch {
    // Sin espacio o sin permiso: el chat sigue, pero no se guarda.
  }
}

const historial = () => guardado.chats[$("personaje").value] ?? [];

function eleccion() {
  if ($("personaje").value !== PROPIO) return { personaje: $("personaje").value };
  return { propio: Object.fromEntries(new FormData($("propio"))) };
}

const actualizarPrompt = conectarPrompt(async () => {
  if ($("personaje").value === PROPIO && !$("propio").checkValidity()) {
    throw new Error("Completa los datos del personaje para ver su prompt.");
  }
  return enviarJson("/api/prompt", eleccion());
});

// Muestra código, negritas y `código corto` sin interpretar HTML.
function pintarTexto(elemento, texto) {
  elemento.replaceChildren();
  texto.split("```").forEach((parte, i) => {
    if (i % 2 === 1) {
      const pre = crear("pre");
      pre.append(crear("code", parte.replace(/^[\w+#-]*\n/, "").trimEnd()));
      elemento.append(pre);
      return;
    }
    for (const trozo of parte.split(/(\*\*[^*\n]+\*\*|`[^`\n]+`)/)) {
      if (/^\*\*.+\*\*$/.test(trozo)) elemento.append(crear("strong", trozo.slice(2, -2)));
      else if (/^`.+`$/.test(trozo)) elemento.append(crear("code", trozo.slice(1, -1)));
      else elemento.append(trozo);
    }
  });
}

function agregarMensaje(rol, texto) {
  $("mensajes").querySelector(".vacio")?.remove();
  const elemento = crear("div", rol === "user" ? texto : "", `mensaje ${rol}`);
  if (rol === "assistant") pintarTexto(elemento, texto);
  $("mensajes").append(elemento);
  $("mensajes").scrollTop = $("mensajes").scrollHeight;
  return elemento;
}

function mostrarChat() {
  const actual = personajes.find((p) => p.id === $("personaje").value);
  $("propio").hidden = Boolean(actual);
  $("rol").textContent = actual ? `${actual.rol[0].toUpperCase()}${actual.rol.slice(1)}.` : "";
  $("error").textContent = "";
  $("mensajes").replaceChildren(crear("p", "Escribe un mensaje para empezar. La conversación se guarda solo en este navegador.", "suave vacio"));
  historial().forEach((m) => agregarMensaje(m.role, m.content));
  actualizarPrompt();
}

// Lee la respuesta línea por línea mientras el servidor la envía.
async function* leerEventos(respuesta) {
  const lector = respuesta.body.pipeThrough(new TextDecoderStream()).getReader();
  let pendiente = "";
  while (true) {
    const { value, done } = await lector.read();
    if (done) return;
    const lineas = (pendiente + value).split("\n");
    pendiente = lineas.pop();
    for (const linea of lineas) if (linea) yield JSON.parse(linea);
  }
}

async function enviar(pregunta) {
  ocupado = true;
  CONTROLES.forEach((id) => { $(id).disabled = true; });
  $("error").textContent = "";
  const burbujaPregunta = agregarMensaje("user", pregunta);
  const burbuja = agregarMensaje("assistant", "");
  burbuja.classList.add("pensando");
  const mensajes = [...historial(), { role: "user", content: pregunta }];
  let texto = "";
  let completa = false;

  try {
    const respuesta = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mensajes, ...eleccion() }),
    });
    if (!respuesta.ok) {
      const { detail } = await respuesta.json().catch(() => ({}));
      throw new Error(typeof detail === "string" ? detail : "No se pudo enviar el mensaje.");
    }
    for await (const evento of leerEventos(respuesta)) {
      if (evento.tipo === "error") throw new Error(evento.contenido);
      if (evento.tipo === "fin") completa = true;
      if (evento.tipo === "texto") {
        const caja = $("mensajes");
        const alFinal = caja.scrollHeight - caja.scrollTop - caja.clientHeight < 60;
        texto += evento.contenido;
        burbuja.classList.remove("pensando");
        pintarTexto(burbuja, texto);
        if (alFinal) caja.scrollTop = caja.scrollHeight;
      }
    }
    if (!completa || !texto.trim()) throw new Error("La respuesta llegó incompleta. Intenta de nuevo.");
    guardado.chats[$("personaje").value] = [...mensajes, { role: "assistant", content: texto }].slice(-100);
    guardar();
  } catch (error) {
    // Se devuelve el mensaje al cuadro de texto para poder reintentar.
    burbuja.remove();
    burbujaPregunta.remove();
    if (!$("entrada").value) $("entrada").value = pregunta;
    $("error").textContent = error instanceof TypeError ? "No hay conexión con el servidor." : error.message;
  } finally {
    ocupado = false;
    CONTROLES.forEach((id) => { $(id).disabled = false; });
    $("entrada").focus();
  }
}

$("formulario").addEventListener("submit", (evento) => {
  evento.preventDefault();
  const pregunta = $("entrada").value.trim();
  if (!pregunta || ocupado) return;
  if ($("personaje").value === PROPIO && !$("propio").reportValidity()) return;
  $("entrada").value = "";
  enviar(pregunta);
});

$("entrada").addEventListener("keydown", (evento) => {
  if (evento.key === "Enter" && !evento.shiftKey && !evento.isComposing) {
    evento.preventDefault();
    $("formulario").requestSubmit();
  }
});

$("personaje").addEventListener("change", () => {
  guardado.actual = $("personaje").value;
  guardar();
  mostrarChat();
});

$("propio").addEventListener("submit", (evento) => evento.preventDefault());
$("propio").addEventListener("change", () => {
  guardado.propio = Object.fromEntries(new FormData($("propio")));
  guardar();
  actualizarPrompt();
});

$("nuevo").addEventListener("click", () => {
  delete guardado.chats[$("personaje").value];
  guardar();
  mostrarChat();
  $("entrada").focus();
});

async function iniciar() {
  personajes = await pedir("/api/personajes");
  $("personaje").append(
    ...personajes.map((p) => new Option(p.nombre, p.id)), new Option("Crear mi personaje", PROPIO),
  );
  for (const [campo, valor] of Object.entries(guardado.propio)) {
    if ($(`p-${campo}`)) $(`p-${campo}`).value = valor;
  }
  if ([...$("personaje").options].some((o) => o.value === guardado.actual)) {
    $("personaje").value = guardado.actual;
  }
  mostrarChat();
}

iniciar().catch((error) => { $("error").textContent = error.message; });
