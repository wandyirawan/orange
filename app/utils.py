import random
from datetime import datetime

def generate_order_number():
    return f"SO-{datetime.now():%Y%m%d}-{random.randint(1000, 9999)}"

def generate_invoice_number():
    return f"INV-{datetime.now():%Y%m%d}-{random.randint(1000, 9999)}"

def generate_delivery_number():
    return f"DO-{datetime.now():%Y%m%d}-{random.randint(1000, 9999)}"
