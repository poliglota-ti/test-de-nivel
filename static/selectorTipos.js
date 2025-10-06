// 📁 selectorTipos.js – Selección adaptativa del tipo de pregunta

import { obtenerNivelDominante } from './evaluacion.js';

/**
 * Tipos finales (6), pensados para ser conversacionales y adaptables a cualquier tema:
 * - interaccion_personal
 * - descripcion_narracion
 * - opinion_justificacion
 * - resolucion_problemas
 * - hipotesis_especulacion
 * - comparar_contrastar
 */

// 🎯 Mínimos requeridos por nivel CEFR (cobertura corta para básicos)
const COBERTURA_MINIMA = {
  A1: { interaccion_personal: 1, descripcion_narracion: 1 },
  A2: { interaccion_personal: 1, descripcion_narracion: 1, resolucion_problemas: 1 },
  B1: { interaccion_personal: 1, descripcion_narracion: 1, opinion_justificacion: 1, comparar_contrastar: 1 },
  B2: { descripcion_narracion: 1, opinion_justificacion: 1, comparar_contrastar: 1, hipotesis_especulacion: 1 },
  C1: { opinion_justificacion: 2, comparar_contrastar: 1, hipotesis_especulacion: 1, resolucion_problemas: 1 }
};

// 🗂️ Catálogo de tipos
const TODOS = [
  "interaccion_personal",
  "descripcion_narracion",
  "opinion_justificacion",
  "resolucion_problemas",
  "hipotesis_especulacion",
  "comparar_contrastar"
];

// 📚 Descripciones de cada tipo con ejemplos genéricos (se adaptan a cualquier tema)
export const DESCRIPCIONES_TIPO = {
  interaccion_personal: {
    descripcion: "Hablar de la propia vida, rutinas, gustos y experiencias relacionadas con el tema.",
    ejemplo: "Do you usually [relacionado al tema]? Why or why not?"
  },
  descripcion_narracion: {
    descripcion: "Describir personas, lugares u objetos, o contar una experiencia pasada/futura vinculada al tema.",
    ejemplo: "Describe a [lugar/experiencia] related to [tema]. What was it like?"
  },
  opinion_justificacion: {
    descripcion: "Dar un punto de vista claro y sostenerlo con razones o ejemplos.",
    ejemplo: "Do you think [aspecto del tema] is good or bad? Why?"
  },
  resolucion_problemas: {
    descripcion: "Reaccionar ante una situación práctica o social y proponer soluciones.",
    ejemplo: "If [problema relacionado al tema] happens, what would you say or do?"
  },
  hipotesis_especulacion: {
    descripcion: "Imaginar escenarios hipotéticos o futuros relacionados al tema y discutir consecuencias.",
    ejemplo: "What would happen if [cambio en el tema]?"
  },
  comparar_contrastar: {
    descripcion: "Comparar opciones, experiencias o tendencias, explicando similitudes y diferencias.",
    ejemplo: "Which is better in [tema], A or B? What are the differences?"
  }
};

// 🧠 Reglas de selección de tipos permitidos según nivel
function tiposPermitidosPorNivel(nivel) {
  switch (nivel) {
    case "A1":
      // Mantenerlo simple y concreto
      return ["interaccion_personal", "descripcion_narracion", "resolucion_problemas"];
    case "A2":
      // A2 puede empezar a dar opiniones simples
      return ["interaccion_personal", "descripcion_narracion", "resolucion_problemas", "opinion_justificacion"];
    case "B1":
      // B1 ya compara y justifica con más detalle (sin hipótesis complejas aún)
      return ["interaccion_personal", "descripcion_narracion", "opinion_justificacion", "resolucion_problemas", "comparar_contrastar"];
    case "B2":
      // B2 ya puede especular con cierta soltura
      return ["interaccion_personal", "descripcion_narracion", "opinion_justificacion", "resolucion_problemas", "comparar_contrastar", "hipotesis_especulacion"];
    case "C1":
      // C1: todos los tipos habilitados
      return ["interaccion_personal", "descripcion_narracion", "opinion_justificacion", "resolucion_problemas", "comparar_contrastar", "hipotesis_especulacion"];
    default:
      return ["interaccion_personal", "descripcion_narracion"]; // fallback seguro
  }
}

// 🔍 Cuenta cuántas veces se ha usado cada tipo
function contarTipos(lista) {
  return lista.reduce((acc, tipo) => {
    acc[tipo] = (acc[tipo] || 0) + 1;
    return acc;
  }, {});
}

// 🧠 Función principal de selección
export function seleccionarTipoParaPrompt(P_actual, historialTurnos) {
  const historialTipos = historialTurnos.map(t => t.tipo).filter(Boolean);
  const ultimoTipo = historialTipos.at(-1);
  const nivel = obtenerNivelDominante(P_actual);
  const cobertura = COBERTURA_MINIMA[nivel] || {};
  const conteo = contarTipos(historialTipos);
  const permitidos = tiposPermitidosPorNivel(nivel);
  const candidatosPendientes = [];

  // 🧩 Prioriza tipos que aún no cumplen su cobertura mínima
  for (const tipo in cobertura) {
    if (!permitidos.includes(tipo)) continue;
    if ((conteo[tipo] || 0) < cobertura[tipo]) {
      candidatosPendientes.push(tipo);
    }
  }

  // ✅ Si ya se cumplió todo, elige cualquier tipo permitido (excepto el último usado)
  if (candidatosPendientes.length === 0) {
    const restantes = TODOS.filter(t => t !== ultimoTipo && permitidos.includes(t));
    // Si por alguna razón queda vacío (al inicio), usa cualquier permitido
    if (restantes.length > 0) candidatosPendientes.push(...restantes);
    else candidatosPendientes.push(...permitidos);
  }

  // 🎲 Devuelve un tipo aleatorio dentro de los candidatos válidos
  return candidatosPendientes[Math.floor(Math.random() * candidatosPendientes.length)];
}
