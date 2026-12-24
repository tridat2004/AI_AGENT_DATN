# AI Assignment Agent (FastAPI)

Dịch vụ AI cho hệ thống quản lý dự án, gồm:

- Đề xuất thành viên phù hợp cho task bằng thuật toán chấm điểm local.
- Tóm tắt tình trạng dự án bằng Gemini.
- Phân tích rủi ro toàn dự án và từng task bằng Gemini.
- Cache kết quả AI để tránh gọi lại khi dữ liệu không đổi.

## Cài đặt

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
Copy-Item .env.example .env
```

Điền `GEMINI_API_KEY` trong `.env`, sau đó chạy:

```powershell
uvicorn app.main:app --reload --port 8001
```

Swagger UI: `http://127.0.0.1:8001/docs`

## API

- `GET /health`
- `POST /api/v1/recommend`
- `POST /api/v1/project-summary`
- `POST /api/v1/project-risk-summary`
- `POST /api/v1/task-risk`

`/recommend` chạy local và không dùng Gemini. Các chức năng tóm tắt, phân tích rủi ro, tạo bản nháp và trích xuất kỹ năng gọi Gemini khi cần.

## Cache và giới hạn token

- Cache mặc định giữ kết quả trong 300 giây.
- Tối đa 200 kết quả được giữ trong RAM.
- Payload, prompt, model hoặc response model thay đổi sẽ tạo cache key mới.
- Các request đồng thời có cùng dữ liệu dùng chung một lần gọi Gemini.
- Cache nằm trong bộ nhớ của từng process và bị xóa khi restart ứng dụng.

Có thể thay đổi các giá trị trong `.env`:

```dotenv
GEMINI_MODEL=gemini-3.1-flash-lite
GEMINI_FALLBACK_MODELS=gemini-3.5-flash-lite
GEMINI_TIMEOUT_SECONDS=30
GEMINI_SUMMARY_MAX_OUTPUT_TOKENS=700
GEMINI_PROJECT_RISK_MAX_OUTPUT_TOKENS=700
GEMINI_TASK_RISK_MAX_OUTPUT_TOKENS=400
AI_CACHE_TTL_SECONDS=300
AI_CACHE_MAX_ENTRIES=200
```

## Chạy test

Các test đều dùng mock/local, không gọi Gemini và không tốn token:

```powershell
python -m unittest discover -s tests -v
```
