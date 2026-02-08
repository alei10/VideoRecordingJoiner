import torch
import os

# 尝试导入pycuda和tensorrt，添加备用方案
try:
    import pycuda.driver as cuda
    import pycuda.autoinit
    import tensorrt as trt
    PYCUDA_AVAILABLE = True
    TENSORRT_AVAILABLE = True
except ImportError:
    PYCUDA_AVAILABLE = False
    TENSORRT_AVAILABLE = False
    cuda = None
    trt = None

class NvidiaAccelerator:
    def __init__(self):
        self.gpu_available = False
        self.gpu_name = ""
        self.cuda_available = False
        self.cuda_version = ""
        self.tensorrt_available = False
        self.tensorrt_version = ""
        self.initialize()
    
    def initialize(self):
        # 检查CUDA是否可用
        self.cuda_available = torch.cuda.is_available()
        if self.cuda_available:
            self.cuda_version = torch.version.cuda
            self.gpu_available = True
            self.gpu_name = torch.cuda.get_device_name(0)
        
        # 检查TensorRT是否可用
        if TENSORRT_AVAILABLE and trt:
            try:
                self.tensorrt_available = True
                self.tensorrt_version = trt.__version__
            except Exception:
                self.tensorrt_available = False
        else:
            self.tensorrt_available = False
    
    def get_gpu_info(self):
        if not self.gpu_available:
            return {"available": False}
        
        return {
            "available": True,
            "name": self.gpu_name,
            "cuda_available": self.cuda_available,
            "cuda_version": self.cuda_version,
            "tensorrt_available": self.tensorrt_available,
            "tensorrt_version": self.tensorrt_version,
            "memory_total": torch.cuda.get_device_properties(0).total_memory,
            "memory_used": torch.cuda.memory_allocated(0),
            "memory_free": torch.cuda.memory_reserved(0) - torch.cuda.memory_allocated(0)
        }
    
    def optimize_tensorrt_model(self, model_path, output_path):
        """优化模型为TensorRT引擎"""
        if not self.tensorrt_available:
            raise Exception("TensorRT is not available")
        
        from ultralytics import YOLO
        
        model = YOLO(model_path)
        model.export(format='engine', device=0)
        
        # 移动生成的引擎文件到指定位置
        generated_engine = model_path.replace('.pt', '.engine')
        if os.path.exists(generated_engine):
            os.rename(generated_engine, output_path)
        
        return output_path
    
    def get_ffmpeg_hwaccel_options(self):
        """获取ffmpeg硬件加速选项"""
        if not self.gpu_available:
            return []
        
        return [
            "-c:v", "h264_nvenc",
            "-preset", "medium",
            "-gpu", "0"
        ]
    
    def get_cuda_stream(self):
        """获取CUDA流"""
        if not self.cuda_available or not PYCUDA_AVAILABLE or not cuda:
            return None
        
        return cuda.Stream()
    
    def allocate_cuda_memory(self, size):
        """分配CUDA内存"""
        if not self.cuda_available or not PYCUDA_AVAILABLE or not cuda:
            return None
        
        return cuda.mem_alloc(size)
    
    def copy_to_device(self, host_data, device_memory, stream=None):
        """将数据从主机复制到设备"""
        if not self.cuda_available or not PYCUDA_AVAILABLE or not cuda:
            return False
        
        if stream:
            cuda.memcpy_htod_async(device_memory, host_data, stream)
        else:
            cuda.memcpy_htod(device_memory, host_data)
        
        return True
    
    def copy_to_host(self, device_memory, host_data, stream=None):
        """将数据从设备复制到主机"""
        if not self.cuda_available or not PYCUDA_AVAILABLE or not cuda:
            return False
        
        if stream:
            cuda.memcpy_dtoh_async(host_data, device_memory, stream)
        else:
            cuda.memcpy_dtoh(host_data, device_memory)
        
        return True

# 全局NVIDIA加速器实例
nvidia_accelerator = NvidiaAccelerator()
