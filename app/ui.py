from collections.abc import Callable
from pathlib import Path

import gradio as gr

from app import voice
from app.rag import Answer

STATUS = {"added": "feldolgozva", "duplicate": "már fel volt töltve"}


def format_documents(docs: list[dict]) -> str:
    if not docs:
        return "Még nincs feltöltött dokumentum."
    lines = [f"- {d['document']} ({d['pages']} oldal, {d['chunks']} részlet)" for d in docs]
    return "**Feldolgozott dokumentumok**\n\n" + "\n".join(lines)


def format_answer(a: Answer) -> str:
    parts = [a.answer]
    if a.sources:
        parts.append("**Források**")
        for s in a.sources:
            parts.append(f"*{s.document}, {s.page}. oldal*\n\n> {s.text}")
    return "\n\n".join(parts)


def build_ui(
    ingest: Callable[[list[tuple[str, bytes]]], list[dict]],
    answer: Callable[[str], Answer],
    documents: Callable[[], list[dict]],
    texts: Callable[[], list[str]],
) -> gr.Blocks:
    def on_upload(paths: list[str] | None):
        if not paths:
            raise gr.Error("Válassz ki legalább egy PDF-et.")
        try:
            results = ingest([(Path(p).name, Path(p).read_bytes()) for p in paths])
        except Exception as e:
            raise gr.Error(f"A feldolgozás nem sikerült: {e}") from e
        lines = [f"- {r['document']}: {STATUS.get(r['status']) or 'hiba, ' + r['error']}" for r in results]
        return "\n".join(lines) + "\n\n" + format_documents(documents()), None

    def exchange(question: str, history: list) -> tuple[list, Answer]:
        try:
            a = answer(question)
        except Exception as e:
            raise gr.Error(f"Nem sikerült választ adni: {e}") from e
        history = history + [
            {"role": "user", "content": question},
            {"role": "assistant", "content": format_answer(a)},
        ]
        return history, a

    def on_ask(question: str, history: list):
        question = question.strip()
        if not question:
            return "", history
        return "", exchange(question, history)[0]

    def on_voice(audio_path: str | None, history: list):
        if not audio_path:
            return history, None, None
        try:
            text, language = voice.transcribe(audio_path, hotwords=voice.find_names(texts()))
        except Exception as e:
            raise gr.Error(f"A hangfelismerés nem sikerült: {e}") from e
        if not text:
            raise gr.Error("Nem sikerült érthető kérdést kivenni a felvételből.")
        history, a = exchange(text, history)
        try:
            # The answer text is read out without the sources; they stay visible in the chat.
            audio = voice.speak(a.answer, language)
        except Exception as e:  # noqa: BLE001  the text answer is already there, so audio may fail softly
            gr.Warning(f"A válasz felolvasása nem sikerült: {e}")
            audio = None
        return history, audio, None

    # No usage analytics to Gradio's servers: the app should only talk to Ollama and the Claude API.
    with gr.Blocks(title="PDF tudásbázis", analytics_enabled=False) as ui:
        gr.Markdown("# PDF tudásbázis\nTölts fel PDF-eket, aztán kérdezz a tartalmukról.")
        with gr.Row():
            with gr.Column(scale=1):
                files = gr.File(label="PDF-ek", file_count="multiple", file_types=[".pdf"])
                upload_btn = gr.Button("Feldolgozás", variant="primary")
                status = gr.Markdown()
            with gr.Column(scale=2):
                chatbot = gr.Chatbot(label="Chat", height=560, feedback_options=None)
                question = gr.Textbox(placeholder="Kérdezz a dokumentumokról...", show_label=False)
                with gr.Row():
                    mic = gr.Audio(sources=["microphone"], type="filepath", label="Kérdés hangban")
                    spoken = gr.Audio(label="Válasz hangban", autoplay=True, interactive=False)

        upload_btn.click(on_upload, files, [status, files])
        question.submit(on_ask, [question, chatbot], [question, chatbot])
        mic.stop_recording(on_voice, [mic, chatbot], [chatbot, spoken, mic])
        ui.load(lambda: format_documents(documents()), None, status)
    return ui
