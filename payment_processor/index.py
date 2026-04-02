"""
Lambda: payment-processor
Fungsi: Simulasi pemrosesan pembayaran, simpan ke DynamoDB payments table
"""
import json
import os
import uuid
import random
import boto3
from datetime import datetime, timezone

dynamodb = boto3.resource("dynamodb")

PAYMENTS_TABLE = os.environ["PAYMENTS_TABLE"]


def handler(event, context):
    """
    Dipanggil oleh Step Functions.
    event = order_data dict dari state sebelumnya.
    """
    order_id       = event.get("order_id", "UNKNOWN")
    total_amount   = event.get("total_amount", 0)
    payment_method = event.get("payment_method", "unknown")

    # Simulasi: 90% pembayaran sukses, 10% gagal (untuk demo error handling)
    if random.random() < 0.1:
        raise Exception(f"Pembayaran gagal: bank menolak transaksi untuk order {order_id}")

    payment_id     = f"PAY-{uuid.uuid4().hex[:8].upper()}"
    processed_at   = datetime.now(timezone.utc).isoformat()

    # Simpan ke DynamoDB
    table = dynamodb.Table(PAYMENTS_TABLE)
    table.put_item(Item={
        "payment_id":     payment_id,
        "order_id":       order_id,
        "amount":         int(total_amount),
        "payment_method": payment_method,
        "status":         "SUCCESS",
        "processed_at":   processed_at,
    })

    print(f"[INFO] Pembayaran berhasil: {payment_id} untuk order {order_id}")

    return {
        **event,
        "payment_id":   payment_id,
        "payment_status": "SUCCESS",
        "processed_at": processed_at,
    }
