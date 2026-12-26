# ITOPS-19: AI Agent Onboarding/Offboarding

## Bài toán
### Cấp và thu hồi quyền IT thủ công
- Dễ sót quyền khi nhân sự nghỉ việc (ghost account)
- Dễ dư quyền khi chuyển bộ phận (drift)
- Dễ vi phạm phân tách nhiệm vụ (SoD)
- Khó truy vết ai đã làm gì, lúc nào
### Mục tiêu
- Tự lập kế hoạch đổi quyền theo vai trò
- Xem trước tác động (dry-run) trước khi chạy
- Con người duyệt cuối (HITL)
- Hoàn tác được (rollback) và có audit log

## Actors
### HR_MANAGER
- Tạo yêu cầu
- Chạy dry-run
- Gửi duyệt
### IT_ADMIN
- Duyệt và thực thi
- Từ chối
- Rollback
### AI Risk Explainer
- Chỉ giải thích rủi ro theo policy
- Không quyết định, không gọi lệnh đổi quyền
### Rule Engine
- Code thuần, quyết định SoD, diff, blast radius

## Loại yêu cầu
### ONBOARDING
- Nhân sự mới, cấp quyền theo baseline vai trò
### INTERNAL_TRANSFER
- Chuyển vai trò, thêm quyền mới, thu quyền cũ
- Tùy chọn giữ quyền cũ 30 ngày để bàn giao
### OFFBOARDING
- Thu hồi toàn bộ quyền

## Core Flow
### DRAFT
- HR tạo yêu cầu
### DRY_RUN
- Diff trước và sau
- Cảnh báo SoD
- Blast radius
- AI giải thích rủi ro
### PENDING_HITL
- Chờ IT_ADMIN duyệt
### EXECUTED
- Kiểm tra lại SoD, chặn nếu CRITICAL
- Lưu snapshot rồi thực thi
### REJECTED
- IT_ADMIN từ chối
### ROLLED_BACK
- Khôi phục quyền từ snapshot

## Kiến trúc
### Frontend apps/web
- Next.js 16, React 19, Tailwind 4
- shadcn/ui bộ Beacon, icon lucide
- TanStack Query, TanStack Table
### Backend apps/api
- FastAPI, Pydantic v2
- ProvisioningFacade làm điểm vào nghiệp vụ
- Kho lưu trữ sau Protocol: in-memory hoặc PostgreSQL (STORAGE_BACKEND)
### Rule Engine
- sod.py, diff.py, blast_radius.py, role_baseline.py
### AI
- LlmRiskExplainer dùng gpt-4o-mini
- TemplateRiskExplainer làm bản dự phòng
- RAG bộ luật: tìm đoạn chính sách liên quan bằng pgvector, không có key thì tìm theo từ
### Hệ thống mock
- Google Workspace
- GitHub
- Jira
- ERP

## Phạm vi MVP hiện tại
### Đã chạy
- Luồng DRAFT đến ROLLED_BACK qua API thật
- 6 luật SoD, 4 hệ thống mock, dữ liệu mẫu 5 nhân sự
- Audit log chuỗi hash
- Đăng nhập demo theo vai trò
- FE nối API thật, phân trang, màn hình trống
- Agent điều phối LangGraph, bộ luật có phiên bản
- Giám sát drift và cảnh báo
- Lưu trữ PostgreSQL hoặc in-memory
- RAG bộ luật cho giải thích rủi ro và công cụ search_policy của Agent
- 294 test pytest, 14 test E2E pass
### Giới hạn
- Chế độ memory mất dữ liệu khi restart; chế độ postgres giữ lại
- Quyền trên 4 hệ thống mock vẫn in-memory ở cả hai chế độ

## Phase sau
### Cảnh báo
- DashboardAlertListener
### AI
- Langfuse trace
