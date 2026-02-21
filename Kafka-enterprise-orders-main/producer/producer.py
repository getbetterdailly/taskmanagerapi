import json
import os
import random
import time
import sys
import logging
from datetime import datetime
from faker import Faker
from kafka import KafkaProducer
from kafka.errors import KafkaError

# Configure structured logging for CloudWatch
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    stream=sys.stdout
)
logger = logging.getLogger(__name__)

# Supports both local (KAFKA_BOOTSTRAP) and Confluent Cloud (KAFKA_BOOTSTRAP_SERVERS)
BOOTSTRAP = os.environ.get("KAFKA_BOOTSTRAP", os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092"))
API_KEY = os.environ.get("CONFLUENT_API_KEY", "")
API_SECRET = os.environ.get("CONFLUENT_API_SECRET", "")
TOPIC_NAME = os.getenv("TOPIC_NAME", "orders")
SLEEP_SECONDS = float(os.getenv("SLEEP_SECONDS", "2"))
MAX_RETRIES = int(os.getenv("MAX_RETRIES", "3"))
RETRY_DELAY = int(os.getenv("RETRY_DELAY", "5"))

logger.info(f"Producer starting - Bootstrap: {BOOTSTRAP}, Topic: {TOPIC_NAME}")

fake = Faker()

def create_producer(retries=0):
    try:
        if API_KEY and API_SECRET:
            # Confluent Cloud
            producer = KafkaProducer(
                bootstrap_servers=BOOTSTRAP,
                security_protocol="SASL_SSL",
                sasl_mechanism="PLAIN",
                sasl_plain_username=API_KEY,
                sasl_plain_password=API_SECRET,
                value_serializer=lambda v: json.dumps(v).encode("utf-8"),
                key_serializer=lambda k: str(k).encode("utf-8"),
                acks='all',
                retries=3
            )
        else:
            # Local Kafka - specify api_version to avoid auto-detection issues
            producer = KafkaProducer(
                bootstrap_servers=BOOTSTRAP,
                api_version=(2, 5, 0),
                value_serializer=lambda v: json.dumps(v).encode("utf-8"),
                key_serializer=lambda k: str(k).encode("utf-8"),
                acks='all',
                retries=3
            )
        logger.info("Producer connected successfully")
        return producer
    except Exception as e:
        if retries < MAX_RETRIES:
            logger.warning(f"Failed to connect to Kafka, retry {retries + 1}/{MAX_RETRIES} after {RETRY_DELAY}s")
            time.sleep(RETRY_DELAY)
            return create_producer(retries + 1)
        else:
            logger.error(f"Failed to connect to Kafka after {MAX_RETRIES} attempts")
            raise

def generate_order(order_id):
    return {
        "order_id": order_id,
        "customer_id": fake.random_int(min=1000, max=9999),
        "amount": round(random.uniform(10, 500), 2),
        "currency": "USD",
        "country": random.choice(["US", "CA", "DE", "IN", "GB", "FR", "CN", "BR"]),
        "status": random.choice(["CREATED", "CONFIRMED", "CANCELLED"]),
        "created_at": datetime.utcnow().isoformat() + "Z",
    }

def main():
    logger.info(f"Connecting to {BOOTSTRAP}...")
    producer = create_producer()
    logger.info(f"Publishing to '{TOPIC_NAME}'")

    order_id = 1
    while True:
        try:
            order = generate_order(order_id)
            future = producer.send(TOPIC_NAME, key=order["order_id"], value=order)

            meta = future.get(timeout=20)
            logger.info(f"order {order_id} → partition {meta.partition} offset {meta.offset}")
            order_id += 1
        except KafkaError as e:
            logger.error(f"Kafka error: {str(e)}")
            time.sleep(RETRY_DELAY)
        except Exception as e:
            logger.error(f"Error: {str(e)}")
            time.sleep(RETRY_DELAY)
        
        time.sleep(SLEEP_SECONDS)

if __name__ == "__main__":
    main()
