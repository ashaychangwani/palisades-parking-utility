"""Configuration constants for the Palisades Parking Portal API."""

# API Endpoints
GRAPHQL_URL = "https://platform.honkmobile.com/graphql"
REST_BASE_URL = "https://platform.honkmobile.com"

# Portal and Zone IDs (from HAR analysis)
PORTAL_ID = "9JU5"
ZONE_ID = "XV4KcV"
PARKING_INVENTORY_ID = "G6HG"

# App configuration
APP_VERSION = 615200

# Timing configuration (in seconds)
POLL_START_OFFSET = 30  # Start polling 30 seconds before release
POLL_INTERVAL = 0.5  # Poll every 500ms
REQUEST_TIMEOUT = 10  # HTTP request timeout

# Retry configuration
MAX_RETRIES = 3
RETRY_DELAY = 0.5

# Release times (PST)
RELEASE_TIMES = [12, 18]  # Noon and 6pm
RELEASE_DAY = 1  # Tuesday (0=Monday, 1=Tuesday, ...)

# Timezone
TIMEZONE = "America/Los_Angeles"
