# Chính sách cấp quyền theo vai trò (Role-Based Access Baseline)

Mã chính sách: POL-RBAC-01 · Phiên bản: 1.0 · Chủ sở hữu: IT Security

> File này mô tả bộ luật gốc (`access-rules.yaml`); sửa bộ luật gốc thì sửa cả hai. Luật đang hiệu lực xem và sửa ở màn hình Bộ luật.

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

### 2.7. Engineering / QA Engineer

| Hệ thống | Quyền |
|---|---|
| Google Workspace | `Account` (User); `Group eng@` (Member); `Shared Drive Engineering` (Editor) |
| GitHub | `Org acme` (Member); `Team engineering` (Triage) |
| Jira | `Project ENG` (Developer) |
| ERP | Không có quyền |

### 2.8. Engineering / DevOps Engineer

| Hệ thống | Quyền |
|---|---|
| Google Workspace | `Account` (User); `Group eng@` (Member); `Shared Drive Engineering` (Editor) |
| GitHub | `Org acme` (Member); `Team platform` (Write); `Production environment` (Deploy) |
| Jira | `Project OPS` (Project Admin) |
| ERP | Không có quyền |

### 2.9. Finance / General Ledger Specialist

| Hệ thống | Quyền |
|---|---|
| Google Workspace | `Account` (User); `Group finance@` (Member); `Shared Drive Finance` (Editor) |
| GitHub | Không có quyền |
| Jira | `Project FIN` (User) |
| ERP | `GL` (Post Journal); `GL` (View Reports) |

### 2.10. Finance / Financial Controller

| Hệ thống | Quyền |
|---|---|
| Google Workspace | `Account` (User); `Group finance@` (Member); `Shared Drive Finance` (Editor); `Group managers@` (Member) |
| GitHub | Không có quyền |
| Jira | `Project FIN` (Project Admin) |
| ERP | `GL` (Approve Journal); `GL` (View Reports); `Payroll` (Approve Payroll) |

### 2.11. Finance / Payroll Specialist

| Hệ thống | Quyền |
|---|---|
| Google Workspace | `Account` (User); `Group finance@` (Member); `Shared Drive Finance` (Editor) |
| GitHub | Không có quyền |
| Jira | `Project FIN` (User) |
| ERP | `HR` (Employee Record View); `Payroll` (Run/Edit) |

### 2.12. HR / Recruiter

| Hệ thống | Quyền |
|---|---|
| Google Workspace | `Account` (User); `Group hr@` (Member); `Shared Drive Recruitment` (Editor) |
| GitHub | Không có quyền |
| Jira | `Project HR` (User) |
| ERP | `HR` (Candidate Record Edit) |

### 2.13. IT / IT Helpdesk

| Hệ thống | Quyền |
|---|---|
| Google Workspace | `Account` (User); `Group it@` (Member); `Admin Console` (Help Desk Admin) |
| GitHub | Không có quyền |
| Jira | `Project IT` (Agent) |
| ERP | Không có quyền |

### 2.14. Procurement / Procurement Officer

| Hệ thống | Quyền |
|---|---|
| Google Workspace | `Account` (User); `Group procurement@` (Member); `Shared Drive Procurement` (Editor) |
| GitHub | Không có quyền |
| Jira | `Project PRO` (User) |
| ERP | `Vendor` (Vendor Master Edit); `PO` (Create Purchase Order) |

### 2.15. Procurement / Procurement Manager

| Hệ thống | Quyền |
|---|---|
| Google Workspace | `Account` (User); `Group procurement@` (Member); `Shared Drive Procurement` (Editor); `Group managers@` (Member) |
| GitHub | Không có quyền |
| Jira | `Project PRO` (Project Admin) |
| ERP | `PO` (Approve Purchase Order) |

### 2.16. Sales / Sales Executive

| Hệ thống | Quyền |
|---|---|
| Google Workspace | `Account` (User); `Group sales@` (Member); `Shared Drive Sales` (Editor) |
| GitHub | Không có quyền |
| Jira | `Project SAL` (User) |
| ERP | `SO` (Create Sales Order) |

### 2.17. Marketing / Marketing Specialist

| Hệ thống | Quyền |
|---|---|
| Google Workspace | `Account` (User); `Group marketing@` (Member); `Shared Drive Marketing` (Editor) |
| GitHub | Không có quyền |
| Jira | `Project MKT` (User) |
| ERP | Không có quyền |

### 2.18. Audit / Internal Auditor

| Hệ thống | Quyền |
|---|---|
| Google Workspace | `Account` (User); `Group audit@` (Member); `Shared Drive Audit` (Editor) |
| GitHub | Không có quyền |
| Jira | `Project AUD` (User) |
| ERP | `Audit Trail` (View); `AP` (View Reports); `GL` (View Reports) |

## 3. Quyền nhạy cảm (High-Risk Entitlements)

Các quyền sau luôn phải qua **HITL approval của IT_ADMIN**, kể cả khi nằm trong baseline:

- GitHub: Org Owner, Admin trên bất kỳ repo nào; Branch protection; Production environment.
- Google Workspace: bất kỳ vai trò Admin Console nào; Shared Drive `HR-Confidential` và `Audit`.
- ERP: Approve Payment, Payroll Edit, User Admin, Vendor Master Edit, Approve Purchase Order, Approve Journal, Approve Payroll.
- Jira: Jira Administrator.
