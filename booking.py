"""Booking logic for Palisades Parking Portal."""

import logging
import time
from datetime import datetime
from typing import Optional, List, Dict, Any

from auth import Session
from config import (
    ZONE_ID,
    PARKING_INVENTORY_ID,
    APP_VERSION,
    MAX_RETRIES,
    RETRY_DELAY,
)

logger = logging.getLogger(__name__)


def retry_on_failure(func):
    """Decorator to retry failed requests."""
    def wrapper(*args, **kwargs):
        last_exception = None
        for attempt in range(MAX_RETRIES):
            try:
                return func(*args, **kwargs)
            except Exception as e:
                last_exception = e
                logger.warning(f"Attempt {attempt + 1}/{MAX_RETRIES} failed: {e}")
                if attempt < MAX_RETRIES - 1:
                    time.sleep(RETRY_DELAY)
        raise last_exception
    return wrapper


@retry_on_failure
def check_availability(session: Session, target_date: str) -> List[Dict[str, Any]]:
    """
    Check parking availability for a specific date.

    Args:
        session: Authenticated session
        target_date: Date in YYYY-MM-DD format

    Returns:
        List of available slots
    """
    query = """
    query PublicParkingAvailability($id: ID!, $cartStartTime: String!, $startDay: Int!, $endDay: Int!, $year: Int!) {
        publicParkingAvailability(
            id: $id
            cartStartTime: $cartStartTime
            startDay: $startDay
            endDay: $endDay
            year: $year
        )
    }
    """

    # Parse target date
    dt = datetime.strptime(target_date, "%Y-%m-%d")
    day_of_year = dt.timetuple().tm_yday
    year = dt.year
    cart_start_time = f"{target_date}T06:00:00-08:00"

    variables = {
        "id": PARKING_INVENTORY_ID,
        "cartStartTime": cart_start_time,
        "startDay": day_of_year,
        "endDay": day_of_year,
        "year": year
    }

    logger.debug(f"Checking availability for {target_date} (day {day_of_year} of {year})")

    response = session.graphql(query, variables, operation_name="PublicParkingAvailability")

    if "errors" in response:
        error_msg = response["errors"][0].get("message", "Unknown error")
        raise Exception(f"Availability check failed: {error_msg}")

    # The API returns a dictionary keyed by date
    availability = response.get("data", {}).get("publicParkingAvailability", {})

    # Handle case where availability is a JSON string
    if isinstance(availability, str):
        import json
        availability = json.loads(availability)

    available_slots = []

    # Iterate over dates in the response
    for date_key, date_data in availability.items():
        # Skip if sold out or unavailable
        status = date_data.get("status", {})
        if status.get("sold_out") or status.get("unavailable"):
            continue

        # Find available slot types (skip the 'status' key)
        for slot_key, slot_data in date_data.items():
            if slot_key == "status":
                continue

            if isinstance(slot_data, dict) and slot_data.get("available"):
                available_slots.append({
                    "date": date_key,
                    "hashid": slot_data.get("hashid"),
                    "description": slot_data.get("description"),
                    "price": float(slot_data.get("price", 0)),
                })

    # Sort by price (free first)
    available_slots.sort(key=lambda x: x["price"])

    logger.info(f"Found {len(available_slots)} available slots for {target_date}")
    for slot in available_slots:
        logger.debug(f"  - {slot['description']} (${slot['price']}) [{slot['hashid']}]")

    return available_slots


@retry_on_failure
def create_cart(session: Session, start_time: str) -> str:
    """
    Create a cart for parking reservation.

    Args:
        session: Authenticated session
        start_time: Start time in ISO format (e.g., "2026-01-31T06:00:00-08:00")

    Returns:
        Cart hashid
    """
    mutation = """
    mutation CreateCart($input: CreateCartInput!) {
        createCart(input: $input) {
            cart {
                hashid
            }
            errors
        }
    }
    """

    variables = {
        "input": {
            "startTime": start_time,
            "zoneId": ZONE_ID,
            "productType": "RESERVE"
        }
    }

    logger.info(f"Creating cart for zone {ZONE_ID} at {start_time}")

    response = session.graphql(mutation, variables, operation_name="CreateCart")

    if "errors" in response:
        error_msg = response["errors"][0].get("message", "Unknown error")
        raise Exception(f"Cart creation failed: {error_msg}")

    create_cart_data = response.get("data", {}).get("createCart", {})

    # Check for errors in the response
    errors = create_cart_data.get("errors")
    if errors:
        raise Exception(f"Cart creation failed: {errors}")

    cart = create_cart_data.get("cart", {})
    cart_hashid = cart.get("hashid")

    if not cart_hashid:
        raise Exception("Cart creation failed: No cart hashid received")

    logger.info(f"Cart created: {cart_hashid}")
    return cart_hashid


@retry_on_failure
def add_rate_to_cart(session: Session, cart_hashid: str, rate_hashid: str) -> int:
    """
    Add a rate to the cart.

    Args:
        session: Authenticated session
        cart_hashid: Cart hashid from CreateCart
        rate_hashid: Rate/slot hashid from availability check

    Returns:
        Numeric cart ID for subsequent REST calls
    """
    mutation = """
    mutation AddRateToCart($input: AddRateToCartInput!) {
        addRateToCart(input: $input) {
            cart {
                id
                hashid
            }
            errors
        }
    }
    """

    variables = {
        "input": {
            "rateId": rate_hashid,
            "cartId": cart_hashid
        }
    }

    logger.info(f"Adding rate {rate_hashid} to cart {cart_hashid}")

    response = session.graphql(mutation, variables, operation_name="AddRateToCart")

    if "errors" in response:
        error_msg = response["errors"][0].get("message", "Unknown error")
        raise Exception(f"Add rate failed: {error_msg}")

    add_rate_data = response.get("data", {}).get("addRateToCart", {})

    # Check for errors in the response
    errors = add_rate_data.get("errors")
    if errors:
        raise Exception(f"Add rate failed: {errors}")

    cart = add_rate_data.get("cart", {})
    cart_id = cart.get("id")

    if not cart_id:
        raise Exception("Add rate failed: No cart ID received")

    logger.info(f"Rate added successfully. Cart numeric ID: {cart_id}")
    return int(cart_id)


@retry_on_failure
def claim_cart(session: Session, cart_id: int) -> bool:
    """
    Claim the cart to lock in the reservation.

    Args:
        session: Authenticated session
        cart_id: Numeric cart ID

    Returns:
        True if successful
    """
    logger.info(f"Claiming cart {cart_id}")

    # The claim endpoint requires auth params in the body
    payload = {
        "oa_tag": session.oa_tag,
        "honkGUID": session.honk_guid,
        "app_version": APP_VERSION
    }

    response = session.rest_patch(f"/carts/{cart_id}/claim", payload)

    logger.info("Cart claimed successfully")
    return True


@retry_on_failure
def complete_booking(
    session: Session,
    cart_id: int,
    vehicle_id: str,
    card_id: str
) -> Dict[str, Any]:
    """
    Complete the parking reservation.

    Args:
        session: Authenticated session
        cart_id: Numeric cart ID
        vehicle_id: Vehicle ID
        card_id: Payment card ID

    Returns:
        Booking confirmation details
    """
    import requests
    from config import REST_BASE_URL

    payload = {
        "cart_id": cart_id,
        "override_conflict": True,
        "source": "web-app",
        "vehicle": int(vehicle_id),
        "card": int(card_id),
        "oa_tag": session.oa_tag,
        "honkGUID": session.honk_guid,
        "app_version": APP_VERSION
    }

    logger.info(f"Completing booking for cart {cart_id}")

    url = f"{REST_BASE_URL}/parking_sessions"
    response = requests.post(
        url,
        json=payload,
        headers=session.get_headers(),
        timeout=10
    )

    # Handle specific error cases
    if not response.ok:
        try:
            error_data = response.json()
            errors = error_data.get("errors", [])
            if "over_capacity" in errors:
                raise Exception("Slot is over capacity - no free reservations available")
            elif errors:
                raise Exception(f"Booking failed: {', '.join(errors)}")
        except ValueError:
            pass
        response.raise_for_status()

    logger.info("Booking completed successfully")
    return response.json()


def execute_booking(
    session: Session,
    target_date: str,
    vehicle_id: str,
    card_id: str,
    slot: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Execute the full booking sequence for a given date.

    Args:
        session: Authenticated session
        target_date: Date in YYYY-MM-DD format
        vehicle_id: Vehicle ID
        card_id: Payment card ID
        slot: Optional specific slot to book (if None, books first available free slot)

    Returns:
        Booking confirmation details
    """
    logger.info(f"Starting booking sequence for {target_date}")

    # If no slot provided, get available slots
    if slot is None:
        slots = check_availability(session, target_date)
        if not slots:
            raise Exception(f"No available slots for {target_date}")

        # Prefer free slots
        free_slots = [s for s in slots if s["price"] == 0]
        if free_slots:
            slot = free_slots[0]
        else:
            slot = slots[0]

        logger.info(f"Selected slot: {slot['description']} (${slot['price']})")

    # Extract the date from the slot for cart creation
    # slot['date'] is like "2026-01-31T00:00:00-08:00"
    start_time = slot["date"].replace("T00:00:00", "T06:00:00")

    # Step 1: Create cart
    cart_hashid = create_cart(session, start_time)

    # Step 2: Add rate (slot) to cart - this returns the numeric cart ID
    cart_id = add_rate_to_cart(session, cart_hashid, slot["hashid"])

    # Step 3: Claim cart
    claim_cart(session, cart_id)

    # Step 4: Complete booking
    result = complete_booking(session, cart_id, vehicle_id, card_id)

    logger.info(f"Booking completed: {result}")
    return result
