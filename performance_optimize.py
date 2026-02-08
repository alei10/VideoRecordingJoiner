#!/usr/bin/env python3
"""性能优化脚本，分析和优化Video Recording Joiner的性能"""

import os
import sys
import time
import json
from pathlib import Path
import torch

# 添加上级目录到路径
sys.path.append(str(Path(__file__).parent))

def benchmark_scanner():
    """基准测试视频扫描器性能"""
    print("=== 测试视频扫描器性能 ===")
    try:
        from src.scanner.src.lib import scan_directory
        
        # 使用当前目录作为测试目录
        test_dir = str(Path(__file__).parent)
        
        # 多次运行取平均值
        times = []
        for i in range(3):
            start_time = time.time()
            videos = scan_directory(test_dir)
            elapsed = time.time() - start_time
            times.append(elapsed)
            print(f"第{i+1}次: {elapsed:.3f}秒, 找到 {len(videos)} 个视频")
        
        avg_time = sum(times) / len(times)
        print(f"平均时间: {avg_time:.3f}秒")
        
        return avg_time
    except Exception as e:
        print(f"测试失败: {e}")
        return float('inf')

def benchmark_merger():
    """基准测试视频合并器性能"""
    print("\n=== 测试视频合并器性能 ===")
    try:
        from src.merger.src.lib import merge_videos
        
        # 创建测试视频列表（使用实际视频文件）
        test_videos = []
        for file in os.listdir(str(Path(__file__).parent)):
            if file.endswith('.mp4'):
                test_videos.append(os.path.join(str(Path(__file__).parent), file))
                if len(test_videos) >= 2:
                    break
        
        if len(test_videos) < 2:
            print("测试跳过：需要至少2个MP4视频文件")
            return float('inf')
        
        output_path = os.path.join(str(Path(__file__).parent), "benchmark_merge_output.mp4")
        
        # 测试CPU合并
        start_time = time.time()
        result_cpu = merge_videos(test_videos, output_path + "_cpu.mp4", use_hardware_accel=False)
        cpu_time = time.time() - start_time
        print(f"CPU合并: {cpu_time:.3f}秒, 成功: {result_cpu.success}")
        
        # 测试GPU合并
        start_time = time.time()
        result_gpu = merge_videos(test_videos, output_path + "_gpu.mp4", use_hardware_accel=True)
        gpu_time = time.time() - start_time
        print(f"GPU合并: {gpu_time:.3f}秒, 成功: {result_gpu.success}")
        
        if cpu_time > 0 and gpu_time > 0:
            speedup = cpu_time / gpu_time
            print(f"GPU加速比: {speedup:.2f}x")
        
        return gpu_time
    except Exception as e:
        print(f"测试失败: {e}")
        return float('inf')

def benchmark_detector():
    """基准测试人体检测器性能"""
    print("\n=== 测试人体检测器性能 ===")
    try:
        from src.detector.person_detector import PersonDetector
        
        # 查找测试视频
        test_video = None
        for file in os.listdir(str(Path(__file__).parent)):
            if file.endswith('.mp4'):
                test_video = os.path.join(str(Path(__file__).parent), file)
                break
        
        if not test_video:
            print("测试跳过：需要至少1个MP4视频文件")
            return float('inf')
        
        # 创建输出目录
        output_dir = os.path.join(str(Path(__file__).parent), "benchmark_detector_output")
        os.makedirs(output_dir, exist_ok=True)
        
        # 测试CPU检测
        print("测试CPU检测...")
        detector_cpu = PersonDetector(use_tensorrt=False)
        start_time = time.time()
        intervals_cpu = detector_cpu.process_video(test_video, output_dir + "_cpu", skip_sec=1.0)
        cpu_time = time.time() - start_time
        print(f"CPU检测: {cpu_time:.3f}秒, 找到 {len(intervals_cpu)} 个片段")
        
        # 测试GPU检测
        print("测试GPU检测...")
        detector_gpu = PersonDetector(use_tensorrt=True)
        start_time = time.time()
        intervals_gpu = detector_gpu.process_video(test_video, output_dir + "_gpu", skip_sec=1.0)
        gpu_time = time.time() - start_time
        print(f"GPU检测: {gpu_time:.3f}秒, 找到 {len(intervals_gpu)} 个片段")
        
        if cpu_time > 0 and gpu_time > 0:
            speedup = cpu_time / gpu_time
            print(f"GPU加速比: {speedup:.2f}x")
        
        return gpu_time
    except Exception as e:
        print(f"测试失败: {e}")
        return float('inf')

def optimize_tensorrt_model():
    """优化TensorRT模型"""
    print("\n=== 优化TensorRT模型 ===")
    try:
        from src.server.nvidia_accelerator import nvidia_accelerator
        
        if not nvidia_accelerator.tensorrt_available:
            print("TensorRT不可用，跳过优化")
            return False
        
        # 下载YOLOv8模型（如果不存在）
        model_path = os.path.join(str(Path(__file__).parent), "yolov8n.pt")
        if not os.path.exists(model_path):
            print("下载YOLOv8n模型...")
            import requests
            url = "https://github.com/ultralytics/assets/releases/download/v8.1.0/yolov8n.pt"
            response = requests.get(url)
            with open(model_path, 'wb') as f:
                f.write(response.content)
            print("模型下载完成")
        
        # 优化模型
        output_path = os.path.join(str(Path(__file__).parent), "yolov8n.engine")
        optimized_path = nvidia_accelerator.optimize_tensorrt_model(model_path, output_path)
        print(f"模型优化完成: {optimized_path}")
        
        return True
    except Exception as e:
        print(f"优化失败: {e}")
        return False

def analyze_memory_usage():
    """分析内存使用情况"""
    print("\n=== 分析内存使用情况 ===")
    try:
        if torch.cuda.is_available():
            print("CUDA内存使用:")
            print(f"  已分配: {torch.cuda.memory_allocated(0) / 1024**2:.2f} MB")
            print(f"  已保留: {torch.cuda.memory_reserved(0) / 1024**2:.2f} MB")
            print(f"  总内存: {torch.cuda.get_device_properties(0).total_memory / 1024**2:.2f} MB")
        else:
            print("CUDA不可用")
        
        # 分析系统内存
        import psutil
        process = psutil.Process()
        mem_info = process.memory_info()
        print("系统内存使用:")
        print(f"  物理内存: {mem_info.rss / 1024**2:.2f} MB")
        print(f"  虚拟内存: {mem_info.vms / 1024**2:.2f} MB")
        
        return True
    except Exception as e:
        print(f"分析失败: {e}")
        return False

def main():
    """运行性能测试和优化"""
    print("Video Recording Joiner 性能优化工具")
    print("=" * 50)
    
    # 运行基准测试
    scanner_time = benchmark_scanner()
    merger_time = benchmark_merger()
    detector_time = benchmark_detector()
    
    # 优化模型
    optimize_tensorrt_model()
    
    # 分析内存使用
    analyze_memory_usage()
    
    print("\n=== 性能测试总结 ===")
    print(f"视频扫描器: {scanner_time:.3f}秒")
    print(f"视频合并器 (GPU): {merger_time:.3f}秒")
    print(f"人体检测器 (GPU): {detector_time:.3f}秒")
    
    print("\n性能优化建议:")
    print("1. 确保NVIDIA驱动程序和CUDA版本兼容")
    print("2. 使用TensorRT优化的模型以获得最佳推理性能")
    print("3. 对于大视频，考虑增加检测间隔以提高处理速度")
    print("4. 确保系统有足够的内存和存储空间")
    print("5. 对于批量处理，考虑使用多线程或异步处理")

if __name__ == "__main__":
    main()
