from fastapi import HTTPException, status
from opentelemetry.trace import Status, StatusCode, set_span_in_context, SpanKind
from openinference.semconv.trace import SpanAttributes, OpenInferenceSpanKindValues
from opentelemetry import trace
from typing import Any

from src.config import get_logger
from src.db.postgres import get_db_pool
from src.db.queries import (
    CHECK_IF_USER_QUOTA_LIMIT_EXISTS,
    CHECK_IF_USER_QUOTA_LEFT,
    UPDATE_USER_QUOTA_USAGE,
)

logger = get_logger(__name__)


async def user_quota_limiter(query: Any, parent_span):
    tracer = trace.get_tracer(__name__)
    try:
        if query.user_id is None:
            logger.warning("No user_id provided in query, skipping quota check.")
            return

        user_id = query.user_id
        database_name = query.database_name

        pool = await get_db_pool()

        ctx = set_span_in_context(parent_span)

        metadata_payload = {
            "metadata.payload.client": database_name,
            "metadata.payload.user_id": user_id,
            "metadata.payload.facm_code": query.facm_code or "",
        }

        parent_span.set_attributes(metadata_payload)

        with tracer.start_as_current_span(
            "Rate Limiter", context=ctx, kind=SpanKind.INTERNAL
        ) as rate_limiter:
            rate_limiter.set_attributes(
                {
                    SpanAttributes.OPENINFERENCE_SPAN_KIND: OpenInferenceSpanKindValues.TOOL.value,
                    "info": "Rate Limiter",
                    SpanAttributes.USER_ID: str(user_id),
                }
            )

            async with pool.acquire() as conn:
                user_id_quota_exists = await conn.fetchrow(
                    CHECK_IF_USER_QUOTA_LIMIT_EXISTS, user_id
                )

                if not user_id_quota_exists:
                    error = f"For the user: '{user_id}' in '{database_name}'. No quota is assigned"
                    logger.exception(error)
                    rate_limiter.set_status(
                        Status(StatusCode.ERROR, description=str(error))
                    )
                    parent_span.set_status(
                        Status(StatusCode.ERROR, description=str(error))
                    )
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="No quota assigned",
                    )
                
                logger.info(f"Quota exists for user: {user_id}")

                row = await conn.fetchrow(CHECK_IF_USER_QUOTA_LEFT, user_id)

                if not row:
                    error = f"For the user: '{user_id}' in '{database_name}'. Rate limit exceeded"
                    logger.exception(error)
                    rate_limiter.set_status(
                        Status(StatusCode.ERROR, description=str(error))
                    )
                    parent_span.set_status(
                        Status(StatusCode.ERROR, description=str(error))
                    )
                    raise HTTPException(
                        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                        detail="Rate limit exceeded",
                    )

                user_quota = row["uaq_quota_limit"]
                user_quota_used = row["uaq_used_count"]

                dict_row = dict(row)
                username = dict_row.get("uaq_username")

                metadata_user_quota_details = {
                    "metadata.user_quota_details.quota": user_quota,
                    "metadata.user_quota_details.current_usage": user_quota_used,
                }
                if username:
                    metadata_user_quota_details[
                        "metadata.user_quota_details.username"
                    ] = username
                    logger.info(f"Quota exists for user: {user_id} ({username})")

                parent_span.set_attributes(metadata_user_quota_details)
                rate_limiter.set_status(Status(StatusCode.OK))

                logger.info(f"Quota: {user_quota} | Usage: {user_quota_used}")

    except HTTPException as http_exc:
        parent_span.record_exception(http_exc)
        parent_span.set_status(Status(StatusCode.ERROR, description=str(http_exc)))
        raise http_exc

    except Exception as e:
        logger.error(
            "HTTP Exception. Status Code: %s Error: %s",
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            {str(e)},
        )
        parent_span.record_exception(e)
        parent_span.set_status(Status(StatusCode.ERROR, description=str(e)))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An unexpected error occurred: {str(e)}",
        )


async def increment_user_quota(user_id: int):
    """Run as a background task to increment the usage counter."""
    if user_id is None:
        return
        
    try:
        pool = await get_db_pool()
        async with pool.acquire() as conn:
            await conn.execute(UPDATE_USER_QUOTA_USAGE, user_id)
            logger.info(f"Incremented quota usage for user: {user_id}")
    except Exception as e:
        logger.error(f"Failed to increment quota for user {user_id}: {e}", exc_info=True)
