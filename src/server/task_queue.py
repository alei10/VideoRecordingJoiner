import asyncio
import uuid
from typing import Dict, Any, Optional

class Task:
    def __init__(self, task_id: str, task_type: str, params: Dict[str, Any]):
        self.task_id = task_id
        self.task_type = task_type
        self.params = params
        self.status = "pending"
        self.progress = 0.0
        self.result = None
        self.error = None

class TaskQueue:
    def __init__(self):
        self.tasks: Dict[str, Task] = {}
        self.task_queue = asyncio.Queue()
        self.running = False
        self.worker_task = None
    
    async def start(self):
        self.running = True
        self.worker_task = asyncio.create_task(self.worker())
    
    async def stop(self):
        self.running = False
        if self.worker_task:
            await self.worker_task
    
    async def add_task(self, task_type: str, params: Dict[str, Any]) -> str:
        task_id = str(uuid.uuid4())
        task = Task(task_id, task_type, params)
        self.tasks[task_id] = task
        await self.task_queue.put(task)
        return task_id
    
    async def worker(self):
        while self.running:
            try:
                task = await asyncio.wait_for(self.task_queue.get(), timeout=1.0)
                await self.process_task(task)
                self.task_queue.task_done()
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                print(f"Worker error: {e}")
    
    async def process_task(self, task: Task):
        try:
            task.status = "running"
            task.progress = 0.0
            
            if task.task_type == "scan":
                await self.process_scan_task(task)
            elif task.task_type == "merge":
                await self.process_merge_task(task)
            elif task.task_type == "detect_persons":
                await self.process_detect_persons_task(task)
            
            task.status = "completed"
            task.progress = 100.0
        except Exception as e:
            task.status = "failed"
            task.error = str(e)
    
    async def process_scan_task(self, task: Task):
        from main import scan_directory_api
        from pydantic import BaseModel
        
        class ScanRequest(BaseModel):
            directory: str
        
        request = ScanRequest(directory=task.params["directory"])
        result = await scan_directory_api(request)
        task.result = result
    
    async def process_merge_task(self, task: Task):
        from main import merge_videos_api
        from pydantic import BaseModel
        
        class MergeRequest(BaseModel):
            input_dir: str
            output_dir: str
            merge_mode: str = "day"
            output_format: str = "mp4"
            filename_format: str = "yyyy-MM-dd"
            use_hardware_accel: bool = True
        
        request = MergeRequest(**task.params)
        result = await merge_videos_api(request, None)
        task.result = result
    
    async def process_detect_persons_task(self, task: Task):
        from main import detect_persons_api
        from pydantic import BaseModel
        
        class PersonDetectionRequest(BaseModel):
            input_dir: str
            output_dir: str
            conf_threshold: float = 0.4
            skip_sec: float = 0.5
        
        request = PersonDetectionRequest(**task.params)
        result = await detect_persons_api(request, None)
        task.result = result
    
    def get_task_status(self, task_id: str) -> Optional[Dict[str, Any]]:
        if task_id in self.tasks:
            task = self.tasks[task_id]
            return {
                "task_id": task.task_id,
                "status": task.status,
                "progress": task.progress,
                "result": task.result,
                "error": task.error
            }
        return None

# 全局任务队列实例
task_queue = TaskQueue()
