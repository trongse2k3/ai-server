import os
import random
import time
import boto3
import requests
from botocore.exceptions import ClientError
from botocore.config import Config
from boto3.s3.transfer import TransferConfig
from dotenv import load_dotenv
from pathlib import Path
import sys

load_dotenv()

def get_video_files(directory):
    video_extensions = {'.mp4', '.avi', '.mov', '.mkv'}
    video_files = []
    
    for file_path in Path(directory).iterdir():
        if file_path.is_file() and file_path.suffix.lower() in video_extensions:
            video_files.append(file_path)
    
    return video_files

def get_file_size_mb(file_path):
    size_bytes = os.path.getsize(file_path)
    size_mb = size_bytes / (1024 * 1024)
    return size_mb

class ProgressPercentage:
    def __init__(self, filename, file_size):
        self._filename = filename
        self._size = file_size
        self._seen_so_far = 0
        self._last_update = time.time()
    
    def __call__(self, bytes_amount):
        self._seen_so_far += bytes_amount
        elapsed = time.time() - self._last_update
        
        if elapsed >= 0.5 or self._seen_so_far == self._size:
            percentage = (self._seen_so_far / self._size) * 100
            uploaded_mb = self._seen_so_far / (1024 * 1024)
            total_mb = self._size / (1024 * 1024)
            speed_mbps = uploaded_mb / elapsed if elapsed > 0 else 0
            
            bar_length = 40
            filled = int(bar_length * self._seen_so_far / self._size)
            bar = '█' * filled + '░' * (bar_length - filled)
            
            sys.stdout.write(f'\r   [{bar}] {percentage:.1f}% ({uploaded_mb:.2f}/{total_mb:.2f} MB) - {speed_mbps:.2f} MB/s')
            sys.stdout.flush()
            
            if self._seen_so_far == self._size:
                print()
            
            self._last_update = time.time()

def upload_video_to_storage(video_path):
    endpoint_url = os.getenv('RAILWAY_STORAGE_ENDPOINT', 'https://storage.railway.app')
    access_key = os.getenv('RAILWAY_STORAGE_ACCESS_KEY')
    secret_key = os.getenv('RAILWAY_STORAGE_SECRET_KEY')
    bucket_name = os.getenv('RAILWAY_STORAGE_BUCKET', 'stackable-suitcase-pwzsz3')
    
    if not all([access_key, secret_key, bucket_name]):
        raise ValueError("Railway storage credentials not configured. Please check your .env file.")
    
    boto_config = Config(
        max_pool_connections=50,
        retries={'max_attempts': 3},
        connect_timeout=60,
        read_timeout=300
    )
    
    transfer_config = TransferConfig(
        multipart_threshold=1024 * 1024 * 25,
        multipart_chunksize=1024 * 1024 * 10,
        max_concurrency=10,
        use_threads=True
    )
    
    s3_client = boto3.client(
        's3',
        endpoint_url=endpoint_url,
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        region_name='auto',
        config=boto_config
    )
    
    filename = os.path.basename(video_path)
    ext = os.path.splitext(filename)[1].lower()
    import uuid
    unique_filename = f"{uuid.uuid4().hex}{ext}"
    s3_key = f"uploads/{unique_filename}"
    
    content_type = 'video/mp4'
    if ext == '.avi':
        content_type = 'video/x-msvideo'
    elif ext == '.mov':
        content_type = 'video/quicktime'
    elif ext == '.mkv':
        content_type = 'video/x-matroska'
    
    file_size = os.path.getsize(video_path)
    progress = ProgressPercentage(filename, file_size)
    
    start_time = time.time()
    
    try:
        print("   Đang upload...")
        s3_client.upload_file(
            str(video_path),
            bucket_name,
            s3_key,
            ExtraArgs={
                'ContentType': content_type,
                'ACL': 'public-read'
            },
            Config=transfer_config,
            Callback=progress
        )
        
        upload_time = time.time() - start_time
        
        public_url = f"{endpoint_url.rstrip('/')}/{bucket_name}/{s3_key}"
        
        return {
            'success': True,
            'upload_time': upload_time,
            'public_url': public_url,
            'filename': filename,
            's3_key': s3_key,
            'bucket_name': bucket_name
        }
    except ClientError as e:
        upload_time = time.time() - start_time
        return {
            'success': False,
            'upload_time': upload_time,
            'error': str(e),
            'filename': filename
        }
    except Exception as e:
        upload_time = time.time() - start_time
        return {
            'success': False,
            'upload_time': upload_time,
            'error': str(e),
            'filename': filename
        }

def test_url(url, timeout=10):
    try:
        response = requests.head(url, timeout=timeout, allow_redirects=True)
        if response.status_code == 200:
            content_length = response.headers.get('Content-Length', 'Unknown')
            content_type = response.headers.get('Content-Type', 'Unknown')
            return {
                'accessible': True,
                'status_code': response.status_code,
                'content_length': content_length,
                'content_type': content_type
            }
        else:
            return {
                'accessible': False,
                'status_code': response.status_code,
                'error': f'HTTP {response.status_code}'
            }
    except requests.exceptions.Timeout:
        return {
            'accessible': False,
            'error': 'Timeout - URL không phản hồi'
        }
    except requests.exceptions.RequestException as e:
        return {
            'accessible': False,
            'error': str(e)
        }

def main():
    video_directory = r"D:\KAKAKA\ĐATN_H.anh_Final_9_1\Score_Compare"
    
    print("=" * 60)
    print("VIDEO UPLOAD TIME MEASUREMENT")
    print("=" * 60)
    print(f"\nDirectory: {video_directory}")
    
    video_files = get_video_files(video_directory)
    
    if not video_files:
        print(f"\n❌ Không tìm thấy video nào trong thư mục!")
        return
    
    print(f"✅ Tìm thấy {len(video_files)} video(s)")
    
    selected_video = random.choice(video_files)
    file_size_mb = get_file_size_mb(selected_video)
    
    print(f"\n📹 Video được chọn: {selected_video.name}")
    print(f"📦 Kích thước: {file_size_mb:.2f} MB ({file_size_mb * 1024:.2f} KB)")
    print(f"📂 Đường dẫn đầy đủ: {selected_video}")
    
    print("\n⏳ Đang upload video lên server storage...")
    print("-" * 60)
    
    result = upload_video_to_storage(selected_video)
    
    print("-" * 60)
    
    if result['success']:
        upload_time = result['upload_time']
        speed_mbps = file_size_mb / upload_time if upload_time > 0 else 0
        
        print(f"\n✅ Upload thành công!")
        print(f"\n📊 KẾT QUẢ:")
        print(f"   • Thời gian upload: {upload_time:.2f} giây")
        print(f"   • Tốc độ upload: {speed_mbps:.2f} MB/s")
        print(f"   • Kích thước file: {file_size_mb:.2f} MB")
        print(f"\n🔗 URL: {result['public_url']}")
        print(f"📝 S3 Key: {result['s3_key']}")
        print(f"🪣 Bucket: {result.get('bucket_name', 'N/A')}")
        
        print(f"\n🔍 Đang kiểm tra URL...")
        url_test = test_url(result['public_url'])
        
        if url_test['accessible']:
            print(f"✅ URL hoạt động tốt!")
            print(f"   • Status: {url_test['status_code']}")
            print(f"   • Content-Type: {url_test.get('content_type', 'N/A')}")
            print(f"   • Content-Length: {url_test.get('content_length', 'N/A')} bytes")
            print(f"\n💡 Bạn có thể mở URL này trong trình duyệt để xem video")
        else:
            print(f"⚠️  URL không thể truy cập!")
            print(f"   • Lỗi: {url_test.get('error', 'Unknown error')}")
            if 'status_code' in url_test:
                print(f"   • Status Code: {url_test['status_code']}")
            print(f"\n💡 Có thể cần:")
            print(f"   - Kiểm tra cấu hình ACL (public-read)")
            print(f"   - Kiểm tra bucket policy")
            print(f"   - Thử dùng presigned URL")
    else:
        print(f"\n❌ Upload thất bại!")
        print(f"   • Thời gian trước khi lỗi: {result['upload_time']:.2f} giây")
        print(f"   • Lỗi: {result.get('error', 'Unknown error')}")
    
    print("\n" + "=" * 60)

if __name__ == "__main__":
    main()

