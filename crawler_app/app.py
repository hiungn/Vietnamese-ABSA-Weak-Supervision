"""
FastAPI application for E-commerce Review Crawler.
Modern & Minimal UI with real-time progress updates.
"""

import asyncio
import logging
import os
import sys
import traceback
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect, BackgroundTasks
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import pandas as pd

from crawler_app.models import Platform, CrawlRequest, CrawlConfigModel
from crawler_app.job_manager import job_manager, CrawlJob, JobStatus
from crawler_app.websocket_manager import ws_manager
from crawler.base import CrawlConfig, CrawlProgress
from crawler.tiki_crawler import TikiCrawler
from crawler_app.data_processing.normalizer import ReviewNormalizer
from crawler_app.data_processing.pii_masker import PIIMasker

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="Tiki Review Crawler",
    description="Crawl reviews from Tiki for ABSA research",
    version="2.0.0"
)

# Mount static files
static_dir = Path(__file__).parent / "static"
templates_dir = Path(__file__).parent / "templates"

app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")
templates = Jinja2Templates(directory=str(templates_dir))

# Data directories
DATA_DIR = Path(__file__).parent.parent / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"

# Output file for new crawled data (auto-appended after each job)
OTHERS_CSV = DATA_DIR / "raw/tiki_reviews_others.csv"

# Existing data review_ids to avoid duplicates
EXISTING_CSV_FILES = [
    DATA_DIR / "raw/tiki_reviews_1_4stars.csv",
    DATA_DIR / "raw/tiki_reviews_5stars.csv",
]

# Ensure directories exist
RAW_DIR.mkdir(parents=True, exist_ok=True)
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)


def _load_existing_review_ids() -> set:
    """Load all review_ids from existing CSVs + tiki_reviews_others.csv to avoid duplicates."""
    ids = set()
    sources = EXISTING_CSV_FILES + [OTHERS_CSV]
    for f in sources:
        if f.exists():
            try:
                df = pd.read_csv(f, usecols=["review_id"], encoding="utf-8-sig", low_memory=False)
                ids.update(df["review_id"].dropna().astype(str).tolist())
            except Exception:
                pass
    return ids


def _append_to_others(reviews: list):
    """Append new reviews to tiki_reviews_others.csv, skipping existing review_ids."""
    if not reviews:
        return 0

    existing_ids = _load_existing_review_ids()
    df_new = pd.DataFrame(reviews)

    if "review_id" in df_new.columns:
        df_new["review_id"] = df_new["review_id"].astype(str)
        df_new = df_new[~df_new["review_id"].isin(existing_ids)]

    if df_new.empty:
        return 0

    header = not OTHERS_CSV.exists() or OTHERS_CSV.stat().st_size == 0
    df_new.to_csv(OTHERS_CSV, mode="a", index=False, header=header, encoding="utf-8-sig")
    return len(df_new)


# ============== Routes ==============

@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    """Main dashboard page"""
    jobs = job_manager.get_all_jobs()

    return templates.TemplateResponse("index.html", {
        "request": request,
        "jobs": jobs,
        "platforms": [p.value for p in Platform],
    })


@app.post("/api/crawl/start")
async def start_crawl(request: CrawlRequest, background_tasks: BackgroundTasks):
    """Start a new crawl job"""
    # Parse URLs and keywords
    urls = request.urls or []
    keywords = request.keywords or []

    if not urls and not keywords:
        return JSONResponse(
            {"error": "Please provide URLs or keywords"},
            status_code=400
        )

    # Create crawl config
    config = CrawlConfig(
        max_reviews=request.config.max_reviews,
        rate_limit_delay=request.config.rate_limit_delay,
        save_snapshots=request.config.save_snapshots,
        stars_filter=request.config.stars_filter
    )

    # Create job
    job = job_manager.create_job(
        platform=request.platform.value,
        urls=urls,
        keywords=keywords,
        config=config
    )

    # Start crawl in background
    background_tasks.add_task(run_crawl_job, job.id)

    return JSONResponse({
        "job_id": job.id,
        "status": "started",
        "message": f"Crawl job started for Tiki"
    })


@app.get("/api/crawl/{job_id}/status")
async def get_job_status(job_id: str):
    """Get status of a crawl job"""
    job = job_manager.get_job(job_id)

    if not job:
        return JSONResponse({"error": "Job not found"}, status_code=404)

    return job.to_status_dict()


@app.post("/api/crawl/{job_id}/pause")
async def pause_job(job_id: str):
    """Pause a running job"""
    success = job_manager.pause_job(job_id)

    if success:
        return {"status": "paused", "job_id": job_id}

    return JSONResponse({"error": "Cannot pause job"}, status_code=400)


@app.post("/api/crawl/{job_id}/resume")
async def resume_job(job_id: str):
    """Resume a paused job"""
    success = job_manager.resume_job(job_id)

    if success:
        return {"status": "resumed", "job_id": job_id}

    return JSONResponse({"error": "Cannot resume job"}, status_code=400)


@app.post("/api/crawl/{job_id}/stop")
async def stop_job(job_id: str):
    """Stop a running job"""
    success = job_manager.stop_job(job_id)

    if success:
        return {"status": "stopped", "job_id": job_id}

    return JSONResponse({"error": "Cannot stop job"}, status_code=400)


@app.get("/api/crawl/{job_id}/preview")
async def preview_reviews(job_id: str, limit: int = 20, offset: int = 0):
    """Get preview of crawled reviews"""
    job = job_manager.get_job(job_id)

    if not job:
        return JSONResponse({"error": "Job not found"}, status_code=404)

    reviews = job.get_preview(limit, offset)

    return {
        "job_id": job_id,
        "total": job.review_count,
        "offset": offset,
        "limit": limit,
        "reviews": reviews
    }


@app.get("/api/crawl/{job_id}/export")
async def export_reviews(job_id: str):
    """Export crawled reviews as CSV"""
    job = job_manager.get_job(job_id)

    if not job:
        return JSONResponse({"error": "Job not found"}, status_code=404)

    if not job.reviews:
        return JSONResponse({"error": "No reviews to export"}, status_code=400)

    # Create DataFrame and save
    df = pd.DataFrame(job.reviews)

    filename = f"tiki_reviews_{job_id}.csv"
    filepath = PROCESSED_DIR / filename

    df.to_csv(filepath, index=False, encoding="utf-8-sig")

    return FileResponse(
        filepath,
        filename=filename,
        media_type="text/csv"
    )


@app.delete("/api/crawl/{job_id}")
async def delete_job(job_id: str):
    """Delete a job"""
    success = job_manager.delete_job(job_id)

    if success:
        return {"status": "deleted", "job_id": job_id}

    return JSONResponse({"error": "Job not found"}, status_code=404)


@app.get("/api/jobs")
async def get_all_jobs():
    """Get all jobs"""
    jobs = job_manager.get_all_jobs()
    return [job.to_status_dict() for job in jobs]


@app.websocket("/ws/{job_id}")
async def websocket_endpoint(websocket: WebSocket, job_id: str):
    """WebSocket for real-time progress updates"""
    await ws_manager.connect(websocket, job_id)

    try:
        # Send initial status
        job = job_manager.get_job(job_id)
        if job:
            await websocket.send_json({
                "type": "status",
                "data": job.to_status_dict()
            })

        # Keep connection alive
        while True:
            try:
                # Wait for messages (ping/pong)
                data = await asyncio.wait_for(
                    websocket.receive_text(),
                    timeout=30.0
                )
            except asyncio.TimeoutError:
                # Send ping to keep connection alive
                await websocket.send_json({"type": "ping"})

    except WebSocketDisconnect:
        ws_manager.disconnect(websocket, job_id)


# ============== Background Tasks ==============

async def run_crawl_job(job_id: str):
    """Execute crawl job in background"""
    job = job_manager.get_job(job_id)

    if not job:
        logger.error(f"Job {job_id} not found")
        return

    job.mark_started()
    logger.info(f"Starting job {job_id} | URLs: {job.urls} | Keywords: {job.keywords}")

    try:
        # Progress callback
        async def progress_callback(progress: CrawlProgress):
            job.update_progress(progress)
            await ws_manager.send_progress(job_id, progress.to_dict())

        # Initialize Tiki crawler
        config = job.config
        crawler = TikiCrawler(config, progress_callback=progress_callback)
        logger.info("TikiCrawler initialized")

        # Store crawler for pause/stop control
        job_manager.set_crawler(job_id, crawler)

        # Collect product URLs
        urls = list(job.urls)

        # Search for products by keywords
        if job.keywords:
            for keyword in job.keywords:
                try:
                    logger.info(f"Searching for keyword: {keyword}")
                    found_urls = await crawler.search_products(keyword, max_products=10)
                    logger.info(f"Found {len(found_urls)} URLs for '{keyword}'")
                    urls.extend(found_urls)
                except Exception as e:
                    logger.error(f"Search failed for '{keyword}': {e}")
                    logger.error(traceback.format_exc())
                    job.progress.message = f"Search failed for '{keyword}': {str(e)}"

        # Remove duplicates
        urls = list(dict.fromkeys(urls))
        logger.info(f"Total unique URLs: {len(urls)}")

        if not urls:
            logger.warning("No products found to crawl")
            job.mark_failed("No products found to crawl")
            await ws_manager.send_error(job_id, "No products found")
            return

        # Update total products
        job.progress.total_products = len(urls)

        # Initialize normalizer and masker
        normalizer = ReviewNormalizer()
        masker = PIIMasker()

        # Crawl products
        review_count = 0
        async for review in crawler.crawl_multiple(urls):
            review_count += 1
            logger.info(f"Review {review_count}: {review.review_content[:80]}...")

            # Normalize and mask PII
            review.review_content = normalizer.normalize(review.review_content)
            review.review_content = masker.mask_all(review.review_content)

            if review.customer_id:
                review.customer_id = masker.hash_id(review.customer_id)

            # Add to job
            job.add_review(review)

            # Send update every 5 reviews
            if job.review_count % 5 == 0:
                await ws_manager.send_review_update(job_id, job.review_count)

        logger.info(f"Crawling completed. Total reviews: {review_count}")

        # Auto-append to tiki_reviews_others.csv (dedup vs existing data)
        saved = _append_to_others(job.reviews)
        logger.info(f"Appended {saved} new reviews to {OTHERS_CSV} (skipped {review_count - saved} duplicates)")

        # Mark completed
        job.mark_completed()
        await ws_manager.send_completed(job_id, job.review_count)

    except Exception as e:
        logger.error(f"Crawl job failed: {e}")
        logger.error(traceback.format_exc())
        job.mark_failed(str(e))
        await ws_manager.send_error(job_id, str(e))

    finally:
        job_manager.remove_crawler(job_id)


# ============== Main ==============

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "crawler_app.app:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )
