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
- **Ngân sách:** mỗi cost center có ngân sách năm, lưu trong bảng `cost_centers` (dữ liệu demo: PRODUCT 420 triệu, ENGINEERING 650 triệu, HR 180 triệu). Phần còn lại đã trừ các yêu cầu khác đang ở sourcing, chờ duyệt hoặc đã tạo PR. Báo giá được chọn cũng phải nằm trong phần còn lại. Yêu cầu bị từ chối trả lại ngân sách. Cost center không có trong bảng thì ngân sách bằng 0.
- **Mỗi bước chỉ chạy đúng một lần:** đổi trạng thái là thao tác nguyên tử, nên hai người bấm cùng lúc thì người sau nhận lỗi 409 thay vì duyệt hai lần. Các quyết định về ngân sách của cùng một cost center chạy lần lượt, nên hai yêu cầu kiểm tra cùng lúc không thể cùng tiêu một khoản tiền.
- **Audit trail:** mọi bước, kể cả mỗi lần hỏi AI Agent, đều được ghi lại.

Danh mục và báo giá hiện là dữ liệu mô phỏng trong `app/services.py`; bản thật sẽ đọc từ ERP.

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

## Triển khai production lần đầu

Production không có tài khoản demo và mặc định tắt tự đăng ký. Sau khi API chạy (migration tự chạy lúc khởi động), tạo tài khoản và ngân sách bằng lệnh quản trị trong container backend:

```bash
python -m app.manage create-user --email lan@congty.vn --name "Lan Pham" --role approver --department Finance
python -m app.manage create-user --email minh@congty.vn --name "Minh Tran" --role procurement --department Procurement
python -m app.manage set-budget --code PRODUCT --budget 420000000 --name "Product"
python -m app.manage list-users
```

Mật khẩu được hỏi khi chạy lệnh (hoặc đọc từ stdin với `--password-stdin`), không bao giờ nằm trên dòng lệnh. Các lệnh khác: `set-role`, `disable-user`, `enable-user`, `reset-password`, `list-budgets`, `migrate`. Đổi vai trò, khoá tài khoản hay đặt lại mật khẩu đều đăng xuất mọi phiên cũ của người đó. Người dùng tự đổi mật khẩu ở trang Tài khoản.

Schema được quản lý bằng Alembic (`migrations/`). Chạy nhiều bản API cùng lúc thì đặt `AUTO_MIGRATE=false` và chạy `python -m app.manage migrate` một lần cho mỗi lần phát hành (trên PostgreSQL, các lần chạy đồng thời cũng tự xếp hàng). Cơ sở dữ liệu tạo từ phiên bản trước (chưa có migration) được nhận diện và nâng cấp tự động, giữ nguyên dữ liệu.

Khi API đứng sau reverse proxy, đặt `FORWARDED_ALLOW_IPS` bằng địa chỉ của proxy để API thấy IP thật của người dùng. Nếu không, mọi người dùng chung IP của proxy và chung một giới hạn đăng nhập.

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
| `REGISTRATION_EMAIL_DOMAINS` | trống | Chỉ cho đăng ký với các domain này, ví dụ `congty.vn`. Trống là mọi email. |
| `AUTO_MIGRATE` | `true` | Chạy migration khi API khởi động. |
| `APP_TIMEZONE` | `Asia/Ho_Chi_Minh` | Múi giờ để tính "tháng này" trên dashboard. |
| `FORWARDED_ALLOW_IPS` | `127.0.0.1` | Địa chỉ reverse proxy được tin cậy (uvicorn tự đọc). |
| `ENABLE_API_DOCS` | bật ở development | Trang `/docs` và `/openapi.json`. |
| `OPENAI_API_KEY`, `OPENAI_MODEL` | trống, `gpt-5.4-mini` | Cấu hình AI Agent. |
| `AGENT_RATE_LIMIT_PER_MINUTE` / `_PER_DAY` | 6 / 100 | Giới hạn số lần hỏi Agent của mỗi người. |
| `AGENT_GLOBAL_DAILY_LIMIT` | 1000 | Trần số lần hỏi Agent mỗi ngày của cả tổ chức, để chặn chi phí OpenAI. |
| `AGENT_MAX_CONCURRENCY` / `AGENT_TOTAL_TIMEOUT_SECONDS` | 4 / 90 | Số câu hỏi được chờ OpenAI cùng lúc, và thời gian tối đa cho một câu hỏi. |
| `LOGIN_RATE_LIMIT_PER_MINUTE` | 10 | Số lần thử đăng nhập cho mỗi cặp email và IP trong một phút (mỗi IP được gấp 5 lần). |

Frontend có hai biến, đều được đóng vào bundle lúc build: `NEXT_PUBLIC_API_URL` (có thể là đường dẫn tương đối như `/api` khi giao diện và API chung reverse proxy) và `NEXT_PUBLIC_SHOW_DEMO_LOGIN`.

## Bảo mật và giới hạn

- Mật khẩu băm PBKDF2-SHA256 với salt riêng từng người (600.000 vòng). Hash kiểu cũ vẫn đăng nhập được và tự nâng cấp ở lần đăng nhập kế tiếp.
- Token ký HMAC-SHA256, hết hạn sau 8 giờ, và mất hiệu lực ngay khi đổi mật khẩu, đổi vai trò hoặc khoá tài khoản. Giao diện lưu token trong `localStorage` và xoá dữ liệu đã tải khi đăng xuất; khi token hết hạn, giao diện đưa về trang đăng nhập.
- AI Agent chỉ có ba công cụ đọc dữ liệu, tối đa 4 vòng gọi, có hạn tổng thời gian, giới hạn độ dài câu trả lời, giới hạn theo người và theo cả tổ chức. Nội dung do người dùng nhập được đánh dấu là dữ liệu, không phải chỉ dẫn cho model.
- Tiền lưu kiểu `Numeric(18, 2)`; số PR và mã yêu cầu là duy nhất.
- Bộ giới hạn tần suất nằm trong bộ nhớ của tiến trình. Chạy nhiều bản API thì nên chuyển sang Redis hoặc API gateway.
- Tự đăng ký chưa có bước xác minh email; nên bật kèm `REGISTRATION_EMAIL_DOMAINS`.
