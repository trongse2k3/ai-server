# Hướng dẫn chạy AI-Server trên Modal.com

## 1. Tạo tài khoản Modal.com

- Truy cập https://modal.com
- Đăng ký tài khoản (có thể dùng GitHub/Google)
- Xác thực email

## 2. Cài đặt Modal CLI và dependencies

```bash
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
GOOGLE_DRIVE_FILE_ID=your_google_drive_file_id (Link mô hình nếu thay đổi thì chạy lại lệnh deploy để nó update)
(Phần này thuộc về tk của RAIWLAY)
RAILWAY_STORAGE_ACCESS_KEY=your_access_key
RAILWAY_STORAGE_SECRET_KEY=your_secret_key
RAILWAY_STORAGE_BUCKET=your_bucket_name
RAILWAY_STORAGE_ENDPOINT=https://storage.railway.app
MODAL_APP_NAME=ai-server
```

**Lưu ý:**
- `GOOGLE_DRIVE_FILE_ID`: ID file model trên Google Drive (bắt buộc)

## 5. Deploy lên Modal

```bash
cd ai-server
modal deploy deploy.py
```

## 6. Stop và Tạo lại App

### Stop app hiện tại (nếu cần):
```bash
modal app stop ai-server
```

### Tạo app mới hoặc deploy lại:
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


