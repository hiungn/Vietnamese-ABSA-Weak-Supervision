"""
Unified data schema for Tiki e-commerce reviews.
Defines consistent structure for review data.
"""

from dataclasses import dataclass, field, asdict
from typing import Optional, Dict, Any, List
from datetime import datetime
from enum import Enum
import pandas as pd
import os


class Platform(str, Enum):
    """Supported e-commerce platforms"""
    TIKI = "tiki"


# CSV column order for consistency
CSV_COLUMNS = [
    'review_id',
    'platform',
    'product_id',
    'product_name',
    'review_title',
    'review_content',
    'rating',
    'variant',
    'shop_name',
    'seller_id',
    'customer_id',
    'created_at',
    'thank_count',
    'comment_count',
    'status',
    'product_category',
    'crawled_at',
]


@dataclass
class UnifiedReview:
    """
    Unified review data structure compatible across all platforms.

    Core fields are required, platform-specific fields are optional.
    """
    # Required fields
    review_id: str
    platform: str
    product_id: str
    review_content: str
    rating: int  # 1-5 stars

    # Optional fields (filled where available)
    product_name: Optional[str] = None
    review_title: Optional[str] = None
    variant: Optional[str] = None
    shop_name: Optional[str] = None
    seller_id: Optional[str] = None
    customer_id: Optional[str] = None
    created_at: Optional[str] = None
    thank_count: int = 0
    comment_count: int = 0
    status: str = "approved"
    product_category: Optional[str] = None
    crawled_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())

    # Metadata (not saved to CSV)
    raw_html_path: Optional[str] = None
    product_url: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return asdict(self)

    def to_csv_dict(self) -> Dict[str, Any]:
        """Convert to CSV-compatible dictionary with proper column order"""
        return {
            'review_id': self.review_id,
            'platform': self.platform,
            'product_id': self.product_id,
            'product_name': self.product_name or '',
            'review_title': self.review_title or '',
            'review_content': self.review_content,
            'rating': self.rating,
            'variant': self.variant or '',
            'shop_name': self.shop_name or '',
            'seller_id': self.seller_id or '',
            'customer_id': self.customer_id or '',
            'created_at': self.created_at or '',
            'thank_count': self.thank_count,
            'comment_count': self.comment_count,
            'status': self.status,
            'product_category': self.product_category or '',
            'crawled_at': self.crawled_at,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'UnifiedReview':
        """Create instance from dictionary"""
        # Filter to only valid fields
        valid_fields = {
            'review_id', 'platform', 'product_id', 'review_content', 'rating',
            'product_name', 'review_title', 'variant', 'shop_name', 'seller_id',
            'customer_id', 'created_at', 'thank_count', 'comment_count', 'status',
            'product_category', 'crawled_at', 'raw_html_path', 'product_url'
        }
        filtered = {k: v for k, v in data.items() if k in valid_fields}
        return cls(**filtered)


class ReviewStorage:
    """Handles saving and loading reviews to/from CSV"""

    def __init__(self, output_dir: str = "data/raw"):
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)

    def get_filepath(self, platform: str) -> str:
        """Get CSV filepath for platform"""
        return os.path.join(self.output_dir, f"{platform}_reviews.csv")

    def save_reviews(
        self,
        reviews: List[UnifiedReview],
        platform: str,
        deduplicate: bool = True
    ) -> int:
        """
        Save reviews to CSV file.

        Args:
            reviews: List of UnifiedReview objects
            platform: Platform name for filename
            deduplicate: Remove duplicate review_ids

        Returns:
            Number of new reviews saved
        """
        if not reviews:
            return 0

        filepath = self.get_filepath(platform)

        # Convert to DataFrame
        new_df = pd.DataFrame([r.to_csv_dict() for r in reviews])

        if os.path.exists(filepath) and deduplicate:
            # Load existing and merge
            existing_df = pd.read_csv(filepath, encoding='utf-8-sig')
            combined = pd.concat([existing_df, new_df], ignore_index=True)

            # Remove duplicates
            before_count = len(combined)
            combined.drop_duplicates(subset=['review_id'], keep='first', inplace=True)
            after_count = len(combined)

            new_count = after_count - len(existing_df)
            combined.to_csv(filepath, index=False, encoding='utf-8-sig')

            return new_count
        else:
            # Create new file
            new_df.to_csv(filepath, index=False, encoding='utf-8-sig')
            return len(new_df)

    def load_reviews(self, platform: str) -> List[UnifiedReview]:
        """
        Load reviews from CSV file.

        Args:
            platform: Platform name

        Returns:
            List of UnifiedReview objects
        """
        filepath = self.get_filepath(platform)

        if not os.path.exists(filepath):
            return []

        df = pd.read_csv(filepath, encoding='utf-8-sig')
        reviews = []

        for _, row in df.iterrows():
            try:
                review = UnifiedReview.from_dict(row.to_dict())
                reviews.append(review)
            except Exception:
                continue

        return reviews

    def get_review_count(self, platform: str) -> int:
        """Get number of reviews for platform"""
        filepath = self.get_filepath(platform)

        if not os.path.exists(filepath):
            return 0

        df = pd.read_csv(filepath, encoding='utf-8-sig')
        return len(df)

    def get_existing_ids(self, platform: str) -> set:
        """Get set of existing review IDs for platform"""
        filepath = self.get_filepath(platform)

        if not os.path.exists(filepath):
            return set()

        df = pd.read_csv(filepath, encoding='utf-8-sig')
        return set(df['review_id'].astype(str).tolist())

    def export_unified(self, output_path: str = "data/processed/unified_reviews.csv") -> int:
        """
        Export all platforms to unified CSV.

        Args:
            output_path: Path for output file

        Returns:
            Total number of reviews exported
        """
        os.makedirs(os.path.dirname(output_path), exist_ok=True)

        all_reviews = []

        for platform in Platform:
            reviews = self.load_reviews(platform.value)
            all_reviews.extend(reviews)

        if not all_reviews:
            return 0

        df = pd.DataFrame([r.to_csv_dict() for r in all_reviews])
        df = df[CSV_COLUMNS]  # Ensure column order
        df.drop_duplicates(subset=['review_id'], keep='first', inplace=True)
        df.to_csv(output_path, index=False, encoding='utf-8-sig')

        return len(df)


def validate_review(review: UnifiedReview) -> List[str]:
    """
    Validate review data.

    Args:
        review: Review to validate

    Returns:
        List of validation errors (empty if valid)
    """
    errors = []

    if not review.review_id:
        errors.append("review_id is required")

    if not review.platform:
        errors.append("platform is required")
    elif review.platform not in [p.value for p in Platform]:
        errors.append(f"Invalid platform: {review.platform}")

    if not review.product_id:
        errors.append("product_id is required")

    if not review.review_content:
        errors.append("review_content is required")

    if not isinstance(review.rating, int) or not 1 <= review.rating <= 5:
        errors.append("rating must be integer between 1 and 5")

    return errors
