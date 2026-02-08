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
        self.cancelled = False
        self.cancel_requested = False
        self.paused = False
        self.pause_requested = False
    
    def cancel(self):
        self.cancel_requested = True
        if self.status == "running":
            self.status = "cancelling"
    
    def is_cancelled(self):
        return self.cancelled
    
    def is_cancel_requested(self):
        return self.cancel_requested
    
    def mark_cancelled(self):
        self.cancelled = True
        self.status = "cancelled"
        self.progress = 0.0
    
    def pause(self):
        self.pause_requested = True
        if self.status == "running":
            self.status = "pausing"
    
    def resume(self):
        if self.status == "paused":
            self.status = "running"
            self.paused = False
            self.pause_requested = False
    
    def is_paused(self):
        return self.paused
    
    def is_pause_requested(self):
        return self.pause_requested
    
    def mark_paused(self):
        self.paused = True
        self.status = "paused"


class TaskQueue:
    def __init__(self):
        self.tasks: Dict[str, Task] = {}
        self.task_queue = asyncio.Queue()
        self.running = False
        self.worker_task = None
        self.websockets: list = []
        self.notify_callback = None

    async def start(self):
        self.running = True
        self.worker_task = asyncio.create_task(self.worker())

    async def stop(self):
        self.running = False
        if self.worker_task:
            await self.worker_task

    async def add_task(self, task_type: str, params: Dict[str, Any]) -> str:
        # 如果当前有正在运行的任务，则不允许添加新任务
        current_task = self.get_current_task()
        if current_task and current_task['status'] in ['running', 'pausing']:
            raise Exception("A task is already running. Please wait for it to complete.")

        task_id = str(uuid.uuid4())
        task = Task(task_id, task_type, params)
        self.tasks[task_id] = task
        await self.task_queue.put(task)
        await self.notify_status_change(task)
        return task_id

    async def cancel_task(self, task_id: str) -> bool:
        """请求取消任务"""
        if task_id in self.tasks:
            task = self.tasks[task_id]
            if task.status in ["pending", "running", "paused"]:
                task.cancel()
                await self.notify_status_change(task)
                return True
        return False

    async def pause_task(self, task_id: str) -> bool:
        """请求暂停任务"""
        if task_id in self.tasks and self.tasks[task_id].status == "running":
            self.tasks[task_id].pause()
            await self.notify_status_change(self.tasks[task_id])
            return True
        return False

    async def resume_task(self, task_id: str) -> bool:
        """请求恢复任务"""
        if task_id in self.tasks and self.tasks[task_id].status == "paused":
            self.tasks[task_id].resume()
            await self.notify_status_change(self.tasks[task_id])
            return True
        return False

    async def worker(self):
        while self.running:
            try:
                task = await asyncio.wait_for(self.task_queue.get(), timeout=1.0)

                # 等待任务被处理
                if task.is_cancel_requested():
                    task.mark_cancelled()
                    await self.notify_status_change(task)
                    continue

                await self.process_task_wrapper(task)

            except asyncio.TimeoutError:
                # 检查暂停的任务并等待恢复
                for task_id, task in self.tasks.items():
                    if task.status == 'pausing':
                        task.mark_paused()
                        await self.notify_status_change(task)

                    if task.status == 'paused' and not task.is_cancel_requested():
                        while task.status == 'paused' and not task.is_cancel_requested():
                            await asyncio.sleep(0.5)

                        if task.status == 'running':
                            await self.process_task_wrapper(task)
                continue

            except Exception as e:
                print(f"Worker error: {e}")

    async def process_task_wrapper(self, task: Task):
        """包装任务处理，以便可以从多个地方调用"""
        # 在任务开始前检查一次暂停和取消
        if task.is_pause_requested():
            task.mark_paused()
            await self.notify_status_change(task)
            return # 任务已暂停，等待下一轮检查

        if task.is_cancel_requested():
            task.mark_cancelled()
            await self.notify_status_change(task)
            return

        await self.process_task(task)
        self.task_queue.task_done()



    def get_current_task(self) -> Optional[Dict[str, Any]]:
        """获取当前正在处理的任务，包括等待、运行、暂停、取消等状态"""
        for task_id, task in self.tasks.items():
            if task.status in ["pending", "running", "paused", "pausing", "cancelling"]:
                return {
                    "task_id": task.task_id,
                    "status": task.status,
                    "progress": task.progress,
                    "task_type": task.task_type,
                    "params": task.params
                }
        return None

    async def process_task(self, task: Task):
        """处理单个任务，并处理暂停和取消逻辑"""
        try:
            # 任务执行前检查是否已请求取消
            if task.is_cancel_requested():
                task.mark_cancelled()
                await self.notify_status_change(task)
                return

            task.status = "running"
            task.progress = 0.0
            await self.notify_status_change(task)

            # 根据任务类型调用不同处理函数
            if task.task_type == "scan":
                await self.process_scan_task(task)
            elif task.task_type == "merge":
                await self.process_merge_task(task)
            elif task.task_type == "detect_persons":
                await self.process_detect_persons_task(task)

            # 任务完成后再次检查是否请求取消
            if task.is_cancel_requested():
                task.mark_cancelled()
            else:
                task.status = "completed"
                task.progress = 100.0

            await self.notify_status_change(task)
        except Exception as e:
            # 异常情况下，如果是取消请求则标记为已取消，否则标记为失败
            if task.is_cancel_requested():
                task.mark_cancelled()
            else:
                task.status = "failed"
                task.error = str(e)

            await self.notify_status_change(task)

    async def process_scan_task(self, task: Task):
        from main import scan_directory, group_videos_by_day, group_videos_by_month, logger

        try:
            task.progress = 10.0
            await self.notify_status_change(task)

            videos = await scan_directory(task.params["directory"])
            if task.is_cancel_requested(): return

            day_groups = group_videos_by_day(videos)
            month_groups = group_videos_by_month(videos)

            task.progress = 80.0
            await self.notify_status_change(task)
            if task.is_cancel_requested(): return

            task.result = {
                "files_count": len(videos),
                "day_groups_count": len(day_groups),
                "month_groups_count": len(month_groups)
            }
            logger.info(f"扫描完成，找到 {len(videos)} 个文件")
        except Exception as e:
            logger.exception(f"扫描任务失败: {e}")
            task.error = str(e)
            raise

    async def process_merge_task(self, task: Task):
        from main import scan_directory, group_videos_by_day, group_videos_by_month, merge_videos, logger
        import os

        try:
            task.progress = 10.0
            await self.notify_status_change(task)

            videos = await scan_directory(task.params["input_dir"])
            logger.info(f"找到 {len(videos)} 个视频文件")
            if task.is_cancel_requested(): return

            if task.params["merge_mode"] == "day":
                groups = group_videos_by_day(videos)
            else:
                groups = group_videos_by_month(videos)

            total_groups = len(groups)
            results = []
            for i, group in enumerate(groups):
                # 检查暂停和取消
                while task.is_pause_requested():
                    if not task.is_paused(): task.mark_paused(); await self.notify_status_change(task)
                    await asyncio.sleep(1)
                if task.is_cancel_requested(): return

                task.progress = 10 + (i / total_groups) * 80
                await self.notify_status_change(task)

                video_paths = [v.path for v in group.files]
                output_path = os.path.join(task.params["output_dir"], f"{group.key}.{task.params['output_format']}")

                result = await merge_videos(video_paths, output_path, task.params["use_hardware_accel"])
                results.append(result)

            success_count = sum(1 for r in results if r.success)
            task.result = {"success_count": success_count, "total_count": total_groups}
            logger.info(f"合并完成，成功 {success_count} 个")
        except Exception as e:
            logger.exception(f"合并任务失败: {e}")
            task.error = str(e)
            raise

    async def process_detect_persons_task(self, task: Task):
        from main import scan_directory, PersonDetector, logger

        try:
            task.progress = 5.0
            await self.notify_status_change(task)

            videos = await scan_directory(task.params["input_dir"])
            video_paths = [v.path for v in videos]
            total_videos = len(video_paths)
            logger.info(f"找到 {total_videos} 个视频用于人体检测")
            if task.is_cancel_requested(): return

            if total_videos == 0:
                task.result = {"processed_count": 0, "extracted_count": 0}
                return

            detector = PersonDetector(use_tensorrt=True, conf_threshold=task.params["conf_threshold"])
            processed_count = 0
            extracted_count = 0

            for i, video_path in enumerate(video_paths):
                # 检查暂停和取消
                while task.is_pause_requested():
                    if not task.is_paused(): task.mark_paused(); await self.notify_status_change(task)
                    await asyncio.sleep(1)
                if task.is_cancel_requested(): return

                task.progress = 10 + (i / total_videos) * 85
                await self.notify_status_change(task)

                intervals = detector.process_video(video_path, task.params["output_dir"], task.params["skip_sec"])
                processed_count += 1
                extracted_count += len(intervals)

            task.result = {"processed_count": processed_count, "extracted_count": extracted_count}
            logger.info(f"人体检测完成，处理 {processed_count} 个视频，提取 {extracted_count} 个片段")
        except Exception as e:
            logger.exception(f"人体检测任务失败: {e}")
            task.error = str(e)
            raise

    async def notify_status_change(self, task: Task):
        """通过websocket通知前端任务状态变更"""
        pass # 在main.py中实现具体逻辑
    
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
