"""
Background job management for crawler tasks.
"""

import asyncio
import uuid
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from datetime import datetime
from enum import Enum

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from crawler.base import CrawlConfig, CrawlProgress, ReviewData


class JobStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    STOPPED = "stopped"
    ERROR = "error"


@dataclass
class CrawlJob:
    """Represents a crawl job"""
    id: str
    platform: str
    urls: List[str] = field(default_factory=list)
    keywords: List[str] = field(default_factory=list)
    config: CrawlConfig = field(default_factory=CrawlConfig)
    status: JobStatus = JobStatus.PENDING
    progress: CrawlProgress = field(default_factory=CrawlProgress)
    reviews: List[Dict] = field(default_factory=list)
    error_message: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    @property
    def review_count(self) -> int:
        return len(self.reviews)

    def to_status_dict(self) -> Dict[str, Any]:
        """Convert to status dictionary for API response"""
        return {
            "job_id": self.id,
            "platform": self.platform,
            "status": self.status.value,
            "total_products": self.progress.total_products,
            "processed_products": self.progress.processed_products,
            "total_reviews": self.review_count,
            "error_count": self.progress.error_count,
            "current_product": self.progress.current_product,
            "message": self.progress.message or self.error_message,
            "progress_percent": self.progress.progress_percent,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "updated_at": self.progress.updated_at.isoformat() if self.progress.updated_at else None,
        }

    def add_review(self, review: ReviewData):
        """Add a review to the job"""
        self.reviews.append(review.to_csv_row())

    def get_preview(self, limit: int = 20, offset: int = 0) -> List[Dict]:
        """Get preview of crawled reviews"""
        return self.reviews[offset:offset + limit]

    def update_progress(self, progress: CrawlProgress):
        """Update job progress"""
        self.progress = progress
        if progress.status == "running":
            self.status = JobStatus.RUNNING
        elif progress.status == "paused":
            self.status = JobStatus.PAUSED
        elif progress.status == "completed":
            self.status = JobStatus.COMPLETED
            self.completed_at = datetime.utcnow()
        elif progress.status == "error":
            self.status = JobStatus.ERROR

    def mark_started(self):
        """Mark job as started"""
        self.status = JobStatus.RUNNING
        self.started_at = datetime.utcnow()

    def mark_completed(self):
        """Mark job as completed"""
        self.status = JobStatus.COMPLETED
        self.completed_at = datetime.utcnow()

    def mark_failed(self, error: str):
        """Mark job as failed"""
        self.status = JobStatus.ERROR
        self.error_message = error
        self.completed_at = datetime.utcnow()

    def mark_stopped(self):
        """Mark job as stopped"""
        self.status = JobStatus.STOPPED
        self.completed_at = datetime.utcnow()


class JobManager:
    """Manages crawl jobs"""

    def __init__(self):
        self._jobs: Dict[str, CrawlJob] = {}
        self._crawlers: Dict[str, Any] = {}  # Active crawler instances

    def create_job(
        self,
        platform: str,
        urls: List[str] = None,
        keywords: List[str] = None,
        config: CrawlConfig = None
    ) -> CrawlJob:
        """Create a new crawl job"""
        job_id = str(uuid.uuid4())[:8]

        job = CrawlJob(
            id=job_id,
            platform=platform,
            urls=urls or [],
            keywords=keywords or [],
            config=config or CrawlConfig()
        )

        self._jobs[job_id] = job
        return job

    def get_job(self, job_id: str) -> Optional[CrawlJob]:
        """Get job by ID"""
        return self._jobs.get(job_id)

    def get_all_jobs(self) -> List[CrawlJob]:
        """Get all jobs sorted by creation time (newest first)"""
        return sorted(
            self._jobs.values(),
            key=lambda j: j.created_at,
            reverse=True
        )

    def get_active_jobs(self) -> List[CrawlJob]:
        """Get running or paused jobs"""
        return [
            j for j in self._jobs.values()
            if j.status in [JobStatus.RUNNING, JobStatus.PAUSED]
        ]

    def set_crawler(self, job_id: str, crawler: Any):
        """Store active crawler instance for a job"""
        self._crawlers[job_id] = crawler

    def get_crawler(self, job_id: str) -> Optional[Any]:
        """Get active crawler for a job"""
        return self._crawlers.get(job_id)

    def remove_crawler(self, job_id: str):
        """Remove crawler instance"""
        if job_id in self._crawlers:
            del self._crawlers[job_id]

    def pause_job(self, job_id: str) -> bool:
        """Pause a running job"""
        job = self.get_job(job_id)
        crawler = self.get_crawler(job_id)

        if job and crawler and job.status == JobStatus.RUNNING:
            crawler.pause()
            job.status = JobStatus.PAUSED
            return True

        return False

    def resume_job(self, job_id: str) -> bool:
        """Resume a paused job"""
        job = self.get_job(job_id)
        crawler = self.get_crawler(job_id)

        if job and crawler and job.status == JobStatus.PAUSED:
            crawler.resume()
            job.status = JobStatus.RUNNING
            return True

        return False

    def stop_job(self, job_id: str) -> bool:
        """Stop a running/paused job"""
        job = self.get_job(job_id)
        crawler = self.get_crawler(job_id)

        if job and job.status in [JobStatus.RUNNING, JobStatus.PAUSED]:
            if crawler:
                crawler.stop()
            job.mark_stopped()
            self.remove_crawler(job_id)
            return True

        return False

    def delete_job(self, job_id: str) -> bool:
        """Delete a job"""
        if job_id in self._jobs:
            # Stop if running
            self.stop_job(job_id)
            del self._jobs[job_id]
            return True

        return False

    def clear_completed_jobs(self):
        """Remove all completed/stopped/error jobs"""
        to_remove = [
            jid for jid, job in self._jobs.items()
            if job.status in [JobStatus.COMPLETED, JobStatus.STOPPED, JobStatus.ERROR]
        ]

        for jid in to_remove:
            del self._jobs[jid]


# Global job manager instance
job_manager = JobManager()
