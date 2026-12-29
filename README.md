# AI Assignment Agent (FastAPI)

Dịch vụ AI cho hệ thống quản lý dự án, gồm:

- Chọn và xếp hạng người làm cho một task bằng Gemini.
- Tóm tắt tình trạng dự án bằng Gemini.
- Phân tích rủi ro toàn dự án và từng task bằng Gemini.
- Cache kết quả AI để tránh gọi lại khi dữ liệu không đổi.

**Dùng thử:** https://app.nguyentridat.id.vn. Tài khoản và các bước nằm trong [README của backend](https://github.com/tridat2004/DoAnOutEPU_BE#dùng-thử-trên-web).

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
- `POST /api/v1/recommend-assignee`
- `POST /api/v1/recommend`
- `POST /api/v1/project-summary`
- `POST /api/v1/project-risk-summary`
- `POST /api/v1/task-risk`

`/recommend-assignee` dùng Gemini để xếp hạng ứng viên. `/recommend` là bản chấm điểm bằng công thức, chạy local và không dùng Gemini. Các chức năng tóm tắt, phân tích rủi ro, tạo bản nháp và trích xuất kỹ năng gọi Gemini khi cần.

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

## Đánh giá các cách phân công

So sánh agent, thuật toán và phân công thủ công trên 12 kịch bản giả lập cố định:

```powershell
python -m evaluation.run agent    # gọi mô hình thật, khoảng 20 phút với gói Gemini miễn phí; chạy lại sẽ làm tiếp phần còn thiếu
python -m evaluation.run manual   # tạo phiếu trong evaluation/manual/ để người thật điền
python -m evaluation.run report   # chấm điểm, ghi evaluation/results/report.md, không gọi mô hình
```

Muốn đo lại từ đầu thì xoá `evaluation/results/agent-runs.jsonl`.

Đo riêng gợi ý người làm cho một task (AI so với công thức, 24 task):

```powershell
python -m evaluation.single run      # gọi mô hình thật, khoảng 6 phút với gói Gemini miễn phí; chạy lại sẽ làm tiếp phần còn thiếu
python -m evaluation.single report   # ghi evaluation/results/single-report.md, không gọi mô hình
```

Muốn đo lại từ đầu thì xoá `evaluation/results/single-runs.jsonl`.
