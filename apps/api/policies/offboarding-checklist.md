# Checklist Offboarding (Thu hồi quyền khi nghỉ việc)

Mã chính sách: POL-OFF-01 · Phiên bản: 1.0 · Chủ sở hữu: IT Operations

## 1. Thời hạn

- Nghỉ việc thông thường: thu hồi toàn bộ quyền **trước 18:00 ngày làm việc cuối cùng**.
- Chấm dứt hợp đồng ngay lập tức (termination for cause): thu hồi **trong vòng 1 giờ** kể từ khi HR tạo yêu cầu.
- Tài khoản vẫn còn hoạt động sau thời hạn trên được coi là **Ghost Account** và tự động hiển thị trên dashboard cảnh báo.

## 2. Trước khi thu hồi: đánh giá Blast Radius

Dry-run phải liệt kê các tài nguyên sẽ bị ảnh hưởng để chuyển giao trước khi khóa tài khoản:

- **GitHub:** repo mà nhân sự là owner/admin duy nhất; Pull Request đang mở; deploy key / personal access token do nhân sự tạo.
- **Jira:** ticket đang được assign (chưa Done); project mà nhân sự là Project Lead.
- **Google Workspace:** file/folder do nhân sự sở hữu trên Shared Drive hoặc My Drive được chia sẻ; lịch họp định kỳ do nhân sự tổ chức; nhóm email mà nhân sự là owner duy nhất.
- **ERP:** chứng từ đang chờ nhân sự phê duyệt; quy trình (workflow) chỉ định nhân sự làm người duyệt.

## 3. Các bước thực hiện

### 3.1. Google Workspace
1. Reset mật khẩu, thu hồi phiên đăng nhập và token OAuth.
2. Chuyển quyền sở hữu Drive cho quản lý trực tiếp.
3. Thiết lập auto-reply và chuyển tiếp email cho quản lý trong 30 ngày.
4. Suspend tài khoản (không xóa ngay; xóa sau 30 ngày).

### 3.2. GitHub
1. Chuyển ownership repo, đóng hoặc gán lại PR đang mở.
2. Thu hồi personal access token, SSH key, deploy key.
3. Gỡ khỏi organization.

### 3.3. Jira
1. Gán lại ticket đang mở cho quản lý trực tiếp hoặc người được chỉ định.
2. Chuyển Project Lead nếu có.
3. Deactivate user.

### 3.4. ERP
1. Chuyển chứng từ đang chờ duyệt sang người duyệt thay thế.
2. Gỡ nhân sự khỏi mọi workflow phê duyệt.
3. Khóa tài khoản.

## 4. Kiểm tra sau thực thi

- Chạy Drift Detection: tài khoản không được còn trạng thái active ở bất kỳ hệ thống nào.
- Mọi bước phải có bản ghi trong Audit Log (ai thực hiện, khi nào, trước/sau).
- Rollback chỉ được phép trong **7 ngày** và chỉ khi HR xác nhận việc nghỉ việc bị hủy.
