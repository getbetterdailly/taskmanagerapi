import json
import os
import uuid
import signal
import sys
import logging
import time
from datetime import timedelta
from kafka import KafkaConsumer, KafkaProducer
from kafka.errors import KafkaError
from couchbase.cluster import Cluster
from couchbase.options import ClusterOptions, ClusterTimeoutOptions
from couchbase.auth import PasswordAuthenticator

# Configure structured logging for CloudWatch
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    stream=sys.stdout
)
logger = logging.getLogger(__name__)

# Kafka config - supports both local and Confluent Cloud
BOOTSTRAP = os.environ.get("KAFKA_BOOTSTRAP", os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092"))
API_KEY = os.environ.get("CONFLUENT_API_KEY", "")
API_SECRET = os.environ.get("CONFLUENT_API_SECRET", "")

# Global state for graceful shutdown
consumer = None
producer = None
running = True

def signal_handler(sig, frame):
    global running, consumer, producer
    logger.info(f'Shutdown signal received ({sig})')
    running = False
    if consumer:
        consumer.close()
    if producer:
        producer.close()
    sys.exit(0)

signal.signal(signal.SIGTERM, signal_handler)
signal.signal(signal.SIGINT, signal_handler)

# Couchbase config
COUCHBASE_HOST = os.environ.get("COUCHBASE_HOST", "localhost")
COUCHBASE_BUCKET = os.environ.get("COUCHBASE_BUCKET", "order_analytics")
COUCHBASE_USER = os.environ.get("COUCHBASE_USERNAME", "Administrator")
COUCHBASE_PASS = os.environ.get("COUCHBASE_PASSWORD", "password")

ORDERS_TOPIC = "orders"
ANALYTICS_TOPIC = "order-analytics"

# Build Kafka config based on environment
if API_KEY and API_SECRET:
    # Confluent Cloud
    KAFKA_CONFIG = {
        "bootstrap_servers": BOOTSTRAP,
        "security_protocol": "SASL_SSL",
        "sasl_mechanism": "PLAIN",
        "sasl_plain_username": API_KEY,
        "sasl_plain_password": API_SECRET,
    }
else:
    # Local Kafka
    KAFKA_CONFIG = {
        "bootstrap_servers": BOOTSTRAP,
    }

def connect_consumer(retries=0):
    try:
        logger.info(f"Connecting to Kafka at {BOOTSTRAP}...")
        return KafkaConsumer(
            ORDERS_TOPIC,
            **KAFKA_CONFIG,
            group_id="analytics-group",
            value_deserializer=lambda m: json.loads(m.decode("utf-8")),
            auto_offset_reset="earliest",
            enable_auto_commit=True,
        )
    except Exception as e:
        if retries < 3:
            logger.warning(f"Connection attempt {retries + 1} failed, retrying in 5s...")
            time.sleep(5)
            return connect_consumer(retries + 1)
        else:
            logger.error(f"Failed to connect after 3 attempts")
            raise

def connect_producer(retries=0):
    try:
        return KafkaProducer(
            **KAFKA_CONFIG,
            value_serializer=lambda v: json.dumps(v).encode("utf-8"),
        )
    except Exception as e:
        if retries < 3:
            logger.warning(f"Producer connection attempt {retries + 1} failed, retrying...")
            time.sleep(5)
            return connect_producer(retries + 1)
        else:
            logger.error(f"Failed to connect producer after 3 attempts")
            raise

consumer = connect_consumer()
producer = connect_producer()

# Connect to Couchbase
logger.info(f"Connecting to Couchbase at {COUCHBASE_HOST}...")
collection = None
try:
    conn_str = f"couchbases://{COUCHBASE_HOST}" if "cloud.couchbase.com" in COUCHBASE_HOST else f"couchbase://{COUCHBASE_HOST}"
    cluster = Cluster(
        conn_str,
        ClusterOptions(
            PasswordAuthenticator(COUCHBASE_USER, COUCHBASE_PASS),
            timeout_options=ClusterTimeoutOptions(kv_timeout=timedelta(seconds=10))
        )
    )
    bucket = cluster.bucket(COUCHBASE_BUCKET)
    collection = bucket.default_collection()
    logger.info(f"Connected to Couchbase bucket: {COUCHBASE_BUCKET}")
except Exception as e:
    logger.warning(f"Couchbase connection failed: {e} - will continue without persistence")

total_sales = 0.0
order_count = 0

logger.info("Analytics service started. Listening...")

while running:
    try:
        msg = consumer.poll(timeout_ms=1000)
        if not msg:
            continue
        
        for partition, records in msg.items():
            for msg_record in records:
                order = msg_record.value
                amount = float(order.get("amount", 0))
                total_sales += amount
                order_count += 1

                analytics = {
                    "total_sales": round(total_sales, 2),
                    "order_count": order_count,
                }

                producer.send(ANALYTICS_TOPIC, value=analytics)

                if collection:
                    try:
                        doc_id = str(order.get("order_id", uuid.uuid4()))
                        order_doc = {
                            **order,
                            "processed_at": str(msg_record.timestamp) if msg_record.timestamp else None,
                            "kafka_offset": msg_record.offset,
                            "kafka_partition": msg_record.partition,
                        }
                        collection.upsert(doc_id, order_doc)
            print(f"[analytics] saved {doc_id} | sales: ${total_sales:.2f}")
        except Exception as e:
            print(f"[analytics] db error: {e}")
    else:
        print(f"[analytics] orders: {order_count} | sales: ${total_sales:.2f}")
