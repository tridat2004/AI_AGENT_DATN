# AI Assignment Agent (FastAPI)

Dịch vụ AI cho hệ thống quản lý dự án, gồm:

- Đề xuất thành viên phù hợp cho task bằng thuật toán chấm điểm local.
- Tóm tắt tình trạng dự án bằng OpenAI.
- Phân tích rủi ro toàn dự án và từng task bằng OpenAI.
- Cache kết quả AI để tránh gọi lại khi dữ liệu không đổi.

## Cài đặt

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
Copy-Item .env.example .env
```

Điền `OPENAI_API_KEY` trong `.env`, sau đó chạy:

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

`/recommend` chạy local và không dùng token OpenAI. Ba endpoint còn lại gọi OpenAI khi cache miss.

## Cache và giới hạn token

- Cache mặc định giữ kết quả trong 300 giây.
- Tối đa 200 kết quả được giữ trong RAM.
- Payload, prompt, model hoặc response model thay đổi sẽ tạo cache key mới.
- Các request đồng thời có cùng dữ liệu dùng chung một lần gọi OpenAI.
- Cache nằm trong bộ nhớ của từng process và bị xóa khi restart ứng dụng.

Có thể thay đổi các giá trị trong `.env`:

```dotenv
OPENAI_SUMMARY_MAX_OUTPUT_TOKENS=700
OPENAI_PROJECT_RISK_MAX_OUTPUT_TOKENS=700
OPENAI_TASK_RISK_MAX_OUTPUT_TOKENS=400
OPENAI_CACHE_TTL_SECONDS=300
OPENAI_CACHE_MAX_ENTRIES=200
```

## Chạy test

Các test đều dùng mock/local, không gọi OpenAI và không tốn token:

```powershell
python -m unittest discover -s tests -v
```
