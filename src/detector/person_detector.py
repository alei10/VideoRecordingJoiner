import cv2
import numpy as np
import torch
import os
import subprocess
import logging
from pathlib import Path
from ultralytics import YOLO
from tqdm import tqdm

# 尝试导入 TensorRT 相关模块
try:
    import tensorrt as trt
    import pycuda.driver as cuda
    import pycuda.autoinit
    HAS_TENSORRT = True
    logging.info("Successfully imported TensorRT and pycuda")
except ImportError as e:
    HAS_TENSORRT = False
    trt = None
    cuda = None
    pycuda = None
    logging.warning(f"Failed to import TensorRT: {e}. Will use CPU/CUDA mode only.")

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger('PersonDetector')

class PersonDetector:
    def __init__(self, model_path='yolov8n.pt', use_tensorrt=True, conf_threshold=0.4):
        self.conf_threshold = conf_threshold
        # 只有在 TensorRT 可用时才启用
        self.use_tensorrt = use_tensorrt and HAS_TENSORRT
        self.model_path = model_path
        self.context = None
        self.stream = None
        self.model = self.load_model(model_path)
        self.cancel_requested = False
        logger.info(f"PersonDetector initialized with use_tensorrt={self.use_tensorrt}, conf_threshold={self.conf_threshold}")
    
    def cancel(self):
        """取消处理"""
        self.cancel_requested = True
        logger.info("Cancellation requested")
    
    def is_cancelled(self):
        """检查是否已取消"""
        return self.cancel_requested
        
    def load_model(self, model_path):
        # 检查模型是否存在
        if not os.path.exists(model_path):
            logger.warning(f"Model not found at {model_path}. Trying to download...")
            self.download_model(model_path)
        
        if not os.path.exists(model_path):
            logger.error(f"Failed to load model: {model_path} not found")
            # 尝试使用默认模型名称
            try:
                model_name = os.path.basename(model_path)
                logger.info(f"Trying to load model by name: {model_name}")
                model = YOLO(model_name)
                if torch.cuda.is_available():
                    model.to('cuda')
                    logger.info("Using CUDA for inference")
                else:
                    logger.info("Using CPU for inference")
                return model
            except Exception as e:
                logger.error(f"Failed to load model by name: {e}")
                return None
        
        # 只有在 TensorRT 可用时才尝试加载
        if self.use_tensorrt and HAS_TENSORRT and torch.cuda.is_available():
            try:
                return self.load_tensorrt_model(model_path)
            except Exception as e:
                logger.error(f"Failed to load TensorRT model: {e}. Falling back to YOLO model.")
                self.use_tensorrt = False
        
        try:
            model = YOLO(model_path)
            if torch.cuda.is_available():
                model.to('cuda')
                logger.info("Using CUDA for inference")
            else:
                logger.info("Using CPU for inference")
            return model
        except Exception as e:
            logger.error(f"Failed to load YOLO model: {e}")
            # 尝试直接使用模型名称
            try:
                model_name = os.path.basename(model_path)
                model = YOLO(model_name)
                if torch.cuda.is_available():
                    model.to('cuda')
                return model
            except Exception as e2:
                logger.error(f"Failed to load model by name: {e2}")
                return None
    
    def download_model(self, model_path):
        """下载预训练模型"""
        model_name = os.path.basename(model_path)
        try:
            # 使用 ultralytics 自动下载模型
            model = YOLO(model_name)
            logger.info(f"Downloaded model: {model_name}")
        except Exception as e:
            logger.error(f"Failed to download model: {e}")
    
    def load_tensorrt_model(self, model_path):
        trt_model_path = model_path.replace('.pt', '.engine')
        
        if not os.path.exists(trt_model_path):
            logger.info(f"TensorRT engine not found at {trt_model_path}. Converting...")
            try:
                self.convert_to_tensorrt(model_path, trt_model_path)
            except Exception as e:
                logger.error(f"Failed to convert to TensorRT: {e}")
                raise
        
        try:
            trt_logger = trt.Logger(trt.Logger.WARNING)
            runtime = trt.Runtime(trt_logger)
            
            with open(trt_model_path, "rb") as f:
                engine = runtime.deserialize_cuda_engine(f.read())
            
            # 缓存执行上下文
            self.context = engine.create_execution_context()
            self.stream = cuda.Stream()
            
            logger.info(f"Loaded TensorRT engine from {trt_model_path}")
            return engine
        except Exception as e:
            logger.error(f"Failed to load TensorRT engine: {e}")
            raise
    
    def convert_to_tensorrt(self, model_path, output_path):
        try:
            model = YOLO(model_path)
            # 导出为 TensorRT 引擎
            export_result = model.export(format='engine', device=0)
            engine_path = model_path.replace('.pt', '.engine')
            
            if os.path.exists(engine_path):
                os.rename(engine_path, output_path)
                logger.info(f"Converted model to TensorRT engine: {output_path}")
            else:
                logger.error(f"Exported engine not found at {engine_path}")
                raise FileNotFoundError(f"TensorRT engine export failed")
        except Exception as e:
            logger.error(f"Failed to convert model to TensorRT: {e}")
            raise
    
    def detect_persons(self, frame):
        if self.model is None:
            logger.error("Model not initialized")
            return np.array([])
        
        # 只有在 TensorRT 可用且模型是 TensorRT 引擎时才使用
        if HAS_TENSORRT and self.use_tensorrt and hasattr(trt, 'ICudaEngine') and isinstance(self.model, trt.ICudaEngine):
            try:
                return self.detect_with_tensorrt(frame)
            except Exception as e:
                logger.error(f"TensorRT detection failed: {e}. Falling back to YOLO detection.")
                self.use_tensorrt = False
                return self.detect_with_yolo(frame)
        else:
            return self.detect_with_yolo(frame)
    
    def detect_with_yolo(self, frame):
        try:
            logger.debug("Performing YOLO detection")
            results = self.model(frame, conf=self.conf_threshold, classes=[0])
            detections = results[0].boxes.data.cpu().numpy()
            logger.debug(f"YOLO detection found {len(detections)} objects")
            return detections
        except Exception as e:
            logger.error(f"YOLO detection failed: {e}")
            return np.array([])
    
    def detect_with_tensorrt(self, frame):
        if not HAS_TENSORRT:
            logger.error("TensorRT not available")
            return np.array([])
        
        engine = self.model
        
        # 确保上下文存在
        if self.context is None:
            self.context = engine.create_execution_context()
        
        if self.stream is None:
            self.stream = cuda.Stream()
        
        # 预处理图像
        input_shape = (640, 640)
        resized = cv2.resize(frame, input_shape)
        normalized = resized / 255.0
        transposed = np.transpose(normalized, (2, 0, 1))
        input_data = np.expand_dims(transposed, axis=0).astype(np.float32)
        
        # 分配CUDA内存
        input_size = input_data.nbytes
        output_size = 1000 * 8  # 假设最多1000个检测结果，每个结果8个浮点数
        
        # 缓存内存分配
        if not hasattr(self, 'd_input'):
            self.d_input = cuda.mem_alloc(input_size)
            self.d_output = cuda.mem_alloc(output_size)
        
        # 复制数据到设备
        cuda.memcpy_htod_async(self.d_input, input_data, self.stream)
        
        # 执行推理
        bindings = [int(self.d_input), int(self.d_output)]
        self.context.execute_async_v2(bindings, self.stream.handle, None)
        
        # 复制结果到主机
        output_data = np.empty((1000, 8), dtype=np.float32)
        cuda.memcpy_dtoh_async(output_data, self.d_output, self.stream)
        
        # 同步流
        self.stream.synchronize()
        
        # 过滤结果
        detections = []
        for detection in output_data:
            conf = detection[4]
            if conf < self.conf_threshold:
                continue
            class_id = int(detection[5])
            if class_id != 0:  # 只关注人
                continue
            detections.append(detection)
        
        logger.debug(f"TensorRT detection found {len(detections)} objects")
        return np.array(detections)
    
    def process_video(self, video_path, output_dir, skip_sec=0.5):
        logger.info(f"Processing video: {video_path}")
        
        # 检查取消请求
        if self.is_cancelled():
            logger.info("Processing cancelled")
            return []
        
        # 检查视频文件是否存在
        if not os.path.exists(video_path):
            logger.error(f"Video file not found: {video_path}")
            return []
        
        # 检查模型是否初始化
        if self.model is None:
            logger.error("Model not initialized. Cannot process video.")
            return []
        
        try:
            cap = cv2.VideoCapture(video_path)
            if not cap.isOpened():
                logger.error(f"Failed to open video: {video_path}")
                return []
            
            fps = cap.get(cv2.CAP_PROP_FPS)
            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            duration = total_frames / fps if fps > 0 else 0
            
            logger.info(f"Video info - Total frames: {total_frames}, FPS: {fps:.2f}, Duration: {duration:.2f}s")
            
            # 验证视频信息
            if fps <= 0 or total_frames <= 0:
                logger.error(f"Invalid video information - FPS: {fps}, Total frames: {total_frames}")
                cap.release()
                return []
            
            skip_frames = int(fps * skip_sec)
            if skip_frames < 1:
                skip_frames = 1
            
            logger.info(f"Processing every {skip_frames} frames (skip_sec: {skip_sec}s)")
            
            person_intervals = []
            has_person = False
            start_time = 0
            processed_frames = 0
            detected_frames = 0
            
            # 限制处理的帧数，用于测试
            max_frames = min(total_frames, 1000)
            logger.info(f"Will process up to {max_frames} frames")
            
            total_iterations = (max_frames // skip_frames) + 1
            
            for frame_idx in tqdm(range(0, max_frames, skip_frames), desc="Processing frames"):
                # 检查取消请求
                if self.is_cancelled():
                    logger.info("Processing cancelled during frame processing")
                    cap.release()
                    return []
                
                # 计算并记录进度
                iteration = frame_idx // skip_frames
                progress = (iteration / total_iterations) * 100
                if iteration % 10 == 0:  # 每10帧记录一次进度
                    logger.info(f"Processing progress: {progress:.1f}% (Frame {frame_idx}/{max_frames})")
                
                cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
                ret, frame = cap.read()
                if not ret:
                    logger.warning(f"Failed to read frame {frame_idx}")
                    break
                
                # 确保帧不为空
                if frame is None or frame.size == 0:
                    logger.warning(f"Empty frame at {frame_idx}")
                    continue
                
                current_time = frame_idx / fps
                logger.debug(f"Processing frame {frame_idx} at {current_time:.2f}s")
                
                detections = self.detect_persons(frame)
                processed_frames += 1
                
                person_detected = len(detections) > 0
                if person_detected:
                    detected_frames += 1
                    logger.info(f"Person detected at {current_time:.2f}s in frame {frame_idx}")
                
                if person_detected and not has_person:
                    has_person = True
                    start_time = current_time
                    logger.info(f"Person entered at {current_time:.2f}s")
                elif not person_detected and has_person:
                    has_person = False
                    person_intervals.append((start_time, current_time))
                    logger.info(f"Person left at {current_time:.2f}s, interval: ({start_time:.2f}, {current_time:.2f})")
            
            # 检查取消请求
            if self.is_cancelled():
                logger.info("Processing cancelled after frame processing")
                cap.release()
                return []
            
            if has_person:
                person_intervals.append((start_time, duration))
                logger.info(f"Person detected until end of video, interval: ({start_time:.2f}, {duration:.2f})")
            
            cap.release()
            
            logger.info(f"Processed {processed_frames} frames, detected persons in {detected_frames} frames")
            logger.info(f"Found {len(person_intervals)} person intervals")
            
            # 检查取消请求
            if self.is_cancelled():
                logger.info("Processing cancelled before interval merging")
                return []
            
            # 合并相邻的区间
            merged_intervals = self.merge_intervals(person_intervals)
            logger.info(f"Merged into {len(merged_intervals)} intervals")
            
            # 打印合并后的区间
            for i, (start, end) in enumerate(merged_intervals):
                logger.info(f"Interval {i+1}: {start:.2f}s - {end:.2f}s (duration: {end-start:.2f}s)")
            
            # 检查取消请求
            if self.is_cancelled():
                logger.info("Processing cancelled before segment extraction")
                return []
            
            # 提取有人的片段
            if merged_intervals:
                self.extract_segments(video_path, merged_intervals, output_dir)
            else:
                logger.info("No person segments to extract")
            
            return merged_intervals
        except Exception as e:
            logger.error(f"Error processing video: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return []
    
    def merge_intervals(self, intervals, gap=2):
        if not intervals:
            return []
        
        merged = [intervals[0]]
        for s, e in intervals[1:]:
            last_s, last_e = merged[-1]
            if s - last_e <= gap:
                merged[-1] = (last_s, max(last_e, e))
            else:
                merged.append((s, e))
        
        return merged
    
    def extract_segments(self, video_path, intervals, output_dir):
        Path(output_dir).mkdir(exist_ok=True)
        video_name = Path(video_path).stem
        
        logger.info(f"Extracting {len(intervals)} person segments to {output_dir}")
        
        for i, (start, end) in enumerate(intervals):
            # 检查取消请求
            if self.is_cancelled():
                logger.info("Extraction cancelled")
                return
            
            # 计算并记录进度
            progress = ((i + 1) / len(intervals)) * 100
            logger.info(f"Extraction progress: {progress:.1f}% (Segment {i+1}/{len(intervals)})")
            
            output_path = os.path.join(output_dir, f"{video_name}_person_{i:02d}.mp4")
            logger.info(f"Extracting segment {i+1}/{len(intervals)}: {start:.2f}s - {end:.2f}s")
            try:
                self.extract_segment(video_path, start, end, output_path)
                logger.info(f"Successfully extracted segment to {output_path}")
            except Exception as e:
                logger.error(f"Failed to extract segment: {e}")
    
    def extract_segment(self, video_path, start, end, output_path):
        # 计算持续时间
        duration = end - start
        if duration <= 0:
            logger.error(f"Invalid segment duration: {duration}")
            return
        
        # 构建正确的 FFmpeg 命令
        cmd = [
            "ffmpeg", "-y",
            "-ss", self.time_to_str(start),
            "-i", video_path,
            "-t", self.time_to_str(duration),
            "-c:v", "libx264",
            "-c:a", "copy",
            "-preset", "medium",
            "-hide_banner", "-loglevel", "error",
            output_path
        ]
        
        logger.debug(f"Executing FFmpeg command: {' '.join(cmd)}")
        
        try:
            logger.debug(f"Executing FFmpeg command: {' '.join(cmd)}")
            result = subprocess.run(cmd, check=True, capture_output=True, text=True)
            logger.debug(f"FFmpeg output: {result.stdout}")
            logger.info(f"Successfully extracted segment: {output_path}")
        except subprocess.CalledProcessError as e:
            logger.error(f"FFmpeg failed with error: {e.stderr}")
            # 尝试使用更简单的命令格式
            simple_cmd = [
                "ffmpeg", "-y",
                "-ss", str(start),
                "-i", video_path,
                "-t", str(duration),
                "-c:v", "libx264",
                "-c:a", "aac",
                "-preset", "medium",
                "-hide_banner", "-loglevel", "error",
                output_path
            ]
            logger.debug(f"Retrying with simple command: {' '.join(simple_cmd)}")
            try:
                result = subprocess.run(simple_cmd, check=True, capture_output=True, text=True)
                logger.debug(f"FFmpeg output (simple): {result.stdout}")
                logger.info(f"Successfully extracted segment with simple command: {output_path}")
            except subprocess.CalledProcessError as e2:
                logger.error(f"FFmpeg failed again: {e2.stderr}")
                raise
        except Exception as e:
            logger.error(f"Error extracting segment: {e}")
            import traceback
            logger.error(traceback.format_exc())
            raise
    
    def time_to_str(self, seconds):
        """将秒数转换为 FFmpeg 时间格式"""
        if seconds < 0:
            return "00:00:00.000"
        
        ms = int(seconds * 1000)
        s = ms // 1000
        m, s = divmod(s, 60)
        h, m = divmod(m, 60)
        return f"{h:02d}:{m:02d}:{s:02d}.{ms%1000:03d}"

if __name__ == "__main__":
    detector = PersonDetector()
    video_path = "test_video.mp4"
    output_dir = "output_segments"
    
    if os.path.exists(video_path):
        intervals = detector.process_video(video_path, output_dir)
        logger.info(f"Extracted {len(intervals)} person segments")
    else:
        logger.error(f"Test video not found: {video_path}")
