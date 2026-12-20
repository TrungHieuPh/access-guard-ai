# Chính sách cấp quyền theo vai trò (Role-Based Access Baseline)

Mã chính sách: POL-RBAC-01 · Phiên bản: 1.0 · Chủ sở hữu: IT Security

## 1. Nguyên tắc chung

- Quyền được cấp theo **phòng ban + chức danh**, không cấp theo từng cá nhân.
- Áp dụng **quyền tối thiểu (least privilege)**: chỉ cấp đúng những gì baseline của vai trò yêu cầu.
- Mọi quyền ngoài baseline phải có ticket phê duyệt riêng, thời hạn tối đa 90 ngày.
- Khi **chuyển bộ phận (Internal Transfer)**, quyền của vai trò cũ phải được thu hồi trong cùng đợt cấp quyền vai trò mới. Không được "cộng dồn" quyền.

## 2. Baseline theo vai trò

### 2.1. Engineering / Software Engineer

| Hệ thống | Quyền |
|---|---|
| Google Workspace | Tài khoản email, nhóm `eng@`, Shared Drive `Engineering` (Editor) |
| GitHub | Thành viên org, team `engineering` (Write trên repo sản phẩm) |
| Jira | Project `ENG` (Developer) |
| ERP | Không có quyền |

### 2.2. Engineering / Tech Lead

Như Software Engineer, cộng thêm:

| Hệ thống | Quyền |
|---|---|
| GitHub | Maintain trên repo sản phẩm, quyền duyệt PR nhánh `main` |
| Jira | Project `ENG` (Project Admin) |

### 2.3. Finance / Accountant

| Hệ thống | Quyền |
|---|---|
| Google Workspace | Tài khoản email, nhóm `finance@`, Shared Drive `Finance` (Editor) |
| GitHub | Không có quyền |
| Jira | Project `FIN` (User) |
| ERP | Module AP: **Tạo hóa đơn nhà cung cấp** (Create Vendor Invoice) |

### 2.4. Finance / Finance Manager

| Hệ thống | Quyền |
|---|---|
| Google Workspace | Tài khoản email, nhóm `finance@`, `managers@`, Shared Drive `Finance` (Manager) |
| Jira | Project `FIN` (Project Admin) |
| ERP | Module AP: **Duyệt thanh toán** (Approve Payment); Module GL: Xem báo cáo |

### 2.5. HR / HR Specialist

| Hệ thống | Quyền |
|---|---|
| Google Workspace | Tài khoản email, nhóm `hr@`, Shared Drive `HR-Confidential` (Editor) |
| Jira | Project `HR` (User) |
| ERP | Module HR: Hồ sơ nhân sự (Edit), Module Payroll: Xem |

### 2.6. IT / IT Administrator

| Hệ thống | Quyền |
|---|---|
| Google Workspace | Admin Console (User Management Admin) |
| GitHub | Org Owner |
| Jira | Jira Administrator |
| ERP | Quản trị người dùng (User Admin), **không** có quyền nghiệp vụ tài chính |

## 3. Quyền nhạy cảm (High-Risk Entitlements)

Các quyền sau luôn phải qua **HITL approval của IT_ADMIN**, kể cả khi nằm trong baseline:

- GitHub: Org Owner, Admin trên bất kỳ repo nào.
- Google Workspace: bất kỳ vai trò Admin Console nào; Shared Drive `HR-Confidential`.
- ERP: Approve Payment, Payroll Edit, User Admin.
- Jira: Jira Administrator.
