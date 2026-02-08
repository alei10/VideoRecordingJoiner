import cv2
import numpy as np
import torch
import os
from pathlib import Path
from ultralytics import YOLO
from tqdm import tqdm
import tensorrt as trt
import pycuda.driver as cuda
import pycuda.autoinit

class PersonDetector:
    def __init__(self, model_path='yolov8n.pt', use_tensorrt=True, conf_threshold=0.4):
        self.conf_threshold = conf_threshold
        self.use_tensorrt = use_tensorrt
        self.model = self.load_model(model_path)
        
    def load_model(self, model_path):
        if self.use_tensorrt and torch.cuda.is_available():
            return self.load_tensorrt_model(model_path)
        else:
            model = YOLO(model_path)
            if torch.cuda.is_available():
                model.to('cuda')
            return model
    
    def load_tensorrt_model(self, model_path):
        trt_model_path = model_path.replace('.pt', '.engine')
        
        if not os.path.exists(trt_model_path):
            print(f"TensorRT engine not found at {trt_model_path}. Converting...")
            self.convert_to_tensorrt(model_path, trt_model_path)
        
        logger = trt.Logger(trt.Logger.WARNING)
        runtime = trt.Runtime(logger)
        
        with open(trt_model_path, "rb") as f:
            engine = runtime.deserialize_cuda_engine(f.read())
        
        return engine
    
    def convert_to_tensorrt(self, model_path, output_path):
        model = YOLO(model_path)
        model.export(format='engine', device=0)
        os.rename(model_path.replace('.pt', '.engine'), output_path)
    
    def detect_persons(self, frame):
        if self.use_tensorrt and isinstance(self.model, trt.ICudaEngine):
            return self.detect_with_tensorrt(frame)
        else:
            results = self.model(frame, conf=self.conf_threshold, classes=[0])
            return results[0].boxes.data.cpu().numpy()
    
    def detect_with_tensorrt(self, frame):
        engine = self.model
        context = engine.create_execution_context()
        
        # 预处理图像
        input_shape = (640, 640)
        resized = cv2.resize(frame, input_shape)
        normalized = resized / 255.0
        transposed = np.transpose(normalized, (2, 0, 1))
        input_data = np.expand_dims(transposed, axis=0).astype(np.float32)
        
        # 分配CUDA内存
        input_size = input_data.nbytes
        output_size = 1000 * 8  # 假设最多1000个检测结果，每个结果8个浮点数
        
        d_input = cuda.mem_alloc(input_size)
        d_output = cuda.mem_alloc(output_size)
        
        # 创建流
        stream = cuda.Stream()
        
        # 复制数据到设备
        cuda.memcpy_htod_async(d_input, input_data, stream)
        
        # 执行推理
        bindings = [int(d_input), int(d_output)]
        context.execute_async_v2(bindings, stream.handle, None)
        
        # 复制结果到主机
        output_data = np.empty((1000, 8), dtype=np.float32)
        cuda.memcpy_dtoh_async(output_data, d_output, stream)
        
        # 同步流
        stream.synchronize()
        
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
        
        return np.array(detections)
    
    def process_video(self, video_path, output_dir, skip_sec=0.5):
        cap = cv2.VideoCapture(video_path)
        fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        duration = total_frames / fps
        
        skip_frames = int(fps * skip_sec)
        person_intervals = []
        has_person = False
        start_time = 0
        
        print(f"Processing video: {video_path}")
        print(f"Total frames: {total_frames}, FPS: {fps}, Duration: {duration:.2f}s")
        
        for frame_idx in tqdm(range(0, total_frames, skip_frames)):
            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
            ret, frame = cap.read()
            if not ret:
                break
            
            current_time = frame_idx / fps
            detections = self.detect_persons(frame)
            
            person_detected = len(detections) > 0
            
            if person_detected and not has_person:
                has_person = True
                start_time = current_time
            elif not person_detected and has_person:
                has_person = False
                person_intervals.append((start_time, current_time))
        
        if has_person:
            person_intervals.append((start_time, duration))
        
        cap.release()
        
        # 合并相邻的区间
        merged_intervals = self.merge_intervals(person_intervals)
        
        # 提取有人的片段
        self.extract_segments(video_path, merged_intervals, output_dir)
        
        return merged_intervals
    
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
        
        for i, (start, end) in enumerate(intervals):
            output_path = os.path.join(output_dir, f"{video_name}_person_{i:02d}.mp4")
            self.extract_segment(video_path, start, end, output_path)
    
    def extract_segment(self, video_path, start, end, output_path):
        cmd = [
            "ffmpeg", "-y",
            "-ss", self.time_to_str(start),
            "-i", video_path,
            "-to", self.time_to_str(end - start),
            "-c:v", "h264_nvenc",
            "-c:a", "copy",
            "-preset", "medium",
            "-hide_banner", "-loglevel", "error",
            output_path
        ]
        
        try:
            import subprocess
            subprocess.run(cmd, check=True, capture_output=True)
        except Exception as e:
            print(f"Error extracting segment: {e}")
    
    def time_to_str(self, seconds):
        ms = int(seconds * 1000)
        s = ms // 1000
        m, s = divmod(s, 60)
        h, m = divmod(m, 60)
        return f"{h:02d}:{m:02d}:{s:02d}.{ms%1000:03d}"

if __name__ == "__main__":
    detector = PersonDetector()
    video_path = "test_video.mp4"
    output_dir = "output_segments"
    detector.process_video(video_path, output_dir)
