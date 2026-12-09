"""Central transition policy for MNP requests."""
from src.models.request_state import RequestState


class StateMachine:
    ALLOWED_TRANSITIONS = {
        RequestState.UPC_ISSUED: {RequestState.SUBMITTED},
        RequestState.SUBMITTED: {RequestState.DONOR_REVIEW, RequestState.APPROVED, RequestState.CANCELLED},
        RequestState.DONOR_REVIEW: {RequestState.APPROVED, RequestState.REJECTED},
        RequestState.APPROVED: {RequestState.SCHEDULED, RequestState.CANCELLED},
        RequestState.REJECTED: {RequestState.SCHEDULED, RequestState.CANCELLED},
        RequestState.SCHEDULED: {RequestState.PORTED, RequestState.CANCELLED},
        RequestState.PORTED: set(),
        RequestState.CANCELLED: set(),
    }

    @staticmethod
    def _state(value):
        return value if isinstance(value, RequestState) else RequestState(value)

    def is_valid_transition(self, from_state, to_state) -> bool:
        try:
            return self._state(to_state) in self.ALLOWED_TRANSITIONS.get(self._state(from_state), set())
        except (ValueError, TypeError):
            return False

    def transition(self, request, to_state):
        target = self._state(to_state)
        current = self._state(request.current_state)
        if target not in self.ALLOWED_TRANSITIONS.get(current, set()):
            raise ValueError(f"invalid porting transition: {current.value} -> {target.value}")
        request.set_state(target)
        return target

    def can_transition_to_cancelled(self, current_state) -> bool:
        return self.is_valid_transition(current_state, RequestState.CANCELLED)

    def get_cancellation_target(self, current_state):
        return RequestState.CANCELLED if self.can_transition_to_cancelled(current_state) else None
