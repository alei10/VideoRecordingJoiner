import os
import sys
import logging
import traceback
from datetime import datetime
from pathlib import Path

class Logger:
    def __init__(self, name="video-recording-joiner"):
        self.name = name
        self.logger = self._setup_logger()
        
    def _setup_logger(self):
        """设置日志记录器"""
        # 创建日志目录
        log_dir = Path(__file__).parent.parent.parent / "logs"
        log_dir.mkdir(exist_ok=True)
        
        # 创建日志文件
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        log_file = log_dir / f"{self.name}_{timestamp}.log"
        
        # 创建日志记录器
        logger = logging.getLogger(self.name)
        logger.setLevel(logging.DEBUG)
        
        # 清除已有的处理器
        for handler in logger.handlers:
            logger.removeHandler(handler)
        
        # 创建文件处理器
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setLevel(logging.DEBUG)
        
        # 创建控制台处理器
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        
        # 设置日志格式
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        file_handler.setFormatter(formatter)
        console_handler.setFormatter(formatter)
        
        # 添加处理器
        logger.addHandler(file_handler)
        logger.addHandler(console_handler)
        
        # 记录启动信息
        logger.info(f"=== Video Recording Joiner 启动 ===")
        logger.info(f"日志文件: {log_file}")
        logger.info(f"Python版本: {sys.version}")
        logger.info(f"操作系统: {sys.platform}")
        
        return logger
    
    def debug(self, message):
        """记录调试信息"""
        self.logger.debug(message)
    
    def info(self, message):
        """记录信息"""
        self.logger.info(message)
    
    def warning(self, message):
        """记录警告信息"""
        self.logger.warning(message)
    
    def error(self, message):
        """记录错误信息"""
        self.logger.error(message)
    
    def critical(self, message):
        """记录严重错误信息"""
        self.logger.critical(message)
    
    def exception(self, message):
        """记录异常信息"""
        self.logger.exception(message)
    
    def log_operation(self, operation, details=None):
        """记录用户操作"""
        if details:
            self.logger.info(f"操作: {operation}, 详情: {details}")
        else:
            self.logger.info(f"操作: {operation}")
    
    def log_error(self, error_type, error_message, traceback_info=None):
        """记录错误信息"""
        self.logger.error(f"错误类型: {error_type}, 错误信息: {error_message}")
        if traceback_info:
            self.logger.error(f"堆栈信息: {traceback_info}")
    
    def get_latest_logs(self, days=7):
        """获取最近几天的日志文件"""
        log_dir = Path(__file__).parent.parent.parent / "logs"
        if not log_dir.exists():
            return []
        
        logs = []
        for file in log_dir.glob("*.log"):
            logs.append(str(file))
        
        # 按修改时间排序
        logs.sort(key=lambda x: os.path.getmtime(x), reverse=True)
        
        return logs[:10]  # 返回最近10个日志文件

# 创建全局日志记录器实例
logger = Logger()
