"""
Lambda: send-notification
Fungsi: Publish notifikasi ke SNS topic (order sukses / gagal)
"""
import json
import os
import boto3

sns = boto3.client("sns")

SNS_TOPIC_ARN = os.environ["SNS_TOPIC_ARN"]


def handler(event, context):
    """
    Dipanggil oleh Step Functions.
    event berisi data order + payment result.
    """
    order_id   = event.get("order_id", "UNKNOWN")
    status     = event.get("status", "UNKNOWN")
    customer   = event.get("customer_name", "Customer")
    amount     = event.get("total_amount", 0)
    payment_id = event.get("payment_id", "-")

    # Cek apakah ini notifikasi gagal
    is_failed = event.get("status") == "FAILED" or "error" in event

    if is_failed:
        subject = f"[TokoBaju] GAGAL: Pesanan {order_id}"
        message = (
            f"Halo {customer},\n\n"
            f"Maaf, pesanan Anda dengan ID {order_id} gagal diproses.\n"
            f"Detail error: {event.get('message', 'Terjadi kesalahan sistem')}\n\n"
            f"Silakan coba lagi atau hubungi customer service kami.\n\n"
            f"Terima kasih,\nTim TokoBaju.id"
        )
    else:
        subject = f"[TokoBaju] Pesanan {order_id} Berhasil!"
        message = (
            f"Halo {customer},\n\n"
            f"Pesanan Anda berhasil diproses!\n\n"
            f"Detail Pesanan:\n"
            f"- Order ID  : {order_id}\n"
            f"- Payment ID: {payment_id}\n"
            f"- Total     : Rp {amount:,}\n"
            f"- Status    : SUKSES\n\n"
            f"Terima kasih telah berbelanja di TokoBaju.id!"
        )

    response = sns.publish(
        TopicArn = SNS_TOPIC_ARN,
        Subject  = subject,
        Message  = message,
    )

    print(f"[INFO] Notifikasi terkirim: MessageId={response['MessageId']} untuk order {order_id}")

    return {
        **event,
        "notification_sent": True,
        "message_id": response["MessageId"],
    }
