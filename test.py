#!/usr/bin/env python3
"""测试脚本，验证Video Recording Joiner的各个功能模块"""

import os
import sys
import json
from pathlib import Path

# 添加上级目录到路径
sys.path.append(str(Path(__file__).parent))

def test_scanner():
    """测试视频扫描器"""
    print("=== 测试视频扫描器 ===")
    try:
        from src.scanner.src.lib import scan_directory, group_videos_by_day
        
        # 使用当前目录作为测试目录
        test_dir = str(Path(__file__).parent)
        videos = scan_directory(test_dir)
        print(f"找到 {len(videos)} 个视频文件")
        
        # 测试分组功能
        groups = group_videos_by_day(videos)
        print(f"按日分组: {len(groups)} 组")
        
        return True
    except Exception as e:
        print(f"测试失败: {e}")
        return False

def test_merger():
    """测试视频合并器"""
    print("\n=== 测试视频合并器 ===")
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
            return True
        
        output_path = os.path.join(str(Path(__file__).parent), "test_merge_output.mp4")
        result = merge_videos(test_videos, output_path, use_hardware_accel=True)
        print(f"合并结果: {result.success}")
        print(f"消息: {result.message}")
        print(f"耗时: {result.duration:.2f}秒")
        
        return result.success
    except Exception as e:
        print(f"测试失败: {e}")
        return False

def test_detector():
    """测试人体检测器"""
    print("\n=== 测试人体检测器 ===")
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
            return True
        
        # 初始化检测器
        detector = PersonDetector(use_tensorrt=True)
        
        # 创建输出目录
        output_dir = os.path.join(str(Path(__file__).parent), "test_detector_output")
        os.makedirs(output_dir, exist_ok=True)
        
        # 处理视频
        intervals = detector.process_video(test_video, output_dir, skip_sec=1.0)
        print(f"检测到 {len(intervals)} 个有人的片段")
        
        return True
    except Exception as e:
        print(f"测试失败: {e}")
        return False

def test_nvidia_accelerator():
    """测试NVIDIA加速器"""
    print("\n=== 测试NVIDIA加速器 ===")
    try:
        from src.server.nvidia_accelerator import nvidia_accelerator
        
        gpu_info = nvidia_accelerator.get_gpu_info()
        print(f"GPU可用: {gpu_info.get('available', False)}")
        if gpu_info.get('available', False):
            print(f"GPU名称: {gpu_info.get('name')}")
            print(f"CUDA版本: {gpu_info.get('cuda_version')}")
            print(f"TensorRT可用: {gpu_info.get('tensorrt_available')}")
            print(f"TensorRT版本: {gpu_info.get('tensorrt_version')}")
        
        return True
    except Exception as e:
        print(f"测试失败: {e}")
        return False

def test_backend_api():
    """测试后端API"""
    print("\n=== 测试后端API ===")
    try:
        import requests
        
        # 启动后端服务（如果未启动）
        # 这里假设后端服务已经在运行
        base_url = "http://localhost:8000/api"
        
        # 测试健康检查
        response = requests.get(f"{base_url}/health")
        print(f"健康检查: {response.status_code} - {response.json()}")
        
        # 测试GPU信息
        response = requests.get(f"{base_url}/gpu-info")
        print(f"GPU信息: {response.status_code} - {response.json()}")
        
        return True
    except Exception as e:
        print(f"测试失败: {e}")
        return False

def main():
    """运行所有测试"""
    tests = [
        test_scanner,
        test_merger,
        test_detector,
        test_nvidia_accelerator,
        test_backend_api
    ]
    
    passed = 0
    total = len(tests)
    
    for test in tests:
        if test():
            passed += 1
    
    print(f"\n=== 测试结果 ===")
    print(f"通过: {passed}/{total}")
    print(f"成功率: {passed/total*100:.1f}%")
    
    if passed == total:
        print("所有测试通过！")
    else:
        print("部分测试失败，请检查错误信息。")

if __name__ == "__main__":
    main()
