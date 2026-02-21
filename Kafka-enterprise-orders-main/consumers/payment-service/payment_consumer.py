import json
import os
import time
import signal
import sys
import logging
from kafka import KafkaConsumer, KafkaProducer
from kafka.errors import KafkaError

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
PAYMENTS_TOPIC = "payments"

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

def connect_services(retries=0):
    try:
        logger.info(f"Connecting to {BOOTSTRAP}...")
        consumer = KafkaConsumer(
            ORDERS_TOPIC,
            **KAFKA_CONFIG,
            group_id="payments-group",
            value_deserializer=lambda m: json.loads(m.decode("utf-8")),
            auto_offset_reset="earliest",
            enable_auto_commit=True,
        )
        
        producer = KafkaProducer(
            **KAFKA_CONFIG,
            value_serializer=lambda v: json.dumps(v).encode("utf-8"),
        )
        logger.info("Successfully connected to Kafka")
        return consumer, producer
    except Exception as e:
        if retries < 3:
            logger.warning(f"Connection attempt {retries + 1} failed, retrying in 5s...")
            time.sleep(5)
            return connect_services(retries + 1)
        else:
            logger.error(f"Failed to connect after 3 attempts")
            raise

consumer, producer = connect_services()

logger.info("Payment service started...")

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
                    
                    time.sleep(0.1)  # simulate processing time

                    payment = {
                        "order_id": oid,
                        "status": "PAID",
                        "amount": order["amount"],
                        "currency": order.get("currency", "USD"),
                        "timestamp": str(msg_record.timestamp) if msg_record.timestamp else None,
                    }
                    
                    producer.send(PAYMENTS_TOPIC, value=payment)
                    logger.info(f"Payment processed for order {oid}: ${order['amount']}")
                    
                except Exception as e:
                    logger.error(f"Error processing payment: {str(e)}")
                    continue
    except KafkaError as e:
        logger.error(f"Kafka error: {str(e)}")
        time.sleep(5)
    except Exception as e:
        logger.error(f"Unexpected error: {str(e)}")
        time.sleep(5)
