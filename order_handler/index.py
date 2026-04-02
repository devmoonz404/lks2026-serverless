import json
import os
import uuid
import boto3
import logging
from datetime import datetime, timezone

# Setup Logger agar muncul rapi di CloudWatch
logger = logging.getLogger()
logger.setLevel(logging.INFO)

sqs = boto3.client("sqs")
sfn = boto3.client("stepfunctions")

# Ambil environment variables dari Terraform
SQS_QUEUE_URL     = os.environ.get("SQS_QUEUE_URL", "")
STATE_MACHINE_ARN = os.environ.get("STATE_MACHINE_ARN", "")

def validate_order(body: dict) -> tuple[bool, str]:
    """Fungsi validasi field wajib."""
    required_fields = ["customer_name", "customer_email", "items", "total_amount", "payment_method"]
    
    if not isinstance(body, dict):
        return False, "Data harus berupa objek JSON"
        
    for field in required_fields:
        if field not in body or not body[field]:
            return False, f"Field '{field}' wajib diisi dan tidak boleh kosong"
            
    if not isinstance(body["items"], list) or len(body["items"]) == 0:
        return False, "Field 'items' harus berupa list dan tidak boleh kosong"
        
    if body["total_amount"] <= 0:
        return False, "total_amount harus lebih dari 0"
        
    return True, ""

def handler(event, context):
    """Entry point utama Lambda."""
    
    # 1. Log Event untuk debugging di CloudWatch
    logger.info(f"Incoming Event: {json.dumps(event)}")

    # 2. Cek jika dipanggil sebagai Task 'validate' oleh Step Functions
    if isinstance(event, dict) and event.get("action") == "validate":
        order = event.get("order", {})
        valid, msg = validate_order(order)
        if not valid:
            logger.error(f"Step Functions Validation Failed: {msg}")
            raise ValueError(f"Validasi gagal: {msg}")
        return {"status": "VALID", **order}

    # 3. Proses untuk API Gateway
    try:
        # Parsing Body (API Gateway selalu mengirim body sebagai string)
        body_raw = event.get("body")
        if not body_raw:
            # Jika tes dari konsol Lambda tanpa field 'body'
            body = event if isinstance(event, dict) else {}
        else:
            body = json.loads(body_raw)

        # Validasi input
        valid, error_msg = validate_order(body)
        if not valid:
            return _response(400, {"error": error_msg})

        # 4. Generate metadata pesanan
        order_id   = f"ORD-{uuid.uuid4().hex[:8].upper()}"
        created_at = datetime.now(timezone.utc).isoformat()

        order_data = {
            "order_id":   order_id,
            "created_at": created_at,
            "status":     "QUEUED",
            **body,
        }

        # 5. Kirim ke SQS
        logger.info(f"Sending to SQS: {order_id}")
        sqs.send_message(
            QueueUrl=SQS_QUEUE_URL,
            MessageBody=json.dumps(order_data),
            MessageAttributes={
                "order_id": {
                    "DataType": "String",
                    "StringValue": order_id,
                }
            },
        )

        # 6. Jalankan Step Functions
        execution_arn = "NOT_STARTED"
        if STATE_MACHINE_ARN:
            logger.info(f"Starting Step Functions: {STATE_MACHINE_ARN}")
            resp = sfn.start_execution(
                stateMachineArn=STATE_MACHINE_ARN,
                name=order_id,
                input=json.dumps(order_data),
            )
            execution_arn = resp["executionArn"]

        return _response(200, {
            "order_id":      order_id,
            "status":        "QUEUED",
            "message":       "Order berhasil diterima dan sedang diproses",
            "execution_arn": execution_arn,
        })

    except json.JSONDecodeError:
        return _response(400, {"error": "Format JSON tidak valid"})
    except Exception as e:
        # Tangkap error apapun agar tidak muncul 500 tanpa penjelasan
        logger.error(f"CRITICAL ERROR: {str(e)}")
        return _response(500, {
            "error": "Internal Server Error",
            "details": str(e)
        })

def _response(status_code: int, body: dict) -> dict:
    """Helper untuk format respon API Gateway."""
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
        },
        "body": json.dumps(body),
    }