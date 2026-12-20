"""Hugging Face Space 진입점 (Gradio SDK).

본체는 FastAPI(app.main)다. Gradio는 Space에서 돌리기 위한 래퍼로, /gradio에 안내만 둔다.
데모는 LLM을 호출하지 않으므로 API 키가 필요 없다.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gradio as gr
import uvicorn
from web.main import app as api

with gr.Blocks(title="quest-lab") as notice:
    gr.Markdown("# quest-lab\n데모 화면은 [루트 페이지](/)에 있습니다.")

app = gr.mount_gradio_app(api, notice, path="/gradio")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", 7860)))
