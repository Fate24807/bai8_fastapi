import os
os.environ["SQLALCHEMY_DISABLE_CYEXTENSION"] = "1"
import requests
from dotenv import load_dotenv
from fastapi import BackgroundTasks, Depends, FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from database import Base, SessionLocal, engine, get_db
from models import Task

# Nạp biến môi trường từ file .env
load_dotenv()

app = FastAPI(title="Bài 7: Background Tasks & UX")

# Tự động tạo bảng summary_tasks nếu chưa có
Base.metadata.create_all(bind=engine)

# Trỏ thư mục chứa giao diện HTML
templates = Jinja2Templates(directory="templates")

LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "gemini-3.5-flash-lite")
LLM_API_URL = f"https://generativelanguage.googleapis.com/v1beta/models/{LLM_MODEL}:generateContent"


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def home_page(request: Request):
    # Hiển thị trang chủ chứa form nhập liệu
    return templates.TemplateResponse(request=request, name="summarize.html")


@app.post("/", include_in_schema=False)
def create_task(
    background_tasks: BackgroundTasks,
    document_text: str = Form(...),
    db: Session = Depends(get_db),
):
    text = document_text.strip()
    if not text:
        return RedirectResponse("/", status_code=303)

    # 1. Lưu input vào DB với trạng thái đang chạy
    task = Task(input_text=text, status="running")
    db.add(task)
    db.commit()
    db.refresh(task)
    task_id = task.id

    # 2. Hàm chạy ngầm gọi Gemini và cập nhật kết quả vào DB
    def run_task():
        prompt = (
            "Hãy tóm tắt tài liệu sau theo 3 phần: ý chính, kỹ thuật quan trọng, gợi ý trình bày.\n\n"
            f"Tài liệu:\n{text}"
        )
        payload = {
            "systemInstruction": {
                "parts": [{"text": "Bạn là trợ lý học tập. Ưu tiên tiếng Việt, ngắn gọn."}]
            },
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.4, "maxOutputTokens": 2048},
        }
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": LLM_API_KEY,
        }

        try:
            res = requests.post(LLM_API_URL, headers=headers, json=payload, timeout=90)
            res.raise_for_status()
            candidates = res.json().get("candidates") or []
            parts = candidates[0].get("content", {}).get("parts", []) if candidates else []
            texts = [p.get("text") for p in parts if p.get("text")]
            result = "\n".join(texts).strip() or "Gemini không trả về nội dung."
            status = "done"
        except Exception as e:
            result, status = f"Lỗi gọi Gemini: {e}", "failed"

        # Mở kết nối DB riêng vì db của request đã đóng sau khi redirect
        with SessionLocal() as bg_db:
            t = bg_db.get(Task, task_id)
            if t:
                t.result_text = result
                t.status = status
                bg_db.commit()

    # 3. Đẩy hàm run_task chạy ngầm và chuyển ngay sang trang theo dõi
    background_tasks.add_task(run_task)
    return RedirectResponse(f"/tasks/{task_id}", status_code=303)


@app.get("/tasks/{task_id}", response_class=HTMLResponse, include_in_schema=False)
def task_status_page(task_id: int, request: Request, db: Session = Depends(get_db)):
    task = db.get(Task, task_id)
    if not task:
        return RedirectResponse("/", status_code=303)
    return templates.TemplateResponse(
        request=request,
        name="task_status.html",
        context={"task": task},
    )