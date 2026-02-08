# Video Recording Joiner

一个高效的监控视频合并和人体检测工具，支持NVIDIA硬件加速，专为Windows 11系统设计。

## 功能特性

- 📹 **视频合并**：自动按日或按月合并监控视频
- 🔍 **人体检测**：使用YOLOv8和TensorRT加速提取有人的片段
- ⚡ **NVIDIA硬件加速**：利用GPU提高视频处理和推理速度
- 🎨 **现代Web界面**：基于Electron的响应式UI
- 📁 **智能目录管理**：支持自定义输入和输出目录
- 🎯 **高精度检测**：可调整的置信度阈值和检测间隔
- 🔄 **自动处理**：支持音频不兼容问题的自动处理
- 📊 **实时进度**：详细的处理状态和日志输出

## 技术架构

### 核心技术栈
- **前端**：Electron + HTML5 + CSS3 + JavaScript
- **后端**：Python 3.8+ + FastAPI
- **视频处理**：FFmpeg（支持NVIDIA硬件加速）
- **人体检测**：YOLOv8 + TensorRT
- **硬件加速**：CUDA + NVIDIA Video Codec SDK
- **文件扫描**：Rust（高性能并行扫描）

### 项目结构

```
VideoRecordingJoiner/
├── src/
│   ├── scanner/        # Rust实现的视频扫描器
│   ├── merger/         # 视频合并核心
│   ├── detector/       # 人体检测模块（TensorRT优化）
│   ├── server/         # FastAPI后端服务
│   └── ui/             # Electron前端界面
├── models/             # 模型文件
├── config/             # 配置文件
├── scripts/            # 构建和部署脚本
├── test.py             # 测试脚本
├── performance_optimize.py # 性能优化脚本
└── README.md           # 项目文档
```

## 系统要求

### 硬件要求
- **CPU**：Intel Core i5或更高
- **内存**：8GB或以上
- **存储**：至少10GB可用空间
- **GPU**：NVIDIA GeForce GTX 1050或更高（推荐，用于硬件加速）
- **CUDA兼容**：支持CUDA 11.0或更高版本

### 软件要求
- **操作系统**：Windows 11 64位
- **Python**：3.8或更高版本
- **Node.js**：16.0或更高版本（用于Electron）
- **FFmpeg**：已安装并添加到系统PATH
- **Rust**：用于编译扫描器模块
- **NVIDIA驱动**：最新版本的NVIDIA驱动程序

## 安装步骤

### 1. 克隆项目

```bash
git clone <repository-url>
cd VideoRecordingJoiner
```

### 2. 安装依赖

#### 后端依赖

```bash
# 安装Python依赖
cd src/server
pip install -r requirements.txt

# 安装检测器依赖
cd ../detector
pip install -r requirements.txt
```

#### 前端依赖

```bash
# 安装Node.js依赖
cd ../ui
npm install
```

#### 编译Rust扫描器

```bash
# 编译Rust扫描器
cd ../scanner
cargo build --release
```

### 3. 配置环境

1. **确保FFmpeg已安装**：
   - 下载FFmpeg并添加到系统PATH
   - 或将FFmpeg可执行文件放在项目根目录

2. **确保NVIDIA驱动已更新**：
   - 安装最新的NVIDIA驱动程序
   - 确保CUDA和TensorRT已正确安装

## 使用方法

### 方法1：使用Electron前端

1. **启动后端服务**：
   ```bash
   cd src/server
   python main.py
   ```

2. **启动前端界面**：
   ```bash
   cd ../ui
   npm start
   ```

3. **使用界面**：
   - 选择输入目录（包含监控视频）
   - 选择输出目录（保存合并结果）
   - 设置合并选项（按日/按月，输出格式等）
   - 启用或禁用人体检测
   - 点击"开始合并"按钮
   - 查看处理状态和日志

### 方法2：使用命令行工具

```bash
# 运行测试脚本
python test.py

# 运行性能优化脚本
python performance_optimize.py
```

## API接口

### 后端服务提供以下API端点：

- `GET /api/health` - 健康检查
- `GET /api/gpu-info` - 获取GPU信息
- `POST /api/scan` - 扫描视频目录
- `POST /api/merge` - 合并视频
- `POST /api/detect-persons` - 检测人体并提取片段
- `POST /api/tasks` - 创建异步任务
- `GET /api/tasks/{task_id}` - 获取任务状态

## 性能优化

### 推荐配置

1. **启用NVIDIA硬件加速**：
   - 在界面中勾选"使用NVIDIA硬件加速"
   - 确保GPU驱动和CUDA版本兼容

2. **优化TensorRT模型**：
   - 首次运行时会自动优化YOLOv8模型
   - 优化后的模型会保存在项目根目录

3. **调整检测参数**：
   - 对于长视频，增加检测间隔（如0.5秒）
   - 根据场景调整置信度阈值（如0.4-0.6）

4. **系统优化**：
   - 关闭不必要的后台应用
   - 确保系统有足够的内存
   - 使用SSD存储以提高I/O性能

## 常见问题

### Q: 视频合并失败怎么办？

**A:** 检查以下几点：
- 确保FFmpeg已正确安装
- 确保输入目录包含有效的视频文件
- 确保输出目录有写入权限
- 检查视频文件格式是否支持

### Q: 人体检测速度很慢怎么办？

**A:** 尝试以下优化：
- 启用TensorRT加速
- 增加检测间隔（如从0.5秒增加到1秒）
- 使用更轻量级的YOLOv8n模型
- 确保GPU驱动和CUDA版本兼容

### Q: NVIDIA硬件加速不可用怎么办？

**A:** 检查以下几点：
- 确保系统有NVIDIA GPU
- 安装最新的NVIDIA驱动程序
- 确保CUDA和TensorRT已正确安装
- 在设备管理器中确认GPU正常工作

## 故障排除

1. **运行测试脚本**：
   ```bash
   python test.py
   ```

2. **检查GPU信息**：
   ```bash
   python -c "from src.server.nvidia_accelerator import nvidia_accelerator; print(nvidia_accelerator.get_gpu_info())"
   ```

3. **查看日志输出**：
   - 前端界面的日志面板
   - 后端服务的控制台输出

## 开发指南

### 前端开发

```bash
cd src/ui
npm run dev  # 启动开发模式
```

### 后端开发

```bash
cd src/server
uvicorn main:app --reload  # 启动开发服务器
```

### 构建应用

```bash
# 构建Electron应用
cd src/ui
npm run build
```

## 许可证

MIT License

## 致谢

- [YOLOv8](https://github.com/ultralytics/ultralytics) - 高性能目标检测模型
- [FFmpeg](https://ffmpeg.org/) - 强大的视频处理工具
- [Electron](https://www.electronjs.org/) - 跨平台桌面应用框架
- [FastAPI](https://fastapi.tiangolo.com/) - 现代Python Web框架
- [TensorRT](https://developer.nvidia.com/tensorrt) - NVIDIA推理优化库

## 联系方式

如有问题或建议，请通过以下方式联系：

- 项目地址：<repository-url>
- 电子邮件：<your-email>

---

**享受高效的视频处理体验！** 🎉
