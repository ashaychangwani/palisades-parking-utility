"""Timing and scheduling utilities for parking booking."""

import logging
import time
from datetime import datetime, timedelta
from typing import Optional, Tuple
from zoneinfo import ZoneInfo

from config import (
    TIMEZONE,
    RELEASE_TIMES,
    RELEASE_DAY,
    POLL_START_OFFSET,
    POLL_INTERVAL,
)

logger = logging.getLogger(__name__)


def get_pst_now() -> datetime:
    """Get current time in PST."""
    return datetime.now(ZoneInfo(TIMEZONE))


def get_next_release_window() -> Tuple[datetime, int]:
    """
    Calculate the next Tuesday noon or 6pm PST release window.

    Returns:
        Tuple of (release_datetime, release_hour)
    """
    now = get_pst_now()
    current_day = now.weekday()

    # Calculate days until next Tuesday
    days_until_tuesday = (RELEASE_DAY - current_day) % 7

    # Check today's remaining release times if it's Tuesday
    if days_until_tuesday == 0:
        for release_hour in RELEASE_TIMES:
            release_time = now.replace(
                hour=release_hour, minute=0, second=0, microsecond=0
            )
            if release_time > now:
                logger.info(
                    f"Next release window: today at {release_hour}:00 PST"
                )
                return release_time, release_hour

        # All today's windows have passed, go to next Tuesday
        days_until_tuesday = 7

    # Calculate next Tuesday's first release time
    next_tuesday = now + timedelta(days=days_until_tuesday)
    release_hour = RELEASE_TIMES[0]
    release_time = next_tuesday.replace(
        hour=release_hour, minute=0, second=0, microsecond=0
    )

    logger.info(
        f"Next release window: {release_time.strftime('%Y-%m-%d %H:%M')} PST"
    )
    return release_time, release_hour


def get_specific_release_window(target_hour: int) -> datetime:
    """
    Get the next occurrence of a specific release hour on Tuesday.

    Args:
        target_hour: Hour to target (12 for noon, 18 for 6pm)

    Returns:
        Release datetime
    """
    now = get_pst_now()
    current_day = now.weekday()

    days_until_tuesday = (RELEASE_DAY - current_day) % 7

    if days_until_tuesday == 0:
        target_time = now.replace(
            hour=target_hour, minute=0, second=0, microsecond=0
        )
        if target_time > now:
            return target_time
        days_until_tuesday = 7

    next_tuesday = now + timedelta(days=days_until_tuesday)
    return next_tuesday.replace(
        hour=target_hour, minute=0, second=0, microsecond=0
    )


def wait_until(target_time: datetime) -> None:
    """
    Sleep until the specified time.

    Args:
        target_time: Target datetime to wait until
    """
    now = get_pst_now()
    wait_seconds = (target_time - now).total_seconds()

    if wait_seconds <= 0:
        logger.info("Target time has already passed")
        return

    logger.info(
        f"Waiting {wait_seconds:.1f} seconds until {target_time.strftime('%H:%M:%S')}"
    )

    # Sleep in chunks to allow for interruption and status updates
    while True:
        now = get_pst_now()
        remaining = (target_time - now).total_seconds()

        if remaining <= 0:
            break

        if remaining > 60:
            # Log every minute for long waits
            logger.info(f"Still waiting... {remaining/60:.1f} minutes remaining")
            time.sleep(min(60, remaining))
        else:
            # Sleep the remaining time
            time.sleep(remaining)
            break


def wait_for_poll_start(release_time: datetime) -> None:
    """
    Wait until it's time to start polling (POLL_START_OFFSET seconds before release).

    Args:
        release_time: The release time to target
    """
    poll_start = release_time - timedelta(seconds=POLL_START_OFFSET)
    logger.info(
        f"Will start polling at {poll_start.strftime('%H:%M:%S')} "
        f"({POLL_START_OFFSET}s before release)"
    )
    wait_until(poll_start)


def poll_until_available(check_fn, target_date: str, timeout: int = 120) -> bool:
    """
    Poll for availability until slots are found or timeout.

    Args:
        check_fn: Function that returns True when slots are available
        target_date: Date to check
        timeout: Maximum seconds to poll

    Returns:
        True if availability found, False if timeout
    """
    start_time = time.time()
    attempt = 0

    logger.info(f"Starting availability polling (timeout: {timeout}s)")

    while time.time() - start_time < timeout:
        attempt += 1
        try:
            if check_fn(target_date):
                logger.info(f"Availability found after {attempt} attempts")
                return True
        except Exception as e:
            logger.warning(f"Poll attempt {attempt} failed: {e}")

        time.sleep(POLL_INTERVAL)

    logger.warning(f"Polling timeout after {attempt} attempts")
    return False


def format_wait_time(seconds: float) -> str:
    """Format seconds into human-readable string."""
    if seconds < 60:
        return f"{seconds:.0f} seconds"
    elif seconds < 3600:
        return f"{seconds/60:.1f} minutes"
    else:
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        return f"{hours}h {minutes}m"
