import os
import modal
from modal import Image, App, web_endpoint, asgi_app
from fastapi import FastAPI, UploadFile, File, Form
import requests as http_requests
from fastapi.responses import JSONResponse
import tempfile
import shutil

# Load environment variables từ .env file (nếu có python-dotenv)
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    print("Warning: python-dotenv not installed. Install it with: pip install python-dotenv")
    print("Continuing without .env file support...")

from config import ModalConfig


def download_model():
    import gdown
    import os
    import sys

    # Đảm bảo /root trong Python path để import config
    if "/root" not in sys.path:
        sys.path.insert(0, "/root")

    from config import ModalConfig

    models_dir = ModalConfig.MODELS_DIR
    weapon_model_dir = ModalConfig.WEAPON_MODEL_DIR
    weapon_model_file = ModalConfig.WEAPON_MODEL_FILE
    file_id = ModalConfig.GOOGLE_DRIVE_FILE_ID

    os.makedirs(f"{models_dir}/{weapon_model_dir}", exist_ok=True)
    model_path = f"{models_dir}/{weapon_model_dir}/{weapon_model_file}"

    if not os.path.exists(model_path):
        if not file_id:
            raise ValueError("GOOGLE_DRIVE_FILE_ID không được để trống trong .env file")
        url = f"https://drive.google.com/uc?id={file_id}"
        gdown.download(url, model_path, quiet=False)
    return model_path

def preload_resnet18():
    """Pre-download ResNet18 model để tránh download mỗi lần cold start"""
    import torch
    from torchvision import models
    import os
    
    print("[Image Build] Pre-loading ResNet18 model...", flush=True)
    cache_dir = "/root/.cache/torch/hub/checkpoints"
    os.makedirs(cache_dir, exist_ok=True)
    
    # Trong quá trình build image không có GPU, dùng CPU để download và cache model
    # Model sẽ được load lên GPU khi runtime (trong container có GPU)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"[Image Build] Using device: {device} (build time - model will use GPU at runtime)", flush=True)
    
    model = models.resnet18(weights=models.ResNet18_Weights.DEFAULT)
    model.fc = torch.nn.Identity()
    model = model.to(device)
    model.eval()
    
    print("[Image Build] ResNet18 model pre-loaded and cached successfully", flush=True)
    return "ResNet18 pre-loaded"

# Build image với cấu hình từ config
# Đọc tất cả environment variables từ .env và set vào image
env_vars = {
    "YOLO_MODELS_DIR": ModalConfig.YOLO_MODELS_DIR,
    "PYTHONPATH": "/root",
    "MODAL_APP_NAME": ModalConfig.APP_NAME,
    "PYTHON_VERSION": ModalConfig.PYTHON_VERSION,
    "MODELS_DIR": ModalConfig.MODELS_DIR,
    "WEAPON_MODEL_DIR": ModalConfig.WEAPON_MODEL_DIR,
    "WEAPON_MODEL_FILE": ModalConfig.WEAPON_MODEL_FILE,
    "GOOGLE_DRIVE_FILE_ID": ModalConfig.GOOGLE_DRIVE_FILE_ID,
    "LOCAL_APP_DIR": ModalConfig.LOCAL_APP_DIR,
    "REMOTE_APP_PATH": ModalConfig.REMOTE_APP_PATH,
    "HEALTH_CONCURRENT_INPUTS": str(ModalConfig.HEALTH_CONCURRENT_INPUTS),
    "HEALTH_TIMEOUT": str(ModalConfig.HEALTH_TIMEOUT),
    "HEALTH_CONTAINER_IDLE_TIMEOUT": str(ModalConfig.HEALTH_CONTAINER_IDLE_TIMEOUT),
    "WEAPON_DETECT_CONCURRENT_INPUTS": str(ModalConfig.WEAPON_DETECT_CONCURRENT_INPUTS),
    "WEAPON_DETECT_TIMEOUT": str(ModalConfig.WEAPON_DETECT_TIMEOUT),
    "WEAPON_DETECT_CONTAINER_IDLE_TIMEOUT": str(ModalConfig.WEAPON_DETECT_CONTAINER_IDLE_TIMEOUT),
    "POSE_CONCURRENT_INPUTS": str(ModalConfig.POSE_CONCURRENT_INPUTS),
    "POSE_TIMEOUT": str(ModalConfig.POSE_TIMEOUT),
    "POSE_CONTAINER_IDLE_TIMEOUT": str(ModalConfig.POSE_CONTAINER_IDLE_TIMEOUT),
    "S3_STORAGE_ACCESS_KEY": ModalConfig.STORAGE_ACCESS_KEY,
    "S3_STORAGE_SECRET_KEY": ModalConfig.STORAGE_SECRET_KEY,
    "S3_STORAGE_BUCKET": ModalConfig.STORAGE_BUCKET,
    "S3_STORAGE_ENDPOINT": ModalConfig.STORAGE_ENDPOINT,
    "S3_STORAGE_REGION": getattr(ModalConfig, 'STORAGE_REGION', 'ap-northeast-1'),
    "S3_STORAGE_PUBLIC_URL": getattr(ModalConfig, 'STORAGE_PUBLIC_URL', 'https://pbmuphmqlhdnrrnzupvv.supabase.co/storage/v1/object/public'),
}

image = (
    Image.debian_slim(python_version=ModalConfig.PYTHON_VERSION)
    .apt_install(*ModalConfig.SYSTEM_PACKAGES)
    .pip_install(*ModalConfig.PYTHON_PACKAGES)
    .add_local_file("config.py", remote_path="/root/config.py", copy=True)
    .env(env_vars)
    .run_function(download_model)
    .run_function(preload_resnet18)
    .add_local_dir(ModalConfig.LOCAL_APP_DIR, remote_path=ModalConfig.REMOTE_APP_PATH)
)

app = App(ModalConfig.APP_NAME)

# Tạo FastAPI app
web_app = FastAPI()


# ===== WEAPON DETECTION =====
@web_app.post("/weapon/detect")
async def weapon_detect_endpoint(
    video: UploadFile = File(None),
    video_url: str = Form(None)
):
    from app.services.weapon_detection.weapon_detector import WeaponDetector

    temp_dir = tempfile.mkdtemp()
    try:
        if video_url:
            print(f"[API] Downloading video from URL: {video_url}", flush=True)
            filename = os.path.basename(video_url).split('?')[0] or "video.mp4"
            video_path = os.path.join(temp_dir, filename)
            response = http_requests.get(video_url, stream=True, timeout=300)
            response.raise_for_status()
            with open(video_path, "wb") as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
        elif video:
            filename = video.filename or "video.mp4"
            video_path = os.path.join(temp_dir, filename)
            with open(video_path, "wb") as f:
                content = await video.read()
                f.write(content)
        else:
            return JSONResponse(
                status_code=400,
                content={"error": "Either video or video_url must be provided"}
            )

        ext = filename.rsplit('.', 1)[1].lower() if '.' in filename else ''
        
        if ext in ['jpg', 'jpeg', 'png']:
            result = WeaponDetector.detect_from_image(video_path)
        else:
            result = WeaponDetector.detect_from_video(video_path)
        
        return result
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


# ===== EXTRACT TEMPLATE =====
@web_app.post("/pose/extract-template")
async def extract_template_endpoint(
    video: UploadFile = File(None),
    video_url: str = Form(None)
):
    from app.services.pose_scoring.pose_scorer import PoseScorer
    import numpy as np
    import base64

    temp_dir = tempfile.mkdtemp()
    try:
        if video_url:
            print(f"[API] Downloading video from URL: {video_url}", flush=True)
            filename = os.path.basename(video_url).split('?')[0] or "video.mp4"
            video_path = os.path.join(temp_dir, filename)
            response = http_requests.get(video_url, stream=True, timeout=300)
            response.raise_for_status()
            with open(video_path, "wb") as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
        elif video:
            video_path = os.path.join(temp_dir, video.filename or "video.mp4")
            with open(video_path, "wb") as f:
                content = await video.read()
                f.write(content)
        else:
            return JSONResponse(
                status_code=400,
                content={"error": "Either video or video_url must be provided"}
            )

        template = PoseScorer.extract_template_from_video(video_path)
        template_bytes = template.tobytes()
        template_b64 = base64.b64encode(template_bytes).decode("utf-8")

        return {
            "template": template_b64,
            "shape": template.shape,
            "dtype": str(template.dtype),
        }
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


# ===== POSE SCORE =====
@web_app.post("/pose/score")
async def pose_score_endpoint(
    student_video: UploadFile = File(None),
    teacher_video: UploadFile = File(None),
    student_video_url: str = Form(None),
    teacher_video_url: str = Form(None),
):
    from app.services.pose_scoring.pose_scorer import PoseScorer
    import numpy as np
    import time

    print(f"\n{'='*70}", flush=True)
    print(f"[API] ===== POSE SCORE REQUEST RECEIVED =====", flush=True)
    
    temp_dir = tempfile.mkdtemp()
    start_time = time.time()
    try:
        # Handle student video
        if student_video_url:
            print(f"[API] Downloading student video from URL: {student_video_url}", flush=True)
            student_filename = os.path.basename(student_video_url).split('?')[0] or "student.mp4"
            student_path = os.path.join(temp_dir, student_filename)
            response = http_requests.get(student_video_url, stream=True, timeout=300)
            response.raise_for_status()
            with open(student_path, "wb") as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            file_size = os.path.getsize(student_path) / (1024*1024)
            print(f"[API] Student video downloaded: {student_path} ({file_size:.2f} MB)", flush=True)
        elif student_video:
            print(f"[API] Student video filename: {student_video.filename}", flush=True)
            student_filename = student_video.filename or "student.mp4"
            student_path = os.path.join(temp_dir, student_filename)
            with open(student_path, "wb") as f:
                content = await student_video.read()
                f.write(content)
            print(f"[API] Student video saved: {student_path} ({len(content) / (1024*1024):.2f} MB)", flush=True)
        else:
            return JSONResponse(
                status_code=400,
                content={"error": "Either student_video or student_video_url must be provided"}
            )

        # Handle teacher video
        if teacher_video_url:
            print(f"[API] Downloading teacher video from URL: {teacher_video_url}", flush=True)
            teacher_filename = os.path.basename(teacher_video_url).split('?')[0] or "teacher.mp4"
            teacher_path = os.path.join(temp_dir, teacher_filename)
            response = http_requests.get(teacher_video_url, stream=True, timeout=300)
            response.raise_for_status()
            with open(teacher_path, "wb") as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            file_size = os.path.getsize(teacher_path) / (1024*1024)
            print(f"[API] Teacher video downloaded: {teacher_path} ({file_size:.2f} MB)", flush=True)
        elif teacher_video:
            print(f"[API] Teacher video filename: {teacher_video.filename}", flush=True)
            teacher_filename = teacher_video.filename or "teacher.mp4"
            teacher_path = os.path.join(temp_dir, teacher_filename)
            with open(teacher_path, "wb") as f:
                content = await teacher_video.read()
                f.write(content)
            print(f"[API] Teacher video saved: {teacher_path} ({len(content) / (1024*1024):.2f} MB)", flush=True)
        else:
            return JSONResponse(
                status_code=400,
                content={"error": "Either teacher_video or teacher_video_url must be provided"}
            )
        
        print(f"{'='*70}\n", flush=True)

        print(f"[API] Starting pose scoring...", flush=True)
        result = PoseScorer.score_video(student_path, teacher_path)
        
        elapsed_time = time.time() - start_time
        print(f"\n[API] ===== POSE SCORE REQUEST COMPLETED =====", flush=True)
        print(f"[API] Total processing time: {elapsed_time:.2f} seconds", flush=True)
        print(f"[API] Result: {result}", flush=True)
        print(f"{'='*70}\n", flush=True)

        def convert_to_native(obj):
            if isinstance(obj, np.integer):
                return int(obj)
            elif isinstance(obj, np.floating):
                return float(obj)
            elif isinstance(obj, np.ndarray):
                return obj.tolist()
            elif isinstance(obj, dict):
                return {key: convert_to_native(value) for key, value in obj.items()}
            elif isinstance(obj, list):
                return [convert_to_native(item) for item in obj]
            return obj

        result = convert_to_native(result)
        return result

    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


# ===== MOUNT FASTAPI =====
@app.function(
    image=image,
    gpu="T4",
    allow_concurrent_inputs=10,  # Giảm từ 50
    timeout=3600,  # Tăng từ 1800
    container_idle_timeout=600,
    memory=8192,  # Thêm memory
)
@asgi_app()
def fastapi_app():
    return web_app


# ===== HEALTH CHECK (giữ nguyên) =====
@app.function(image=image, timeout=60)
@web_endpoint(method="GET", label="health")
def health():
    return {"status": "ok", "service": "ai-server"}
