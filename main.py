#!/usr/bin/env python3
"""
Palisades Parking Portal Automation Script

Usage:
    python main.py <date> [end_date]

Examples:
    python main.py 2026-01-25
    python main.py 2026-01-25 2026-01-26
"""

import argparse
import logging
import os
import sys
from datetime import datetime
from dotenv import load_dotenv

from auth import Session
from booking import check_availability, execute_booking
from scheduler import (
    get_pst_now,
    get_next_release_window,
    wait_for_poll_start,
    poll_until_available,
    format_wait_time,
)
from notify import (
    notify_success,
    notify_failure,
    notify_waiting,
    notify_polling,
)
from config import POLL_INTERVAL

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


def parse_args():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Book parking at Palisades Parking Portal"
    )
    parser.add_argument(
        "date",
        help="Target date (YYYY-MM-DD format)"
    )
    parser.add_argument(
        "end_date",
        nargs="?",
        help="Optional end date for date range (YYYY-MM-DD format)"
    )
    parser.add_argument(
        "--immediate",
        action="store_true",
        help="Try to book immediately without waiting for release window"
    )
    parser.add_argument(
        "--no-notify",
        action="store_true",
        help="Disable push notifications"
    )
    return parser.parse_args()


def validate_date(date_str: str) -> bool:
    """Validate date string format."""
    try:
        datetime.strptime(date_str, "%Y-%m-%d")
        return True
    except ValueError:
        return False


def get_dates_in_range(start_date: str, end_date: str) -> list:
    """Get list of dates in range (inclusive)."""
    from datetime import timedelta

    start = datetime.strptime(start_date, "%Y-%m-%d")
    end = datetime.strptime(end_date, "%Y-%m-%d")

    dates = []
    current = start
    while current <= end:
        dates.append(current.strftime("%Y-%m-%d"))
        current += timedelta(days=1)

    return dates


def main():
    """Main entry point."""
    # Load environment variables
    load_dotenv()

    args = parse_args()

    # Validate dates
    if not validate_date(args.date):
        logger.error(f"Invalid date format: {args.date}")
        sys.exit(1)

    if args.end_date and not validate_date(args.end_date):
        logger.error(f"Invalid end date format: {args.end_date}")
        sys.exit(1)

    # Get target dates
    if args.end_date:
        target_dates = get_dates_in_range(args.date, args.end_date)
        logger.info(f"Target date range: {args.date} to {args.end_date} ({len(target_dates)} days)")
    else:
        target_dates = [args.date]
        logger.info(f"Target date: {args.date}")

    # Load credentials
    email = os.getenv("HONK_EMAIL")
    password = os.getenv("HONK_PASSWORD")
    vehicle_id = os.getenv("VEHICLE_ID")
    card_id = os.getenv("CARD_ID")
    ntfy_topic = os.getenv("NTFY_TOPIC", "palisades-parking-ashayc")

    if not all([email, password, vehicle_id, card_id]):
        logger.error("Missing required environment variables. Check .env file.")
        logger.error("Required: HONK_EMAIL, HONK_PASSWORD, VEHICLE_ID, CARD_ID")
        sys.exit(1)

    # Create session and login
    logger.info("Logging in...")
    session = Session(email, password)
    try:
        session.login()
        logger.info("Login successful")
    except Exception as e:
        logger.error(f"Login failed: {e}")
        if not args.no_notify:
            notify_failure(args.date, f"Login failed: {e}", ntfy_topic)
        sys.exit(1)

    if args.immediate:
        # Try to book immediately
        logger.info("Immediate mode - attempting booking now")
    else:
        # Wait for next release window
        release_time, release_hour = get_next_release_window()
        now = get_pst_now()
        wait_seconds = (release_time - now).total_seconds()

        logger.info(
            f"Next release: {release_time.strftime('%Y-%m-%d %H:%M:%S')} PST "
            f"(in {format_wait_time(wait_seconds)})"
        )

        # Send waiting notification
        if not args.no_notify:
            notify_waiting(
                release_time.strftime("%Y-%m-%d %H:%M PST"),
                args.date if not args.end_date else f"{args.date} to {args.end_date}",
                ntfy_topic
            )

        # Wait until poll start time
        wait_for_poll_start(release_time)

        logger.info("Starting availability polling...")
        if not args.no_notify:
            notify_polling(args.date, ntfy_topic)

    # Try booking for each date in range
    booking_success = False
    booked_date = None

    for target_date in target_dates:
        logger.info(f"Checking availability for {target_date}...")

        # Define check function for polling
        def check_fn(date):
            try:
                slots = check_availability(session, date)
                return len(slots) > 0
            except Exception as e:
                logger.warning(f"Availability check error: {e}")
                return False

        # Poll for availability (or check once in immediate mode)
        if args.immediate:
            available = check_fn(target_date)
        else:
            available = poll_until_available(check_fn, target_date, timeout=120)

        if not available:
            logger.warning(f"No availability found for {target_date}")
            continue

        # Execute booking
        logger.info(f"Availability found for {target_date}! Executing booking...")

        try:
            result = execute_booking(
                session=session,
                target_date=target_date,
                vehicle_id=vehicle_id,
                card_id=card_id
            )

            booking_success = True
            booked_date = target_date
            logger.info(f"Booking successful for {target_date}!")
            logger.info(f"Confirmation: {result}")

            if not args.no_notify:
                notify_success(target_date, str(result), ntfy_topic)

            break  # Stop after first successful booking

        except Exception as e:
            logger.error(f"Booking failed for {target_date}: {e}")
            continue

    if not booking_success:
        error_msg = f"Failed to book any date in range: {target_dates}"
        logger.error(error_msg)
        if not args.no_notify:
            notify_failure(
                args.date if not args.end_date else f"{args.date}-{args.end_date}",
                error_msg,
                ntfy_topic
            )
        sys.exit(1)

    logger.info(f"Done! Successfully booked {booked_date}")
    sys.exit(0)


if __name__ == "__main__":
    main()
