import requests
import os
import time
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    print("Warning: python-dotenv not installed. Install with: pip install python-dotenv")
    print("Using environment variables directly...")

WORKSPACE = os.getenv("MODAL_WORKSPACE") or os.getenv("MODAL_USERNAME") or "ctv55345"
APP_NAME = os.getenv("MODAL_APP_NAME", "ai-server")
STUDENT_VIDEO = r"D:\KAKAKA\ĐATN_H.anh_Final_9_1\Score_Compare\v1.mp4"
SCORE_COMPARE_DIR = r"D:\KAKAKA\ĐATN_H.anh_Final_9_1\Score_Compare"

def get_url(endpoint):
    return f"https://{WORKSPACE}--{APP_NAME}-fastapi-app.modal.run/{endpoint}"

def test_health():
    print("\n" + "="*60)
    print("1️⃣ TEST HEALTH CHECK")
    print("="*60)
    url = f"https://{WORKSPACE}--health.modal.run"
    try:
        res = requests.get(url, timeout=10)
        print(f"   Status: {res.status_code}")
        print(f"   Response: {res.json()}")
        return res.status_code == 200
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False

def test_pose_score(student_video_path, teacher_video_path):
    print("\n" + "="*60)
    print("2️⃣ TEST POSE SCORE")
    print("="*60)
    
    if not os.path.exists(student_video_path):
        print(f"   ❌ Student video not found: {student_video_path}")
        return False
    
    if not os.path.exists(teacher_video_path):
        print(f"   ❌ Teacher video not found: {teacher_video_path}")
        return False
    
    url = get_url("pose/score")
    print(f"   Endpoint: {url}")
    print(f"   Student video: {os.path.basename(student_video_path)}")
    print(f"   Teacher video: {os.path.basename(teacher_video_path)}")
    
    student_size_mb = os.path.getsize(student_video_path) / (1024*1024)
    teacher_size_mb = os.path.getsize(teacher_video_path) / (1024*1024)
    print(f"   Student size: {student_size_mb:.1f}MB")
    print(f"   Teacher size: {teacher_size_mb:.1f}MB")
    
    try:
        with open(student_video_path, 'rb') as sv, open(teacher_video_path, 'rb') as tv:
            files = {
                'student_video': (os.path.basename(student_video_path), sv, 'video/mp4'),
                'teacher_video': (os.path.basename(teacher_video_path), tv, 'video/mp4')
            }
            data = {}
            
            print(f"\n   ⏳ Sending request (timeout: 1800s)...")
            start_time = time.time()
            
            response = requests.post(
                url,
                files=files,
                data=data,
                timeout=1800
            )
            
            elapsed_time = time.time() - start_time
            print(f"   ⏱️  Time elapsed: {elapsed_time:.1f}s")
            print(f"   Status: {response.status_code}")
            
            if response.status_code == 200:
                result = response.json()
                print(f"\n   ✅ SUCCESS!")
                print(f"   📊 Results:")
                print(f"      - Total Score: {result.get('total_score', 'N/A')}/100")
                print(f"      - DTW Distance: {result.get('dtw_distance', 'N/A')}")
                print(f"      - Motion Ratio: {result.get('motion_ratio', 'N/A')}")
                print(f"      - Feedback: {result.get('feedback', 'N/A')}")
                return True
            else:
                print(f"   ❌ Error: {response.status_code}")
                try:
                    error_detail = response.json()
                    print(f"   Error details: {error_detail}")
                except:
                    print(f"   Response: {response.text[:1000]}")
                return False
                
    except requests.exceptions.Timeout:
        print(f"   ❌ Request timeout (>1800s)")
        return False
    except Exception as e:
        print(f"   ❌ Error: {type(e).__name__}: {str(e)}")
        return False

def find_teacher_videos(directory):
    teacher_videos = []
    if os.path.exists(directory):
        for file in os.listdir(directory):
            if file.endswith('.mp4'):
                file_lower = file.lower()
                if 'teacher' in file_lower or 'mẫu' in file_lower:
                    teacher_videos.append(os.path.join(directory, file))
    return teacher_videos

def main():
    print("\n" + "="*60)
    print("AI SERVER - POSE SCORE API TEST")
    print("="*60)
    print(f"Workspace: {WORKSPACE}")
    print(f"App Name: {APP_NAME}")
    print(f"Student Video: {STUDENT_VIDEO}")
    print(f"Score Compare Dir: {SCORE_COMPARE_DIR}")
    
    if not test_health():
        print("\n❌ Health check failed! Cannot proceed.")
        return
    
    if not os.path.exists(STUDENT_VIDEO):
        print(f"\n❌ Student video not found: {STUDENT_VIDEO}")
        return
    
    teacher_videos = find_teacher_videos(SCORE_COMPARE_DIR)
    
    if not teacher_videos:
        print(f"\n⚠️  No teacher videos found in {SCORE_COMPARE_DIR}")
        print("   Looking for videos with 'teacher' or 'mẫu' in filename...")
        all_videos = [f for f in os.listdir(SCORE_COMPARE_DIR) if f.endswith('.mp4')] if os.path.exists(SCORE_COMPARE_DIR) else []
        if all_videos:
            print(f"   Available videos: {', '.join(all_videos[:5])}")
            use_first = input(f"\n   Use first video as teacher? (y/n): ").strip().lower()
            if use_first == 'y':
                teacher_videos = [os.path.join(SCORE_COMPARE_DIR, all_videos[0])]
            else:
                return
        else:
            return
    else:
        print(f"\n📹 Found {len(teacher_videos)} teacher video(s):")
        for i, tv in enumerate(teacher_videos, 1):
            print(f"   {i}. {os.path.basename(tv)}")
    
    for teacher_video in teacher_videos:
        print(f"\n{'='*60}")
        print(f"Testing with teacher: {os.path.basename(teacher_video)}")
        print(f"{'='*60}")
        test_pose_score(STUDENT_VIDEO, teacher_video)
        print("\n")
    
    print("="*60)
    print("TEST COMPLETED")
    print("="*60)

if __name__ == "__main__":
    main()

