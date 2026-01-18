# Hướng dẫn chạy AI-Server trên Modal.com

## 1. Tạo tài khoản Modal.com

- Truy cập https://modal.com
- Đăng ký tài khoản (có thể dùng GitHub/Google)
- Xác thực email

## 2. Cài đặt Modal CLI và dependencies

```bash
cd ai-server
pip install -r requirements.txt
```

**Lưu ý:** Nếu gặp warning về `python-dotenv`, chạy:
```bash
pip install python-dotenv
```

## 3. Đăng nhập Modal

```bash
modal token new
```

Làm theo hướng dẫn trên web để lấy token và đăng nhập.

## 4. Cấu hình Environment Variables

Tạo file `.env` trong thư mục `ai-server` với các biến sau:

```env
# Model Configuration
GOOGLE_DRIVE_FILE_ID=your_google_drive_file_id
# (Lưu ý: Nếu thay đổi model, cần chạy lại lệnh deploy để update)

# App Configuration
MODAL_APP_NAME=ai-server

# Storage Configuration (Supabase S3)
S3_STORAGE_ACCESS_KEY=your_access_key
S3_STORAGE_SECRET_KEY=your_secret_key
S3_STORAGE_BUCKET=your_bucket_name
S3_STORAGE_ENDPOINT=https://pbmuphmqlhdnrrnzupvv.storage.supabase.co/storage/v1/s3
S3_STORAGE_REGION=ap-northeast-1
S3_STORAGE_PUBLIC_URL=https://pbmuphmqlhdnrrnzupvv.supabase.co/storage/v1/object/public
```
**Lưu ý:**
- `GOOGLE_DRIVE_FILE_ID`: ID file model trên Google Drive (bắt buộc)
- Storage hiện tại dùng Supabase S3
- Ưu tiên dùng `S3_STORAGE_*`
## 5. Deploy lên Modal

```bash
modal deploy deploy.py
```

**Quá trình build:**
- Build image sẽ tự động tải và cache ResNet18 model
- Model được load trên CPU trong quá trình build (không có GPU)
- Model sẽ tự động sử dụng GPU T4 khi function chạy (runtime)

**Lưu ý về GPU:**
- **Build time**: Không có GPU (chỉ để tải dependencies và cache models)
- **Runtime**: Tự động sử dụng GPU T4 (đã config trong `deploy.py`)
- Code đã được sửa để tự động detect GPU availability

## 6. Kiểm tra Deployment

### Xem logs:
```bash
modal app logs ai-server
```

### Kiểm tra health endpoint:
Sau khi deploy, kiểm tra health endpoint:
```bash
curl https://<workspace>--ai-server-health.modal.run
```

## 7. Stop và Tạo lại App

### Stop app hiện tại (nếu cần):
```bash
modal app stop ai-server
```

### Deploy lại:
```bash
modal deploy deploy.py
```

### Hoặc stop và deploy lại trong một lệnh (PowerShell):
```powershell
modal app stop ai-server; modal deploy deploy.py
```

**Lưu ý:** 
- Modal CLI không có lệnh `delete`, chỉ có `stop` để dừng app
- Để xóa hoàn toàn app phải dùng Web UI: https://modal.com/apps
- Deploy lại sẽ tự động update app nếu app đã tồn tại
- Không cần stop app trước khi deploy lại, Modal sẽ tự động update

## 8. API Endpoints

Sau khi deploy thành công, các endpoint sẽ có dạng:
- Health: `https://<workspace>--ai-server-health.modal.run`
- Weapon Detection: `https://<workspace>--ai-server-fastapi-app.modal.run/weapon/detect`
- Pose Extract Template: `https://<workspace>--ai-server-fastapi-app.modal.run/pose/extract-template`
- Pose Score: `https://<workspace>--ai-server-fastapi-app.modal.run/pose/score`

## 9. Troubleshooting

### Lỗi "Found no NVIDIA driver" khi build:
- **Đây là bình thường!** Build process không có GPU
- Code đã được sửa để tự động dùng CPU khi build, GPU khi runtime
- Nếu vẫn gặp lỗi, kiểm tra lại code đã check `torch.cuda.is_available()`

### Model không load được:
- Kiểm tra `GOOGLE_DRIVE_FILE_ID` trong `.env`
- Đảm bảo file trên Google Drive có quyền public hoặc share link
- Chạy lại `modal deploy deploy.py` để rebuild image

### Storage upload lỗi:
- Kiểm tra các biến `S3_STORAGE_*` trong `.env`
- Đảm bảo credentials đúng và có quyền write vào bucket


