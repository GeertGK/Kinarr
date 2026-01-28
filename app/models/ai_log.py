"""AI request logging model."""

from datetime import datetime

from sqlalchemy import Column, DateTime, Float, Integer, String, Text

from app.database import Base


class AIRequestLog(Base):
    """Log of AI API requests with cost tracking."""

    __tablename__ = "ai_request_logs"

    id = Column(Integer, primary_key=True, index=True)

    # Request info
    model = Column(String(100), nullable=False)
    endpoint = Column(String(100), default="generateContent")

    # Token usage
    input_tokens = Column(Integer, default=0)
    output_tokens = Column(Integer, default=0)
    total_tokens = Column(Integer, default=0)

    # Cost calculation (in USD)
    input_cost = Column(Float, default=0.0)
    output_cost = Column(Float, default=0.0)
    total_cost = Column(Float, default=0.0)

    # Request context
    request_type = Column(String(50), nullable=False)  # 'classify', 'batch_classify', 'test'
    filename = Column(String(500), nullable=True)
    success = Column(Integer, default=1)  # 1 = success, 0 = failure
    error_message = Column(Text, nullable=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
