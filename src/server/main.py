from fastapi import FastAPI, BackgroundTasks, HTTPException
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
except ImportError:
    try:
        from src.detector.person_detector import PersonDetector
    except ImportError:
        # 简化的人体检测实现
        class PersonDetector:
            def __init__(self, use_tensorrt=True, conf_threshold=0.4):
                self.conf_threshold = conf_threshold
                self.use_tensorrt = use_tensorrt
            
            def process_video(self, video_path, output_dir, skip_sec=0.5):
                # 简化实现，返回空列表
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

@app.post("/api/scan")
async def scan_directory_api(request: ScanRequest):
    logger.log_operation("扫描目录", f"目录: {request.directory}")
    try:
        # 验证目录是否存在
        import os
        if not os.path.exists(request.directory):
            error_msg = f"目录不存在: {request.directory}"
            logger.error(error_msg)
            raise HTTPException(status_code=400, detail=error_msg)
        
        videos = await scan_directory(request.directory)
        day_groups = group_videos_by_day(videos)
        month_groups = group_videos_by_month(videos)
        
        # 安全构建结果，确保所有值都是可序列化的
        result = {
            "files": []
        }
        
        # 处理文件列表
        for v in videos:
            try:
                file_item = {
                    "path": str(v.path) if hasattr(v, 'path') else "",
                    "filename": str(v.filename) if hasattr(v, 'filename') else "",
                    "timestamp": str(v.timestamp) if hasattr(v, 'timestamp') else None
                }
                result["files"].append(file_item)
            except Exception as e:
                logger.warning(f"处理文件项时出错: {e}")
                continue
        
        # 处理日分组
        result["day_groups"] = []
        for g in day_groups:
            try:
                group_item = {
                    "key": str(g.key) if hasattr(g, 'key') else "",
                    "count": len(g.files) if hasattr(g, 'files') else 0
                }
                result["day_groups"].append(group_item)
            except Exception as e:
                logger.warning(f"处理日分组时出错: {e}")
                continue
        
        # 处理月分组
        result["month_groups"] = []
        for g in month_groups:
            try:
                group_item = {
                    "key": str(g.key) if hasattr(g, 'key') else "",
                    "count": len(g.files) if hasattr(g, 'files') else 0
                }
                result["month_groups"].append(group_item)
            except Exception as e:
                logger.warning(f"处理月分组时出错: {e}")
                continue
        
        logger.info(f"扫描完成，找到 {len(videos)} 个视频文件")
        return result
    except json.JSONDecodeError as e:
        error_msg = f"JSON解析错误: {e}"
        logger.error(error_msg)
        raise HTTPException(status_code=400, detail=error_msg)
    except Exception as e:
        logger.exception(f"扫描目录失败: {e}")
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/api/merge")
async def merge_videos_api(request: MergeRequest, background_tasks: BackgroundTasks):
    logger.log_operation("合并视频", f"输入目录: {request.input_dir}, 输出目录: {request.output_dir}, 模式: {request.merge_mode}")
    try:
        # 扫描目录获取视频文件
        videos = await scan_directory(request.input_dir)
        logger.info(f"找到 {len(videos)} 个视频文件")
        
        # 根据合并模式分组
        if request.merge_mode == "day":
            groups = group_videos_by_day(videos)
        else:
            groups = group_videos_by_month(videos)
        logger.info(f"按 {request.merge_mode} 分组，共 {len(groups)} 组")
        
        # 执行合并
        results = []
        for group in groups:
            video_paths = [v.path for v in group.files]
            output_path = os.path.join(
                request.output_dir,
                f"{group.key}.{request.output_format}"
            )
            
            logger.info(f"合并组 {group.key}，共 {len(video_paths)} 个视频")
            result = await merge_videos(
                video_paths,
                output_path,
                request.use_hardware_accel
            )
            results.append(result)
            
            if result.success:
                logger.info(f"合并成功: {result.output_path}")
            else:
                logger.error(f"合并失败: {result.message}")
        
        success_count = len([r for r in results if r.success])
        output_files = [r.output_path for r in results if r.success]
        
        result_data = {
            "success_count": success_count,
            "output_files": output_files,
            "results": [
                {
                    "output_path": r.output_path,
                    "success": r.success,
                    "message": r.message,
                    "duration": r.duration
                }
                for r in results
            ]
        }
        
        logger.info(f"合并完成，成功 {success_count} 个，失败 {len(results) - success_count} 个")
        return result_data
    except Exception as e:
        logger.exception(f"合并视频失败: {e}")
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/api/detect-persons")
async def detect_persons_api(request: PersonDetectionRequest, background_tasks: BackgroundTasks):
    logger.log_operation("人体检测", f"输入目录: {request.input_dir}, 输出目录: {request.output_dir}, 置信度: {request.conf_threshold}, 间隔: {request.skip_sec}")
    try:
        # 扫描目录获取视频文件
        videos = await scan_directory(request.input_dir)
        video_paths = [v.path for v in videos]
        logger.info(f"找到 {len(video_paths)} 个视频文件")
        
        # 初始化检测器
        detector = PersonDetector(use_tensorrt=True, conf_threshold=request.conf_threshold)
        logger.info("人体检测器初始化完成")
        
        # 处理每个视频
        processed_count = 0
        extracted_count = 0
        
        for video_path in video_paths:
            logger.info(f"处理视频: {video_path}")
            intervals = detector.process_video(
                video_path,
                request.output_dir,
                request.skip_sec
            )
            processed_count += 1
            extracted_count += len(intervals)
            logger.info(f"视频处理完成，提取 {len(intervals)} 个有人片段")
        
        result_data = {
            "processed_count": processed_count,
            "extracted_count": extracted_count,
            "message": f"成功处理 {processed_count} 个视频，提取 {extracted_count} 个有人片段"
        }
        
        logger.info(f"人体检测完成，处理 {processed_count} 个视频，提取 {extracted_count} 个有人片段")
        return result_data
    except Exception as e:
        logger.exception(f"人体检测失败: {e}")
        raise HTTPException(status_code=400, detail=str(e))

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

@app.post("/api/tasks")
async def create_task(task_type: str, params: dict):
    task_id = await task_queue.add_task(task_type, params)
    return {"task_id": task_id}

@app.get("/api/tasks/{task_id}")
async def get_task_status(task_id: str):
    status = task_queue.get_task_status(task_id)
    if status is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return status

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
