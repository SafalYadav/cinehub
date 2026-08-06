import hashlib
import hmac
import secrets
from datetime import datetime, timedelta
from decimal import Decimal


class MockPaymentGateway:
    """
    Mock payment gateway that simulates Razorpay architecture.
    This allows the system to work without real payment credentials
    while maintaining payment-provider independent business logic.
    """
    
    def __init__(self):
        self.secret_key = "mock_secret_key_for_testing"
        self.orders = {}
        self.payments = {}
        self.transactions = {}
    
    def generate_order_id(self):
        """Generate realistic order ID like Razorpay: order_xxxxxxxxx"""
        return f"order_{secrets.token_hex(12)}"
    
    def generate_payment_id(self):
        """Generate realistic payment ID like Razorpay: pay_xxxxxxxxx"""
        return f"pay_{secrets.token_hex(12)}"
    
    def generate_transaction_id(self):
        """Generate realistic transaction ID like Razorpay: txn_xxxxxxxxx"""
        return f"txn_{secrets.token_hex(12)}"
    
    def create_order(self, amount, currency="INR", receipt=None, notes=None):
        """
        Create a payment order.
        
        Args:
            amount: Amount in smallest currency unit (paise for INR)
            currency: Currency code (default: INR)
            receipt: Optional receipt ID
            notes: Optional notes dictionary
        
        Returns:
            Order dictionary with Razorpay-like structure
        """
        order_id = self.generate_order_id()
        
        order = {
            "id": order_id,
            "entity": "order",
            "amount": amount,
            "amount_paid": 0,
            "amount_due": amount,
            "currency": currency,
            "receipt": receipt,
            "offer_id": None,
            "status": "created",
            "attempts": 0,
            "notes": notes or {},
            "created_at": int(datetime.now().timestamp()),
        }
        
        self.orders[order_id] = order
        return order
    
    def create_payment(self, order_id, amount, currency="INR"):
        """
        Create a payment for an order.
        
        Args:
            order_id: Order ID
            amount: Amount in smallest currency unit
            currency: Currency code
        
        Returns:
            Payment dictionary with Razorpay-like structure
        """
        if order_id not in self.orders:
            raise ValueError("Invalid order ID")
        
        payment_id = self.generate_payment_id()
        transaction_id = self.generate_transaction_id()
        
        payment = {
            "id": payment_id,
            "entity": "payment",
            "amount": amount,
            "currency": currency,
            "status": "created",
            "order_id": order_id,
            "invoice_id": None,
            "international": False,
            "method": None,
            "amount_refunded": 0,
            "refund_status": None,
            "captured": False,
            "description": None,
            "card_id": None,
            "bank": None,
            "wallet": None,
            "vpa": None,
            "email": None,
            "contact": None,
            "customer_id": None,
            "token_id": None,
            "notes": [],
            "fee": 0,
            "tax": 0,
            "error_code": None,
            "error_description": None,
            "error_source": None,
            "error_step": None,
            "error_reason": None,
            "acquirer_data": {
                "auth_code": None,
            },
            "created_at": int(datetime.now().timestamp()),
        }
        
        self.payments[payment_id] = payment
        self.transactions[transaction_id] = {
            "payment_id": payment_id,
            "order_id": order_id,
            "status": "created",
            "created_at": int(datetime.now().timestamp()),
        }
        
        return payment
    
    def process_payment(self, payment_id, success=True):
        """
        Process a payment (simulate success or failure).
        
        Args:
            payment_id: Payment ID
            success: Whether payment should succeed (default: True)
        
        Returns:
            Updated payment dictionary
        """
        if payment_id not in self.payments:
            raise ValueError("Invalid payment ID")
        
        payment = self.payments[payment_id]
        
        if success:
            payment["status"] = "captured"
            payment["captured"] = True
            payment["acquirer_data"]["auth_code"] = secrets.token_hex(8)
            
            # Update order
            order_id = payment["order_id"]
            if order_id in self.orders:
                self.orders[order_id]["amount_paid"] = payment["amount"]
                self.orders[order_id]["amount_due"] = 0
                self.orders[order_id]["status"] = "paid"
                self.orders[order_id]["attempts"] += 1
        else:
            payment["status"] = "failed"
            payment["error_code"] = "BAD_REQUEST"
            payment["error_description"] = "Payment failed"
            payment["error_source"] = "api"
            payment["error_step"] = "payment_confirmation"
            payment["error_reason"] = "payment_failed"
            
            # Update order
            order_id = payment["order_id"]
            if order_id in self.orders:
                self.orders[order_id]["attempts"] += 1
        
        payment["updated_at"] = int(datetime.now().timestamp())
        return payment
    
    def cancel_payment(self, payment_id):
        """
        Cancel a payment.
        
        Args:
            payment_id: Payment ID
        
        Returns:
            Updated payment dictionary
        """
        if payment_id not in self.payments:
            raise ValueError("Invalid payment ID")
        
        payment = self.payments[payment_id]
        payment["status"] = "cancelled"
        payment["updated_at"] = int(datetime.now().timestamp())
        
        return payment
    
    def refund_payment(self, payment_id, amount=None):
        """
        Refund a payment.
        
        Args:
            payment_id: Payment ID
            amount: Amount to refund (None for full refund)
        
        Returns:
            Updated payment dictionary
        """
        if payment_id not in self.payments:
            raise ValueError("Invalid payment ID")
        
        payment = self.payments[payment_id]
        
        if amount is None:
            amount = payment["amount"]
        
        payment["amount_refunded"] = amount
        payment["refund_status"] = "processed"
        payment["status"] = "refunded"
        payment["updated_at"] = int(datetime.now().timestamp())
        
        return payment
    
    def generate_signature(self, payload):
        """
        Generate HMAC signature for webhook verification.
        
        Args:
            payload: Dictionary to sign
        
        Returns:
            HMAC signature
        """
        # Convert payload to string for signing (sorted keys for consistency)
        import json
        payload_str = json.dumps(payload, sort_keys=True)
        
        # Generate HMAC signature
        signature = hmac.new(
            self.secret_key.encode(),
            payload_str.encode(),
            hashlib.sha256
        ).hexdigest()
        
        return signature
    
    def verify_signature(self, payload, signature):
        """
        Verify HMAC signature.
        
        Args:
            payload: Dictionary that was signed
            signature: Signature to verify
        
        Returns:
            Boolean indicating if signature is valid
        """
        expected_signature = self.generate_signature(payload)
        return hmac.compare_digest(expected_signature, signature)
    
    def generate_webhook_payload(self, payment_id, event_type):
        """
        Generate webhook payload for testing.
        
        Args:
            payment_id: Payment ID
            event_type: Event type (e.g., 'payment.captured', 'payment.failed')
        
        Returns:
            Tuple of (payload_dict, signature_string)
        """
        if payment_id not in self.payments:
            raise ValueError("Invalid payment ID")
        
        payment = self.payments[payment_id]
        
        payload = {
            "event": event_type,
            "payload": {
                "payment": {
                    "entity": payment,
                    "order_id": payment["order_id"],
                }
            },
            "created_at": int(datetime.now().timestamp()),
        }
        
        signature = self.generate_signature(payload)
        
        return payload, signature
    
    def get_order(self, order_id):
        """Get order by ID."""
        return self.orders.get(order_id)
    
    def get_payment(self, payment_id):
        """Get payment by ID."""
        return self.payments.get(payment_id)


# Global instance
mock_gateway = MockPaymentGateway()