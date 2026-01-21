"""Notification utilities using ntfy.sh."""

import logging
import requests
from typing import Optional

from config import REQUEST_TIMEOUT

logger = logging.getLogger(__name__)

DEFAULT_TOPIC = "palisades-parking-ashayc"
NTFY_BASE_URL = "https://ntfy.sh"


def send_notification(
    title: str,
    message: str,
    priority: str = "default",
    topic: Optional[str] = None,
    tags: Optional[list] = None
) -> bool:
    """
    Send a push notification via ntfy.sh.

    Args:
        title: Notification title
        message: Notification body
        priority: Priority level (min, low, default, high, urgent)
        topic: ntfy.sh topic (defaults to palisades-parking-ashayc)
        tags: Optional list of emoji tags

    Returns:
        True if notification sent successfully
    """
    topic = topic or DEFAULT_TOPIC
    url = f"{NTFY_BASE_URL}/{topic}"

    headers = {
        "Title": title,
        "Priority": priority,
    }

    if tags:
        headers["Tags"] = ",".join(tags)

    try:
        response = requests.post(
            url,
            data=message.encode("utf-8"),
            headers=headers,
            timeout=REQUEST_TIMEOUT
        )
        response.raise_for_status()
        logger.info(f"Notification sent: {title}")
        return True
    except Exception as e:
        logger.error(f"Failed to send notification: {e}")
        return False


def notify_success(
    date: str,
    details: Optional[str] = None,
    topic: Optional[str] = None
) -> bool:
    """
    Send a success notification for a successful booking.

    Args:
        date: Booking date
        details: Optional additional details
        topic: ntfy.sh topic

    Returns:
        True if notification sent successfully
    """
    title = f"Parking Booked: {date}"
    message = f"Successfully booked parking for {date}!"
    if details:
        message += f"\n\n{details}"

    return send_notification(
        title=title,
        message=message,
        priority="urgent",
        topic=topic,
        tags=["white_check_mark", "car"]
    )


def notify_failure(
    date: str,
    error: str,
    topic: Optional[str] = None
) -> bool:
    """
    Send a failure notification for a failed booking attempt.

    Args:
        date: Target booking date
        error: Error message
        topic: ntfy.sh topic

    Returns:
        True if notification sent successfully
    """
    title = f"Booking Failed: {date}"
    message = f"Failed to book parking for {date}.\n\nError: {error}"

    return send_notification(
        title=title,
        message=message,
        priority="high",
        topic=topic,
        tags=["x", "warning"]
    )


def notify_waiting(
    release_time: str,
    target_date: str,
    topic: Optional[str] = None
) -> bool:
    """
    Send a notification that the script is waiting for release time.

    Args:
        release_time: When slots will be released
        target_date: Target booking date
        topic: ntfy.sh topic

    Returns:
        True if notification sent successfully
    """
    title = "Parking Agent Started"
    message = (
        f"Booking agent is running and waiting.\n\n"
        f"Target date: {target_date}\n"
        f"Release time: {release_time}"
    )

    return send_notification(
        title=title,
        message=message,
        priority="low",
        topic=topic,
        tags=["hourglass", "car"]
    )


def notify_polling(
    target_date: str,
    topic: Optional[str] = None
) -> bool:
    """
    Send a notification that polling has started.

    Args:
        target_date: Target booking date
        topic: ntfy.sh topic

    Returns:
        True if notification sent successfully
    """
    title = "Polling Started"
    message = f"Now actively polling for availability on {target_date}."

    return send_notification(
        title=title,
        message=message,
        priority="default",
        topic=topic,
        tags=["eyes", "car"]
    )
