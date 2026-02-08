#!/usr/bin/env python3
"""Video Recording Joiner 启动脚本"""

import os
import sys
import subprocess
import time
import threading
from pathlib import Path

def check_dependencies():
    """检查依赖项"""
    print("=================================")
    print("Video Recording Joiner 启动脚本")
    print("=================================")
    
    # 检查Python
    try:
        result = subprocess.run([sys.executable, "--version"], capture_output=True, text=True)
        print(f"Python: {result.stdout.strip()}")
    except Exception as e:
        print(f"错误: Python未安装 - {e}")
        return False
    
    # 检查Node.js
    try:
        result = subprocess.run(["node", "--version"], capture_output=True, text=True)
        print(f"Node.js: {result.stdout.strip()}")
    except Exception as e:
        print(f"错误: Node.js未安装 - {e}")
        return False
    
    # 检查FFmpeg
    try:
        result = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True)
        print("FFmpeg: 已安装")
    except Exception as e:
        print("警告: FFmpeg未安装，某些功能可能无法使用")
    
    return True

def start_backend():
    """启动后端服务"""
    print("\n启动后端服务...")
    backend_dir = Path(__file__).parent / "src" / "server"
    
    if not backend_dir.exists():
        print(f"错误: 后端服务目录不存在 - {backend_dir}")
        return None
    
    # 启动后端服务
    cmd = [sys.executable, "main.py"]
    process = subprocess.Popen(cmd, cwd=backend_dir, shell=True)
    print(f"后端服务已启动，PID: {process.pid}")
    
    # 等待服务启动
    time.sleep(3)
    
    return process

def start_frontend():
    """启动前端界面"""
    print("\n启动前端界面...")
    frontend_dir = Path(__file__).parent / "src" / "ui"
    
    if not frontend_dir.exists():
        print(f"错误: 前端界面目录不存在 - {frontend_dir}")
        return None
    
    # 启动前端界面
    cmd = ["npm", "start"]
    process = subprocess.Popen(cmd, cwd=frontend_dir, shell=True)
    print(f"前端界面已启动，PID: {process.pid}")
    
    return process

def main():
    """主函数"""
    # 检查依赖
    if not check_dependencies():
        input("按回车键退出...")
        return
    
    # 启动后端服务
    backend_process = start_backend()
    if not backend_process:
        input("按回车键退出...")
        return
    
    # 启动前端界面
    frontend_process = start_frontend()
    if not frontend_process:
        backend_process.terminate()
        input("按回车键退出...")
        return
    
    print("\n=================================")
    print("启动完成！")
    print("=================================")
    print("应用程序已启动，您可以开始使用Video Recording Joiner了。")
    print("\n注意：")
    print("1. 后端服务运行在 http://localhost:8000")
    print("2. 前端界面将在新窗口中打开")
    print("3. 关闭此窗口会同时关闭后端服务和前端界面")
    print("\n按回车键退出...")
    
    # 等待用户输入
    input()
    
    # 关闭进程
    print("\n关闭应用程序...")
    if frontend_process:
        frontend_process.terminate()
    if backend_process:
        backend_process.terminate()
    
    print("应用程序已关闭。")

if __name__ == "__main__":
    main()
