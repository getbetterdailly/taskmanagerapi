import json
import os
import time
import signal
import sys
import logging
from kafka import KafkaConsumer, KafkaProducer
from kafka.errors import NoBrokersAvailable, KafkaError

# Configure structured logging for CloudWatch
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    stream=sys.stdout
)
logger = logging.getLogger(__name__)

BOOTSTRAP = os.environ.get("KAFKA_BOOTSTRAP", os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092"))
API_KEY = os.environ.get("CONFLUENT_API_KEY", "")
API_SECRET = os.environ.get("CONFLUENT_API_SECRET", "")

ORDERS_TOPIC = "orders"
ALERTS_TOPIC = "fraud-alerts"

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

# Build Kafka config
if API_KEY and API_SECRET:
    KAFKA_CONFIG = {
        "bootstrap_servers": BOOTSTRAP,
        "security_protocol": "SASL_SSL",
        "sasl_mechanism": "PLAIN",
        "sasl_plain_username": API_KEY,
        "sasl_plain_password": API_SECRET,
    }
else:
    KAFKA_CONFIG = {"bootstrap_servers": BOOTSTRAP}

def create_consumer_with_retry(max_retries=30, retry_delay=2):
    for attempt in range(max_retries):
        try:
            logger.info(f"Connecting to {BOOTSTRAP}... (attempt {attempt + 1}/{max_retries})")
            consumer = KafkaConsumer(
                ORDERS_TOPIC,
                **KAFKA_CONFIG,
                group_id="fraud-group",
                value_deserializer=lambda m: json.loads(m.decode("utf-8")),
                auto_offset_reset="earliest",
                enable_auto_commit=True,
            )
            logger.info(f"Successfully connected to Kafka at {BOOTSTRAP}")
            return consumer
        except (NoBrokersAvailable, KafkaError) as e:
            if attempt < max_retries - 1:
                logger.warning(f"Kafka not available yet, waiting {retry_delay} seconds...")
                time.sleep(retry_delay)
            else:
                logger.error(f"Failed to connect to Kafka after {max_retries} retries")
                raise

def create_producer_with_retry(max_retries=30, retry_delay=2):
    for attempt in range(max_retries):
        try:
            producer = KafkaProducer(
                **KAFKA_CONFIG,
                value_serializer=lambda v: json.dumps(v).encode("utf-8"),
            )
            logger.info(f"Successfully created Kafka producer")
            return producer
        except (NoBrokersAvailable, KafkaError) as e:
            if attempt < max_retries - 1:
                logger.warning(f"Kafka not available yet, waiting {retry_delay} seconds...")
                time.sleep(retry_delay)
            else:
                logger.error(f"Failed to create Kafka producer after {max_retries} retries")
                raise

consumer = create_consumer_with_retry()
producer = create_producer_with_retry()

def is_fraud(order):
    return order.get("amount", 0) > 300 and order.get("country") not in ["US", "CA"]

logger.info("Fraud service started. Listening for orders...")

while running:
    try:
        msg = consumer.poll(timeout_ms=1000)
        if not msg:
            continue
        
        for partition, records in msg.items():
            for msg_record in records:
                try:
                    order = msg_record.value
                    oid = order.get("order_id")

                    if is_fraud(order):
                        alert = {
                            "order_id": oid,
                            "reason": "HIGH_AMOUNT_RISKY_COUNTRY",
                            "amount": order["amount"],
                            "country": order["country"],
                        }
                        producer.send(ALERTS_TOPIC, value=alert)
                        logger.warning(f"FRAUD ALERT order {oid}: ${order['amount']} from {order['country']}")
                    else:
                        logger.debug(f"order {oid} passed fraud check")
                except Exception as e:
                    logger.error(f"Error processing message: {str(e)}")
                    continue
    except KafkaError as e:
        logger.error(f"Kafka error: {str(e)}")
        time.sleep(5)
    except Exception as e:
        logger.error(f"Unexpected error: {str(e)}")
        time.sleep(5)
