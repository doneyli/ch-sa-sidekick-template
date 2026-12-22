import warnings

warnings.filterwarnings("ignore", message=".*urllib3.*OpenSSL.*")

import requests

# ClickHouse Query API endpoint configuration
# Configure these placeholders with your own query endpoint credentials.
SERVICE_ID = "YOUR_SERVICE_ID"
API_KEY_ID = "YOUR_API_KEY_ID"
API_KEY_SECRET = "YOUR_API_KEY_SECRET"

ENDPOINT_URL = f"https://queries.clickhouse.cloud/service/{SERVICE_ID}/run"


def run_query(sql: str, format: str = "JSONEachRow") -> requests.Response:
    """Execute a query against the ClickHouse Query API endpoint."""
    response = requests.post(
        ENDPOINT_URL,
        params={"format": format},
        auth=(API_KEY_ID, API_KEY_SECRET),
        headers={"Content-Type": "application/json"},
        json={"sql": sql},
    )
    response.raise_for_status()
    return response


if __name__ == "__main__":
    result = run_query("""                                                                                                                                                  
      CREATE TABLE dummy_table2
(
    id UInt32,
    name String,
    created_date Date,
    price Float64
)
ENGINE = MergeTree()
ORDER BY id;                                                                                                                       
  """)
    print(result.text)
