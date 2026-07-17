"""
WebSocket manager for real-time progress updates.
"""

from typing import Dict, List, Set
from fastapi import WebSocket
import json
import asyncio


class WebSocketManager:
    """Manages WebSocket connections for real-time updates"""

    def __init__(self):
        # Map job_id -> set of connected websockets
        self._connections: Dict[str, Set[WebSocket]] = {}
        # All connected websockets (for broadcast)
        self._all_connections: Set[WebSocket] = set()

    async def connect(self, websocket: WebSocket, job_id: str = None):
        """
        Accept a new WebSocket connection.

        Args:
            websocket: WebSocket instance
            job_id: Optional job ID to subscribe to
        """
        await websocket.accept()
        self._all_connections.add(websocket)

        if job_id:
            if job_id not in self._connections:
                self._connections[job_id] = set()
            self._connections[job_id].add(websocket)

    def disconnect(self, websocket: WebSocket, job_id: str = None):
        """
        Remove a WebSocket connection.

        Args:
            websocket: WebSocket instance
            job_id: Optional job ID to unsubscribe from
        """
        self._all_connections.discard(websocket)

        if job_id and job_id in self._connections:
            self._connections[job_id].discard(websocket)
            if not self._connections[job_id]:
                del self._connections[job_id]

    async def send_to_job(self, job_id: str, data: dict):
        """
        Send message to all connections subscribed to a job.

        Args:
            job_id: Job ID
            data: Data to send
        """
        if job_id not in self._connections:
            return

        message = json.dumps(data)
        disconnected = set()

        for websocket in self._connections[job_id]:
            try:
                await websocket.send_text(message)
            except Exception:
                disconnected.add(websocket)

        # Clean up disconnected
        for ws in disconnected:
            self.disconnect(ws, job_id)

    async def broadcast(self, data: dict):
        """
        Send message to all connected clients.

        Args:
            data: Data to send
        """
        message = json.dumps(data)
        disconnected = set()

        for websocket in self._all_connections:
            try:
                await websocket.send_text(message)
            except Exception:
                disconnected.add(websocket)

        # Clean up disconnected
        for ws in disconnected:
            self._all_connections.discard(ws)

    async def send_progress(self, job_id: str, progress: dict):
        """
        Send progress update for a job.

        Args:
            job_id: Job ID
            progress: Progress data
        """
        await self.send_to_job(job_id, {
            "type": "progress",
            "job_id": job_id,
            "data": progress
        })

    async def send_review_update(self, job_id: str, count: int):
        """
        Send review count update.

        Args:
            job_id: Job ID
            count: Current review count
        """
        await self.send_to_job(job_id, {
            "type": "review_count",
            "job_id": job_id,
            "count": count
        })

    async def send_completed(self, job_id: str, total_reviews: int):
        """
        Send job completed notification.

        Args:
            job_id: Job ID
            total_reviews: Total reviews crawled
        """
        await self.send_to_job(job_id, {
            "type": "completed",
            "job_id": job_id,
            "total_reviews": total_reviews
        })

    async def send_error(self, job_id: str, error: str):
        """
        Send error notification.

        Args:
            job_id: Job ID
            error: Error message
        """
        await self.send_to_job(job_id, {
            "type": "error",
            "job_id": job_id,
            "error": error
        })

    def get_connection_count(self, job_id: str = None) -> int:
        """
        Get number of active connections.

        Args:
            job_id: Optional job ID to check specific job

        Returns:
            Number of connections
        """
        if job_id:
            return len(self._connections.get(job_id, set()))
        return len(self._all_connections)


# Global WebSocket manager instance
ws_manager = WebSocketManager()
