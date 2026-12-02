"""
Inline Approval Manager for Friday Desktop AI Agent
Handles Telegram inline keyboard callbacks [Approve] / [Deny],
expiry (60s), replay prevention, PIN verification gates for Tier 2,
and Island HUD status synchronization.
"""
import time
import secrets
import threading
from typing import Dict, Any, Optional, Callable, Tuple
from security import TIER_1, TIER_2, pin_security
from config import load_config

class PendingApproval:
    def __init__(self, token_id: str, action: str, tier: int, user_id: str,
                 chat_id: str, payload: Optional[Dict[str, Any]] = None,
                 on_approve: Optional[Callable] = None, on_deny: Optional[Callable] = None,
                 ttl_seconds: float = 60.0):
        self.id = token_id
        self.action = action
        self.tier = tier
        self.user_id = str(user_id)
        self.chat_id = str(chat_id)
        self.message_id: Optional[int] = None
        self.payload = payload or {}
        self.on_approve = on_approve
        self.on_deny = on_deny
        self.created_at = time.time()
        self.expires_at = self.created_at + ttl_seconds
        self.status = "pending"  # "pending", "approved", "denied", "expired", "cancelled"
        self._lock = threading.Lock()

    @property
    def token_id(self) -> str:
        return self.id

    def is_expired(self) -> bool:
        return time.time() > self.expires_at

    def resolve(self, decision: str) -> bool:
        """
        Atomically resolves the approval decision (one-time use).
        Returns True if resolved successfully, False if already resolved or expired.
        """
        with self._lock:
            if self.status != "pending":
                return False
            if self.is_expired():
                self.status = "expired"
                return False
            self.status = decision
            return True


class ApprovalManager:
    def __init__(self):
        self._approvals: Dict[str, PendingApproval] = {}
        self._lock = threading.Lock()
        self.bot_bridge = None

    def register_telegram(self, bot_bridge):
        self.bot_bridge = bot_bridge

    def create_approval(self, action: str, tier: int, user_id: str, chat_id: str,
                        payload: Optional[Dict[str, Any]] = None,
                        on_approve: Optional[Callable] = None,
                        on_deny: Optional[Callable] = None,
                        ttl_seconds: float = 60.0) -> PendingApproval:
        token_id = secrets.token_hex(4)  # 8 characters
        approval = PendingApproval(
            token_id=token_id,
            action=action,
            tier=tier,
            user_id=user_id,
            chat_id=chat_id,
            payload=payload,
            on_approve=on_approve,
            on_deny=on_deny,
            ttl_seconds=ttl_seconds
        )
        with self._lock:
            self._cleanup_expired_locked()
            self._approvals[token_id] = approval
        return approval

    def get_approval(self, token_id: str) -> Optional[PendingApproval]:
        with self._lock:
            return self._approvals.get(token_id)

    def has_pending_approval(self) -> bool:
        with self._lock:
            now = time.time()
            return any(a.status == "pending" and a.expires_at > now for a in self._approvals.values())

    def has_pending_tier_2(self) -> bool:
        with self._lock:
            now = time.time()
            return any(a.status == "pending" and a.expires_at > now and a.tier == TIER_2 for a in self._approvals.values())

    def get_first_pending_description(self) -> Optional[str]:
        with self._lock:
            now = time.time()
            for a in self._approvals.values():
                if a.status == "pending" and a.expires_at > now:
                    return a.action
        return None

    def cancel_all(self) -> int:
        """Cancels all active pending approvals (e.g. on /stop, Esc, or stop button)."""
        count = 0
        callbacks = []
        with self._lock:
            for a in self._approvals.values():
                if a.status == "pending":
                    a.status = "cancelled"
                    count += 1
                    if a.on_deny:
                        callbacks.append(a.on_deny)
        for cb in callbacks:
            try:
                cb("Cancelled by stop request")
            except Exception:
                pass
        return count

    def _cleanup_expired_locked(self):
        now = time.time()
        expired_keys = [k for k, v in self._approvals.items() if v.status != "pending" or v.expires_at < now]
        # Keep recent 20 for history, delete older
        if len(expired_keys) > 20:
            for k in expired_keys[:-20]:
                del self._approvals[k]

    def build_inline_keyboard(self, token_id: str) -> Dict[str, Any]:
        """
        Constructs a Telegram inline keyboard payload under 64 bytes per callback_data.
        """
        return {
            "inline_keyboard": [
                [
                    {"text": "✅ Approve", "callback_data": f"ap:{token_id}:y"},
                    {"text": "❌ Deny", "callback_data": f"ap:{token_id}:n"}
                ]
            ]
        }

    def handle_callback(self, callback_data: str, user_id: str,
                        answer_callback_fn: Optional[Callable[[str, bool], None]] = None,
                        edit_message_fn: Optional[Callable[[str], None]] = None,
                        allowed_user_id: Optional[str] = None) -> Tuple[bool, str]:
        """
        Processes an incoming Telegram callback query:
        1. Validates whitelisted user ID
        2. Validates not expired and status is pending
        3. For Tier 2, validates PIN unlock session
        4. Invokes on_approve or on_deny and updates Telegram message text
        """
        if answer_callback_fn is None:
            answer_callback_fn = lambda text, alert=False: (
                self.bot_bridge.answer_callback_query("", text=text, show_alert=alert)
                if self.bot_bridge else None
            )
        if edit_message_fn is None:
            edit_message_fn = lambda text: (
                self.bot_bridge.edit_message_text(user_id, 0, text)
                if self.bot_bridge else None
            )

        cfg = load_config()
        allowed_id = allowed_user_id if allowed_user_id is not None else str(cfg.get("telegram_allowed_user_id", "")).strip()
        if allowed_id and str(user_id) != allowed_id:
            answer_callback_fn("Unauthorized user.", True)
            return False, "Unauthorized user"

        parts = callback_data.split(":")
        if len(parts) != 3 or parts[0] != "ap":
            answer_callback_fn("Invalid request.", True)
            return False, "Invalid callback format"

        token_id = parts[1]
        choice = parts[2].lower()

        approval = self.get_approval(token_id)
        if not approval:
            answer_callback_fn("This request was not found or has expired, Sir.", True)
            edit_message_fn("⏳ <i>Request expired or not found, Sir.</i>")
            return False, "Not found"

        if approval.is_expired() or approval.status == "expired":
            approval.status = "expired"
            answer_callback_fn("This request has expired (60s limit), Sir.", True)
            edit_message_fn(f"⏳ <b>Expired (60s timeout):</b> <i>{approval.action}</i>")
            return False, "Expired"

        if approval.status != "pending":
            status_text = "Approved" if approval.status == "approved" else "Denied"
            answer_callback_fn(f"Already {status_text}, Sir.", False)
            return False, f"Already {approval.status}"

        # Check Tier 2 PIN requirement on Approve
        if choice == "y" and approval.tier == TIER_2:
            if not pin_security.is_unlocked():
                answer_callback_fn("Session locked. Please send your PIN in chat first, Sir.", True)
                return False, "PIN required"

        # Resolve
        if choice == "y":
            if approval.resolve("approved"):
                answer_callback_fn("Action Approved, Sir.", False)
                edit_message_fn(f"✅ <b>Approved by you, Sir:</b> <i>{approval.action}</i>")
                if approval.on_approve:
                    try:
                        threading.Thread(target=approval.on_approve, daemon=True).start()
                    except Exception as e:
                        return False, str(e)
                return True, "Approved"
        else:
            if approval.resolve("denied"):
                answer_callback_fn("Action Denied, Sir.", False)
                edit_message_fn(f"❌ <b>Denied by you, Sir:</b> <i>{approval.action}</i>")
                if approval.on_deny:
                    try:
                        threading.Thread(target=approval.on_deny, daemon=True).start()
                    except Exception:
                        pass
                return True, "Denied"

        return False, "Resolution conflict"


approval_manager = ApprovalManager()
