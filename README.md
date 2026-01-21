# Palisades Parking Utility

Automate booking of free parking slots at Palisades Tahoe that open at **noon and 6pm PST on Tuesdays** for the following weekend.

## Quick Start

```bash
# 1. Clone the repo
git clone https://github.com/ashaychangwani/palisades-parking-utility.git
cd palisades-parking-utility

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure credentials
cp .env.example .env
# Edit .env with your Honk Mobile credentials

# 4. Run the booking agent
./book-parking.sh 2026-01-25
```

## Usage

```bash
# Book for a specific date (waits for next Tuesday release window)
./book-parking.sh 2026-01-25

# Book for a date range (books first available in range)
./book-parking.sh 2026-01-25 2026-01-26

# Test immediately without waiting for release window
python main.py 2026-01-25 --immediate

# Disable push notifications
python main.py 2026-01-25 --no-notify
```

## Configuration

Create a `.env` file with your credentials:

```env
HONK_EMAIL=your-email@example.com
HONK_PASSWORD=your-password
VEHICLE_ID=your-vehicle-id
CARD_ID=your-card-id
NTFY_TOPIC=your-ntfy-topic
```

To find your `VEHICLE_ID` and `CARD_ID`:
1. Open browser developer tools (F12)
2. Go to Network tab
3. Make a booking on the Palisades parking website
4. Look for the `parking_sessions` request
5. Check the request payload for `vehicle` and `card` values

## How It Works

1. **Waits** for the next Tuesday noon or 6pm PST release window
2. **Polls** for availability starting 30 seconds before release
3. **Books** the first available free slot when detected
4. **Notifies** you via [ntfy.sh](https://ntfy.sh) push notification

## Notifications

The script sends push notifications to `ntfy.sh/your-topic`:
- Subscribe at: `https://ntfy.sh/your-topic`
- Or use the ntfy app on iOS/Android

## Project Structure

```
palisades-parking-utility/
├── config.py          # API constants
├── auth.py            # Login and session management
├── booking.py         # Cart and booking logic
├── scheduler.py       # Timing utilities
├── notify.py          # ntfy.sh notifications
├── main.py            # CLI entry point
├── book-parking.sh    # Background launcher
├── .env.example       # Config template
└── requirements.txt   # Dependencies
```

## Requirements

- Python 3.8+
- Active Honk Mobile account with saved vehicle and payment method

## License

MIT
