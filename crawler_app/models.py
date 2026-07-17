"""
Pydantic models for request/response validation.
"""

from pydantic import BaseModel, Field
from typing import List, Optional
from enum import Enum


class Platform(str, Enum):
    """Supported e-commerce platforms"""
    TIKI = "tiki"


class CrawlConfigModel(BaseModel):
    """Configuration for crawl job"""
    max_reviews: int = Field(default=200, ge=0, le=10000, description="0 = unlimited")
    rate_limit_delay: float = Field(default=1.0, ge=0.5, le=5.0)
    save_snapshots: bool = True
    stars_filter: str = Field(default="all", description="Star filter: 'all', '1', '2', '1,2,3', etc.")

    class Config:
        json_schema_extra = {
            "example": {
                "max_reviews": 200,
                "rate_limit_delay": 1.0,
                "save_snapshots": True
            }
        }


class CrawlRequest(BaseModel):
    """Request to start a crawl job"""
    platform: Platform = Platform.TIKI
    urls: Optional[List[str]] = None
    keywords: Optional[List[str]] = None
    config: CrawlConfigModel = CrawlConfigModel()

    class Config:
        json_schema_extra = {
            "example": {
                "platform": "tiki",
                "urls": ["https://tiki.vn/san-pham-abc-p12345.html"],
                "config": {
                    "max_reviews": 100,
                    "rate_limit_delay": 1.5
                }
            }
        }


class CrawlStatus(BaseModel):
    """Status of a crawl job"""
    job_id: str
    platform: str
    status: str  # pending, running, paused, completed, error
    total_products: int = 0
    processed_products: int = 0
    total_reviews: int = 0
    error_count: int = 0
    current_product: Optional[str] = None
    message: Optional[str] = None
    progress_percent: float = 0.0
    started_at: Optional[str] = None
    updated_at: Optional[str] = None


class ReviewPreview(BaseModel):
    """Preview of a single review"""
    review_id: str
    platform: str
    product_name: Optional[str] = None
    review_content: str
    rating: int
    created_at: Optional[str] = None
