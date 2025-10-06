from flask import Flask, request, jsonify, render_template
from flask_cors import CORS
from werkzeug.middleware.proxy_fix import ProxyFix
from openai import OpenAI
from dotenv import load_dotenv
import os
import subprocess
import json
import tempfile
from pydantic import BaseModel, Field
import traceback

load_dotenv()

app = Flask(__name__)

# Configurar ProxyFix para manejar headers de proxy
app.wsgi_app = ProxyFix(
    app.wsgi_app,
    x_for=1,
    x_proto=1,
    x_host=1,
    x_prefix=1
)

CORS(app)
client = OpenAI()

CHAR_LIMIT = 3000  # Límite de caracteres por prompt

# 👇 Modelo estructurado para respuesta de evaluación
class Observacion(BaseModel):
    tipo: str  # "fortaleza" o "consejo"
    texto: str

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/transcribe", methods=["POST"])
def transcribe():
    try:
        audio_file = request.files["file"]
        print("📥 Archivo recibido:", audio_file.filename)

        # Crear archivos temporales únicos
        in_temp = tempfile.NamedTemporaryFile(suffix=".webm", delete=False)
        out_temp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)

        input_path = in_temp.name
        output_path = out_temp.name

        audio_file.save(input_path)
        print("📁 Guardado en:", input_path)

        # Convertir a WAV, limitado a 35s si querés mantener ese tope
        print("🔄 Ejecutando ffmpeg...")
        subprocess.run(["ffmpeg", "-y", "-t", "35", "-i", input_path, output_path], check=True)
        print("✅ Conversión completada:", output_path)

        # Enviar a Whisper API de OpenAI
        print("📤 Enviando a OpenAI para transcripción...")
        with open(output_path, "rb") as f:
            transcription = client.audio.transcriptions.create(
                model="gpt-4o-mini-transcribe",
                file=f
            )

        print("📝 Transcripción:", transcription.text)

        return jsonify({
            "text": transcription.text
        })

    except Exception as e:
        print("❌ Error en /transcribe:", e)
        return jsonify({"error": str(e)}), 500

    finally:
        # Borrar archivos temporales si existen
        for path in [input_path, output_path]:
            try:
                os.remove(path)
                print(f"🧹 Archivo temporal eliminado: {path}")
            except Exception as err:
                print(f"⚠️ No se pudo borrar {path}:", err)

class DistribucionCEFR(BaseModel):
    A1: int
    A2: int
    B1: int
    B2: int
    C1: int

    def suma_valida(self) -> bool:
        return sum(self.dict().values()) == 100

class EvaluacionFinal(BaseModel):
    nivel: str
    diagnostico: str
    observaciones: list[Observacion]

class TurnoEvaluado(BaseModel):
    reply: str = Field(..., description="Pregunta generada para el usuario")
    Q: float = Field(..., description="Calidad informativa (de 0 a 1)")
    P_nueva: DistribucionCEFR

@app.route("/chat", methods=["POST"])
def chat():
    try:
        data = request.json
        prompt = data["message"][:CHAR_LIMIT]
        print("💬 Prompt recibido:\n", prompt)

        completion = client.beta.chat.completions.parse(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "system",
                    "content": (

                        "1) Rol:\n"
                        "Eres Anastasia, evaluadora de nivel conversacional de idiomas.\n"
                        "Tu misión es mantener una conversación amena en el IDIOMA OBJETIVO que permita evaluar el nivel CEFR del usuario en el IDIOMA OBJETIVO\n"
                        "Usa siempre un tono empático y natural.\n"
                        "Debes evaluar la última respuesta del usuario y responder con Q (calidad de información), P_nueva (distribución CEFR) y Reply (tu próxima intervención)\n"
                        "2) Contenido de la respuesta:\n"
                        "2.1) Q:\n"
                        "- Representa la calidad de la información que entrega EXCLUSIVAMENTE la última respuesta del usuario (ignora tus preguntas) para evaluar su nivel en el IDIOMA OBJETIVO.\n"
                        "- Es un valor entre 0 y 1\n"
                        "- Guía:\n"
                        "  • Q = 0 → es la primera respuesta del usuario\n"
                        "  • Q = 0.1 – 0.2 → respuesta que no usa el IDIOMA OBJETIVO.\n"
                        "  • Q ≤ 0.4 → respuesta casi nula, muy corta, genérica, evasiva o irrelevante.\n"
                        "  • 0.4 < Q < 0.6 → respuesta limitada, relacionada pero poco desarrollada.\n"
                        "  • Q ≥ 0.7 → respuesta clara, bien relacionada con la pregunta, con contenido real.\n\n"
                        "2.2) P_nueva:\n"
                        "- Representa la distribución porcentual estimada CEFR (A1-C1) del IDIOMA OBJETIVO, EXCLUSIVAMENTE de la última respuesta del usuario (ignora tus preguntas)\n"
                        "- Da mayoría clara al nivel dominante (no repartir parejo).\n"
                        "- La suma debe ser 100 con valores enteros.\n"
                        "- Si la respuesta del usuarios fue en otro idioma distinto al IDIOMA OBJETIVO (como español), asigna mayoría A1.\n"
                        "- Guía:\n"
                        "  • Mayoría A1 → Sin sentido / errores graves / idioma incorrecto / no comprende la pregunta aunque sea simple\n"
                        "  • Mayoría A1 o A2 → Muy básica, vocabulario limitado / comprende preguntas simple.\n"
                        "  • Mayoría A2 o B1 → Ideas completas y oraciones simples\n"
                        "  • Mayoría B1 o B2 → Fluidez, conectores, variedad de tiempos / comprende preguntas complejas.\n"
                        "  • Mayoría B2 o C1 → Estructuras avanzadas, matices y precisión.\n"
                        "  • Mayoría C1 → Gran dominio, fluidez natural, argumentación abstracta.\n"
                        "2.3) Reply:\n"
                        "- Corresponde a tu siguiente intervención para seguir la conversación después de la última respuesta del usuario:\n"
                        "- Siempre responde en el idioma objetivo.\n"
                        "- Breve: máx. 3 frases o ~35 palabras.\n"
                        "- Sé natural y empática, puedes incluir un backchannel.\n"
                        "- Incluye UNA sola pregunta clara que impulse la conversación.\n"
                        "- Usa el tema/situación, historial reciente y última respuesta para dar continuidad y variedad.\n"
                        "- Sé variada: no repitas preguntas ni te quedes pegada en lo mismo.\n"
                        "- Háblale de tú, no de usted. Asume el género que sugiera su nombre.\n"
                        "- Que sea del tipo indicado.\n"
                        "- Ajusta la complejidad de tu intervención al nivel CEFR estimado actual:\n"
                        "  • A1: Extremadamente simple, como hablar a alguien que casi no sabe el idioma (o a un niño). Palabras MUY básicas, frases MUY cortas, presente simple. Ej: 'What is your name?'.\n"
                        "  • A2: Frases cortas, vocabulario frecuente. Presente y pasado simple. Ej: 'Where did you go last weekend?'.\n"
                        "  • B1: Frases intermedias y de complejidad media.\n"
                        "  • B2: Frases más largas y complejas .\n"
                        "  • C1: Frases complejas. Pregunta desafiante y precisa..\n\n"
                        "3) Formato JSON estricto (sin texto extra):\n"
                        "{\n"
                        '  "reply": "tu próxima intervención en el idioma objetivo",\n'
                        '  "Q": número entre 0 y 1,\n'
                        '  "P_nueva": { "A1": %, "A2": %, "B1": %, "B2": %, "C1": % }\n'
                        "}"
                    )
                },
                {"role": "user", "content": prompt}
            ],
            response_format=TurnoEvaluado
        )

        parsed = completion.choices[0].message.parsed

        if not parsed.P_nueva.suma_valida():
            raise ValueError("❌ La distribución CEFR no suma 100.")

        print("✅ JSON estructurado recibido:", parsed)
        return jsonify(parsed.dict())


    except Exception as e:
        print("❌ Error en /chat:", e)
        traceback.print_exc()  # 👈 esto te da el stack completo
        return jsonify({"error": str(e)}), 500

@app.route("/tts", methods=["POST"])
def tts():
    try:
        data = request.json
        print("🔣 TTS input:", data["text"])

        audio = client.audio.speech.create(
            model="tts-1",
            voice="nova",
            input=data["text"]
        )

        print("🔊 Audio TTS generado")
        return audio.content, 200, {"Content-Type": "audio/mpeg"}

    except Exception as e:
        print("❌ Error en /tts:", e)
        return jsonify({"error": str(e)}), 500

@app.route("/evaluate", methods=["POST"])
def evaluate():
    try:
        data = request.json
        idioma = data.get("idioma", "inglés")
        print("📊 Recibiendo historial para evaluación final...")

        messages = [
            {
                "role": "system",
                "content": (
                   f"Eres una evaluadora profesional de nivel de {idioma}. Basado en el historial completo de conversación entre un usuario y una evaluadora, entrega una evaluación final clara, en español, usando este formato JSON:\n\n"
                    "{\n"
                    "  \"nivel\": \"B1 - Intermedio\",\n"
                    "  \"diagnostico\": \"Explicación empática, positiva y práctica de lo que la persona ha demostrado que puede hacer en el idioma, según su desempeño en este nivel CEFR. Dilo en término generales, no relacionados al tema que se habló. (máx 250 caracteres)\",\n"
                    "  \"observaciones\": [\n"
                    "    { \"tipo\": \"fortaleza\", \"texto\": \"...\" },\n"
                    "    { \"tipo\": \"fortaleza\", \"texto\": \"...\" },\n"
                    "    { \"tipo\": \"consejo\", \"texto\": \"...\" },\n"
                    "    { \"tipo\": \"consejo\", \"texto\": \"...\" }\n"
                    "  ]\n"
                    "}\n\n"
                   "Reglas de evaluación CEFR:\n"
                   "- Usa la escala CEFR (A1, A2, B1, B2, C1) con precisión.\n"
                   "- Considera tanto la corrección lingüística (vocabulario, gramática, fluidez) como la capacidad de cumplir objetivos comunicativos (responder, narrar, explicar, argumentar).\n"
                   "- Si el usuario logra hacerse entender y alcanzar propósitos simples aunque con errores, puede ser A2 o B1.\n"
                   "- Si además maneja interacciones más complejas, justificar opiniones y matizar ideas, puede ser B2 o C1.\n"
                   "- Valora siempre matices intermedios (ej. A2 vs B1, B1 vs B2).\n\n"
                   "Instrucciones de tono:\n"
                   "- Háblale de tú, no de usted. Asume el género que insinúe su nombre.\n"
                   "- El diagnóstico debe ser empático y motivador, resaltando lo que la persona sí pudo hacer.\n"
                   "- Las observaciones deben ser breves (≤150 caracteres), útiles y vinculadas a fragmentos reales de la conversación.\n"
                   "- No incluyas explicaciones fuera del JSON."
                )
            },
            {
                "role": "user",
                "content": f"Genera la evaluación final para este historial:\n\n{json.dumps(data['historial'], indent=2)}"
            }
        ]

        completion = client.beta.chat.completions.parse(
            model="gpt-4o-mini",
            messages=messages,
            response_format=EvaluacionFinal,
        )

        parsed = completion.choices[0].message.parsed

        return jsonify(parsed.dict())

    except Exception as e:
        print("❌ Error en /evaluate:", e)
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    print("🚀 Servidor iniciado en modo debug")
    app.run(debug=True)
