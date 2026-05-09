"""
任务规划器
管理任务规划、任务队列和任务执行
"""

import asyncio
import heapq
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import logging


@dataclass
class TaskQueue:
    """任务队列"""
    queue_id: str
    tasks: List[Any] = field(default_factory=list)
    priority_strategy: str = "mixed"  # mixed, priority_first, fifo
    max_concurrent: int = 5
    max_duration: int = 3600  # 最大持续时间（秒）

    def add_task(self, task: Any):
        """添加任务"""
        self.tasks.append(task)

    def get_next_task(self) -> Optional[Any]:
        """获取下一个任务"""
        if not self.tasks:
            return None

        if self.priority_strategy == 'priority_first':
            self.tasks.sort(key=lambda x: x.priority, reverse=True)
        elif self.priority_strategy == 'fifo':
            pass  # 保持原始顺序
        else:  # mixed
            # 混合策略：优先考虑高优先级任务，但也要处理低优先级任务
            high_priority = [t for t in self.tasks if t.priority >= 4]
            if high_priority:
                return high_priority.pop(0)

        return self.tasks.pop(0)

    def size(self) -> int:
        """队列大小"""
        return len(self.tasks)


@dataclass
class ProgressStatus:
    """进度状态"""
    task_id: str
    status: str  # pending, running, completed, failed
    progress: float  # 0-1
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    error: Optional[str] = None


class TaskPlanner:
    """任务规划器"""

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(__name__)

        # 任务队列和状态
        self.task_queues: Dict[str, TaskQueue] = {}
        self.task_statuses: Dict[str, ProgressStatus] = {}

        # 并发控制
        self.max_concurrent = config.get('max_concurrent_tasks', 5)
        self.running_tasks: Dict[str, asyncio.Task] = {}

    def plan_tasks(self, execution_plan: Any) -> TaskQueue:
        """规划任务"""
        queue = TaskQueue(
            queue_id=f"queue_{datetime.now().timestamp()}",
            tasks=execution_plan.steps,
            priority_strategy=self._determine_priority_strategy(execution_plan),
            max_concurrent=self.max_concurrent,
            max_duration=execution_plan.estimated_duration
        )
        return queue

    def _determine_priority_strategy(self, execution_plan: Any) -> str:
        """确定优先级策略"""
        if execution_plan.risks and any(r['level'] == 'critical' for r in execution_plan.risks):
            return 'priority_first'
        else:
            return 'mixed'

    def monitor_progress(self, task_id: str) -> ProgressStatus:
        """监控任务进度"""
        return self.task_statuses.get(task_id, ProgressStatus(task_id=task_id, status='unknown', progress=0.0))

    def update_status(self, task_id: str, status: str, progress: float = 0.0, error: str = None):
        """更新任务状态"""
        if task_id not in self.task_statuses:
            self.task_statuses[task_id] = ProgressStatus(task_id=task_id, status=status, progress=progress)
        else:
            task_status = self.task_statuses[task_id]
            task_status.status = status
            task_status.progress = progress
            if status == 'running' and not task_status.start_time:
                task_status.start_time = datetime.now()
            elif status in ['completed', 'failed']:
                task_status.end_time = datetime.now()
                if error:
                    task_status.error = error