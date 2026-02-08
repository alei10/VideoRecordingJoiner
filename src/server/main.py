from fastapi import FastAPI, BackgroundTasks, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn
import os
import sys
import json
import traceback
from pathlib import Path
import asyncio

# 添加上级目录到路径
sys.path.append(str(Path(__file__).parent.parent))
sys.path.append(str(Path(__file__).parent.parent.parent))

# 导入日志记录器
from logger import logger

# 尝试不同的导入路径
try:
    from scanner.src.lib import scan_directory, group_videos_by_day, group_videos_by_month
except ImportError:
    try:
        from src.scanner.src.lib import scan_directory, group_videos_by_day, group_videos_by_month
    except ImportError:
        # 直接导入Python实现的扫描器（备用方案）
        import os
        import re
        from datetime import datetime
        
        class VideoFile:
            def __init__(self, path, filename, timestamp, datetime):
                self.path = path
                self.filename = filename
                self.timestamp = timestamp
                self.datetime = datetime
        
        class VideoGroup:
            def __init__(self, key, files):
                self.key = key
                self.files = files
        
        async def scan_directory(directory):
            videos = []
            extensions = ['.mp4', '.avi', '.mov', '.mkv', '.ts']
            
            for root, dirs, files in os.walk(directory):
                for file in files:
                    if any(file.lower().endswith(ext) for ext in extensions):
                        path = os.path.join(root, file)
                        timestamp = extract_timestamp(file)
                        dt = parse_datetime(timestamp) if timestamp else None
                        videos.append(VideoFile(path, file, timestamp, dt))
            return videos
        
        def extract_timestamp(filename):
            # 匹配小米摄像头格式：20240320192213_20240320193309.mp4
            re1 = re.compile(r'^(\d{14})_\d{14}')
            match = re1.match(filename)
            if match:
                return match.group(1)
            
            # 匹配其他时间格式
            re2 = re.compile(r'^(\d{8}_\d{6})')
            match = re2.match(filename)
            if match:
                return match.group(1)
            
            # 匹配Unix时间戳格式：00M56S_1769418056.mp4
            re3 = re.compile(r'^\d+M\d+S_(\d+)\.mp4')
            match = re3.match(filename)
            if match:
                return match.group(1)
            
            return None
        
        def parse_datetime(timestamp):
            if not timestamp:
                return None
            
            # 尝试解析Unix时间戳
            try:
                timestamp_int = int(timestamp)
                return datetime.fromtimestamp(timestamp_int)
            except ValueError:
                pass
            
            # 尝试解析其他时间格式
            formats = ['%Y%m%d%H%M%S', '%Y%m%d_%H%M%S']
            for fmt in formats:
                try:
                    return datetime.strptime(timestamp, fmt)
                except ValueError:
                    continue
            return None
        
        def group_videos_by_day(videos):
            return group_videos(videos, '%Y-%m-%d')
        
        def group_videos_by_month(videos):
            return group_videos(videos, '%Y-%m')
        
        def group_videos(videos, format):
            groups = {}
            for video in videos:
                if video.datetime:
                    key = video.datetime.strftime(format)
                    if key not in groups:
                        groups[key] = []
                    groups[key].append(video)
            return [VideoGroup(key, files) for key, files in groups.items()]

try:
    from merger.src.lib import merge_videos, get_video_info, fix_audio_compatibility
except ImportError:
    try:
        from src.merger.src.lib import merge_videos, get_video_info, fix_audio_compatibility
    except ImportError:
        # 直接实现Python版本的合并功能
        import subprocess
        import json
        
        class MergeResult:
            def __init__(self, output_path, success, message, duration):
                self.output_path = output_path
                self.success = success
                self.message = message
                self.duration = duration
        
        class VideoInfo:
            def __init__(self, path, duration, video_codec, audio_codec, width, height):
                self.path = path
                self.duration = duration
                self.video_codec = video_codec
                self.audio_codec = audio_codec
                self.width = width
                self.height = height
        
        async def merge_videos(videos, output_path, use_hardware_accel):
            import time
            start_time = time.time()
            
            if not videos:
                return MergeResult("", False, "No videos to merge", 0)
            
            # 确保输出目录存在
            output_dir = os.path.dirname(output_path)
            if output_dir and not os.path.exists(output_dir):
                os.makedirs(output_dir, exist_ok=True)
            
            # 创建文件列表
            list_path = os.path.join(output_dir, "merge_list.txt")
            with open(list_path, 'w', encoding='utf-8') as f:
                for video in videos:
                    f.write(f"file '{video}'\n")
            
            # 尝试使用硬件加速
            if use_hardware_accel:
                cmd = ['ffmpeg', '-y', '-f', 'concat', '-safe', '0', '-i', list_path, '-c:v', 'h264_nvenc', '-preset', 'medium', '-c:a', 'aac', output_path]
                result = subprocess.run(cmd, capture_output=True, text=True)
                duration = time.time() - start_time
                
                # 如果硬件加速失败，回退到软件编码
                if result.returncode != 0:
                    # 清理文件列表
                    if os.path.exists(list_path):
                        os.remove(list_path)
                    # 重新创建文件列表
                    with open(list_path, 'w', encoding='utf-8') as f:
                        for video in videos:
                            f.write(f"file '{video}'\n")
                    # 使用软件编码，同时转换音频为AAC
                    cmd = ['ffmpeg', '-y', '-f', 'concat', '-safe', '0', '-i', list_path, '-c:v', 'copy', '-c:a', 'aac', '-b:a', '128k', output_path]
                    result = subprocess.run(cmd, capture_output=True, text=True)
                    duration = time.time() - start_time
            else:
                # 直接使用软件编码，同时转换音频为AAC
                cmd = ['ffmpeg', '-y', '-f', 'concat', '-safe', '0', '-i', list_path, '-c:v', 'copy', '-c:a', 'aac', '-b:a', '128k', output_path]
                result = subprocess.run(cmd, capture_output=True, text=True)
                duration = time.time() - start_time
            
            # 清理文件列表
            if os.path.exists(list_path):
                os.remove(list_path)
            
            if result.returncode == 0:
                return MergeResult(output_path, True, "Merge successful", duration)
            else:
                return MergeResult(output_path, False, f"Merge failed: {result.stderr}", duration)
        
        async def get_video_info(video_path):
            cmd = [
                'ffprobe', '-v', 'quiet', '-print_format', 'json',
                '-show_format', '-show_streams', video_path
            ]
            result = subprocess.run(cmd, capture_output=True, text=True)
            
            if result.returncode != 0:
                raise Exception(f"Failed to get video info: {result.stderr}")
            
            info = json.loads(result.stdout)
            format_info = info.get('format', {})
            duration = float(format_info.get('duration', '0'))
            
            streams = info.get('streams', [])
            video_stream = next((s for s in streams if s.get('codec_type') == 'video'), None)
            audio_stream = next((s for s in streams if s.get('codec_type') == 'audio'), None)
            
            video_codec = video_stream.get('codec_name', 'unknown') if video_stream else 'unknown'
            audio_codec = audio_stream.get('codec_name', 'none') if audio_stream else 'none'
            width = video_stream.get('width', 0) if video_stream else 0
            height = video_stream.get('height', 0) if video_stream else 0
            
            return VideoInfo(video_path, duration, video_codec, audio_codec, width, height)
        
        async def fix_audio_compatibility(input_path, output_path):
            import time
            start_time = time.time()
            
            cmd = [
                'ffmpeg', '-y', '-i', input_path,
                '-c:v', 'copy', '-c:a', 'aac', '-b:a', '128k',
                output_path
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True)
            duration = time.time() - start_time
            
            if result.returncode == 0:
                return MergeResult(output_path, True, "Audio fixed successfully", duration)
            else:
                return MergeResult(output_path, False, f"Failed to fix audio: {result.stderr}", duration)

try:
    from detector.person_detector import PersonDetector
    logger.info("Successfully imported PersonDetector from detector.person_detector")
except ImportError:
    try:
        from src.detector.person_detector import PersonDetector
        logger.info("Successfully imported PersonDetector from src.detector.person_detector")
    except ImportError as e:
        logger.error(f"Failed to import PersonDetector: {e}")
        # 简化的人体检测实现
        class PersonDetector:
            def __init__(self, use_tensorrt=True, conf_threshold=0.4):
                self.conf_threshold = conf_threshold
                self.use_tensorrt = use_tensorrt
                logger.warning("Using fallback PersonDetector implementation (returns empty list)")
            
            def process_video(self, video_path, output_dir, skip_sec=0.5):
                # 简化实现，返回空列表
                logger.warning(f"Fallback implementation called for {video_path}")
                return []

from task_queue import task_queue
from nvidia_accelerator import nvidia_accelerator

app = FastAPI(title="Video Recording Joiner API")

# 配置CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 应用启动事件
@app.on_event("startup")
async def startup_event():
    logger.info("应用启动中...")
    try:
        await task_queue.start()
        logger.info("任务队列已启动")
    except Exception as e:
        logger.exception(f"启动任务队列失败: {e}")

# 应用关闭事件
@app.on_event("shutdown")
async def shutdown_event():
    logger.info("应用关闭中...")
    try:
        await task_queue.stop()
        logger.info("任务队列已停止")
    except Exception as e:
        logger.exception(f"停止任务队列失败: {e}")

class ScanRequest(BaseModel):
    directory: str

class MergeRequest(BaseModel):
    input_dir: str
    output_dir: str
    merge_mode: str = "day"
    output_format: str = "mp4"
    filename_format: str = "yyyy-MM-dd"
    use_hardware_accel: bool = True

class PersonDetectionRequest(BaseModel):
    input_dir: str
    output_dir: str
    conf_threshold: float = 0.4
    skip_sec: float = 0.5

class TaskStatus(BaseModel):
    task_id: str
    status: str
    progress: float
    result: dict = None

class CreateTaskRequest(BaseModel):
    task_type: str
    params: dict




@app.get("/api/health")
async def health_check():
    logger.info("健康检查请求")
    return {"status": "healthy"}

@app.get("/api/gpu-info")
async def get_gpu_info():
    logger.info("GPU信息请求")
    try:
        gpu_info = nvidia_accelerator.get_gpu_info()
        logger.info(f"GPU信息: {gpu_info}")
        return gpu_info
    except Exception as e:
        logger.exception(f"获取GPU信息失败: {e}")
        return {"available": False, "error": str(e)}

@app.get("/api/logs")
async def get_logs():
    """获取最近的日志文件"""
    logger.info("日志文件请求")
    try:
        logs = logger.get_latest_logs()
        return {"logs": logs}
    except Exception as e:
        logger.exception(f"获取日志文件失败: {e}")
        return {"logs": [], "error": str(e)}

@app.post("/api/tasks", status_code=201)
async def create_task(request: CreateTaskRequest):
    logger.log_operation("创建任务", f"任务类型: {request.task_type}")
    try:
        task_id = await task_queue.add_task(request.task_type, request.params)
        return {"task_id": task_id}
    except Exception as e:
        logger.exception(f"创建任务失败: {e}")
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/api/tasks/current")
async def get_current_task():
    """获取当前运行的任务"""
    current_task = task_queue.get_current_task()
    if current_task is None:
        return {"has_task": False}
    return {"has_task": True, "task": current_task}

@app.get("/api/tasks/{task_id}")
async def get_task_status(task_id: str):
    status = task_queue.get_task_status(task_id)
    if status is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return status


async def notify_status_change(task):
    await task_queue.notify_status_change(task)

@app.post("/api/tasks/{task_id}/stop")
async def stop_task(task_id: str):
    """停止任务"""
    logger.log_operation("停止任务", f"任务ID: {task_id}")
    success = await task_queue.cancel_task(task_id)
    if not success:
        raise HTTPException(status_code=404, detail="Task not found or already completed")
    return {"success": True, "message": "Task cancellation requested"}

@app.websocket("/ws/tasks")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    task_queue.websockets.append(websocket)
    try:
        while True:
            # 保持连接开放以接收更新
            await websocket.receive_text()
    except WebSocketDisconnect:
        task_queue.websockets.remove(websocket)

async def on_task_status_change(task):
    """任务状态变更时的回调函数"""
    for ws in task_queue.websockets:
        try:
            await ws.send_json({
                "task_id": task.task_id,
                "status": task.status,
                "progress": task.progress,
                "result": task.result,
                "error": task.error
            })
        except Exception as e:
            logger.warning(f"发送WebSocket消息失败: {e}")

task_queue.notify_callback = on_task_status_change


@app.post("/api/tasks/{task_id}/pause")
async def pause_task(task_id: str):
    success = task_queue.pause_task(task_id)
    if not success:
        raise HTTPException(status_code=404, detail="Task not found")
    return {"success": True, "message": "Task pause requested"}

@app.post("/api/tasks/{task_id}/resume")
async def resume_task(task_id: str):
    success = task_queue.resume_task(task_id)
    if not success:
        raise HTTPException(status_code=404, detail="Task not found")
    return {"success": True, "message": "Task resume requested"}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
