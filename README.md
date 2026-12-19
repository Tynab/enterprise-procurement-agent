# Enterprise Procurement Agent

[![CI](https://github.com/Tynab/enterprise-procurement-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/Tynab/enterprise-procurement-agent/actions/workflows/ci.yml)

Ứng dụng quản lý quy trình mua sắm nội bộ: người yêu cầu tạo purchase request, đội Procurement kiểm tra policy và ngân sách, lấy báo giá và chọn nhà cung cấp, cấp phê duyệt duyệt hoặc từ chối để tạo PR. Kèm một **AI Procurement Agent** (OpenAI, tool calling) chỉ được đọc dữ liệu của đúng request đang xem, không thể tự phê duyệt hay đổi trạng thái.

| Thư mục | Nội dung |
| --- | --- |
| `enterprise-procurement-agent-be/` | API FastAPI + SQLAlchemy (SQLite hoặc PostgreSQL), agent OpenAI |
| `enterprise-procurement-agent-fe/` | Giao diện Next.js 16 + React 19 + TanStack Query + Tailwind CSS |
| `docker-compose.yml` | Chạy đủ PostgreSQL + API + giao diện trên máy |
| `.github/workflows/ci.yml` | Lint, test (SQLite và PostgreSQL), build, kiểm tra lỗ hổng, chạy thử Docker Compose |

## Quy trình

```
Requester tạo yêu cầu ─▶ policy_review ─▶ (Procurement kiểm tra policy + ngân sách)
                                           ├─▶ needs_info ─▶ Requester sửa và gửi lại ─▶ policy_review
                                           └─▶ sourcing ─▶ lấy 3 báo giá ─▶ chọn báo giá hợp lệ
                                                                             ─▶ pending_approval
                                                                                ├─▶ pr_created (Approver duyệt)
                                                                                └─▶ rejected
```

Quy tắc do backend quyết định, không phụ thuộc AI:

- **Vai trò:** chỉ Requester tạo và sửa yêu cầu của mình; chỉ Procurement kiểm tra policy, lấy báo giá và chọn nhà cung cấp; chỉ Approver duyệt hoặc từ chối. Requester chỉ thấy yêu cầu của chính mình.
- **Policy:** danh mục phải nằm trong danh sách được duyệt (laptop, monitor, software, saas, office equipment).
- **Ngân sách:** mỗi cost center có ngân sách (PRODUCT 420 triệu, ENGINEERING 650 triệu, HR 180 triệu). Phần còn lại đã trừ các yêu cầu khác đang ở sourcing, chờ duyệt hoặc đã tạo PR. Báo giá được chọn cũng phải nằm trong phần còn lại. Yêu cầu bị từ chối trả lại ngân sách.
- **Mỗi bước chỉ chạy đúng một lần:** đổi trạng thái là thao tác nguyên tử, nên hai người bấm cùng lúc thì người sau nhận lỗi 409 thay vì duyệt hai lần.
- **Audit trail:** mọi bước, kể cả mỗi lần hỏi AI Agent, đều được ghi lại.

Ngân sách, danh mục và báo giá hiện là dữ liệu mô phỏng trong `app/services.py`; bản thật sẽ đọc từ ERP.

## Chạy nhanh bằng Docker Compose

```bash
docker compose up --build
```

- Giao diện: http://localhost:3000
- API và tài liệu: http://localhost:8000/docs

Tài khoản demo (mật khẩu `demo-password`), có nút chọn nhanh ở trang đăng nhập:

| Email | Vai trò |
| --- | --- |
| `mai.nguyen@acme.local` | Requester |
| `minh.tran@acme.local` | Procurement |
| `lan.pham@acme.local` | Approver |

Muốn thử AI Agent thì chép `.env.example` thành `.env` ở thư mục gốc và điền `OPENAI_API_KEY`. Không có key thì mọi phần khác vẫn chạy, riêng Agent trả lỗi 503 kèm hướng dẫn.

## Chạy từng phần khi phát triển

Backend (Python 3.12 trở lên):

```bash
cd enterprise-procurement-agent-be
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
ENVIRONMENT=development uvicorn app.main:app --reload
```

Ở chế độ `development`, API tự tạo SQLite `procurement.db`, ba tài khoản demo và một yêu cầu mẫu.

Frontend (Node.js 22):

```bash
cd enterprise-procurement-agent-fe
cp .env.example .env.local   # đặt NEXT_PUBLIC_SHOW_DEMO_LOGIN=true nếu muốn nút demo
npm ci
npm run dev
```

Kiểm tra trước khi đẩy code:

```bash
# backend
ruff check app tests && ruff format --check app tests && pytest -q
# chạy test trên PostgreSQL
TEST_DATABASE_URL=postgresql://user:pass@localhost:5432/procurement_test pytest -q
# frontend
npm run lint && npm run typecheck && npm test && npm run build
```

## Cấu hình backend

Đầy đủ trong `enterprise-procurement-agent-be/.env.example`. Những biến quan trọng:

| Biến | Mặc định | Ghi chú |
| --- | --- | --- |
| `ENVIRONMENT` | `production` | `development` hoặc `test` để bật các mặc định tiện cho máy cá nhân. Không đặt thì coi là production. |
| `JWT_SECRET` | (bắt buộc ở production) | Ít nhất 32 ký tự ngẫu nhiên. Thiếu thì API không khởi động. |
| `DATABASE_URL` | SQLite `procurement.db` | Nhận cả `postgres://`, `postgresql://`. |
| `CORS_ORIGINS` | `http://localhost:3000,...` | Danh sách origin của giao diện, không chấp nhận `*`. |
| `SEED_DEMO_DATA` | bật ở development | Tạo tài khoản demo có mật khẩu công khai, bị chặn ở production. |
| `ALLOW_REGISTRATION` | bật ở development | Cho phép tự đăng ký tài khoản Requester. |
| `ENABLE_API_DOCS` | bật ở development | Trang `/docs` và `/openapi.json`. |
| `OPENAI_API_KEY`, `OPENAI_MODEL` | trống, `gpt-5.4-mini` | Cấu hình AI Agent. |
| `AGENT_RATE_LIMIT_PER_MINUTE` / `_PER_DAY` | 6 / 100 | Giới hạn số lần hỏi Agent của mỗi người, để chặn chi phí OpenAI. |
| `LOGIN_RATE_LIMIT_PER_MINUTE` | 10 | Số lần thử đăng nhập cho mỗi email trong một phút (mỗi địa chỉ IP được gấp 5 lần). |

Frontend có hai biến, đều được đóng vào bundle lúc build: `NEXT_PUBLIC_API_URL` và `NEXT_PUBLIC_SHOW_DEMO_LOGIN`.

## Bảo mật và giới hạn

- Mật khẩu băm PBKDF2-SHA256 với salt riêng từng người (600.000 vòng). Hash kiểu cũ vẫn đăng nhập được và tự nâng cấp ở lần đăng nhập kế tiếp.
- Token ký HMAC-SHA256, hết hạn sau 8 giờ. Giao diện lưu token trong `localStorage`; khi token hết hạn, giao diện đưa về trang đăng nhập.
- AI Agent chỉ có ba công cụ đọc dữ liệu, tối đa 4 vòng gọi, có timeout và giới hạn độ dài câu trả lời. Nội dung do người dùng nhập được đánh dấu là dữ liệu, không phải chỉ dẫn cho model.
- Bộ giới hạn tần suất nằm trong bộ nhớ của tiến trình. Chạy nhiều bản API thì nên chuyển sang Redis hoặc API gateway.
- Bảng được tạo bằng `create_all` lúc khởi động. Khi đổi schema trên dữ liệu thật, nên thêm Alembic.
